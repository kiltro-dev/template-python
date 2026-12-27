"""Capa HTTP: aplicación FastAPI y endpoints (sin lógica de negocio)."""

import contextlib
import csv
import hmac
import io
import time
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Path, Request
from fastapi.responses import JSONResponse, Response

from servicio import claves, config, demo, errores, logica, observabilidad, respaldo
from servicio.conversacion import FORMATO_SESION
from servicio.errores import registrar
from servicio.esquemas import (
    Consulta,
    Curso,
    ErrorRespuesta,
    Interesado,
    Leccion,
    Respuesta,
)
from servicio.rag import recuperar


@contextlib.asynccontextmanager
async def ciclo_de_vida(app):
    observabilidad.configurar()
    config.recuperacion()  # una configuración inválida no arranca
    demo.comprobar()
    yield


app = FastAPI(
    title="Lucerna",
    version="0.3.0",
    description="Lector de cursos con un tutor que responde citando la lección.",
    lifespan=ciclo_de_vida,
)
registrar(app)


@app.middleware("http")
async def trazar(request: Request, call_next):
    """Abre la traza, atiende y escribe una línea JSON con lo medido."""
    inicio = time.perf_counter()
    trace_id = observabilidad.nuevo_id(request.headers.get("x-request-id"))
    with observabilidad.traza(trace_id):
        try:
            respuesta = await call_next(request)
        except Exception as error:
            # El 500 se arma aquí para que también lleve su trace_id.
            respuesta = await errores.error_interno(request, error)
        observabilidad.cerrar(
            _ruta(request), request.method, respuesta.status_code, inicio
        )
    respuesta.headers["X-Request-ID"] = trace_id
    return respuesta


def _ruta(request):
    """La plantilla de la ruta (/lecciones/{leccion_id}), nunca la URL cruda."""
    ruta = request.scope.get("route")
    return getattr(ruta, "path", "sin_ruta")

ERRORES = {
    404: {"model": ErrorRespuesta, "description": "El recurso no existe."},
    422: {"model": ErrorRespuesta, "description": "Entrada invalida."},
    503: {
        "model": ErrorRespuesta,
        "description": "El modelo o la busqueda en el material no estan disponibles.",
    },
}


@app.get(
    "/salud",
    tags=["sistema"],
    summary="Comprobar el servicio",
    responses={
        503: {
            "description": "No hay modelo o busqueda disponible: el cuerpo trae estado error y el motivo."
        }
    },
)
def salud():
    modelo = "configurado" if config.modelo_configurado() else "sin clave"
    modo = config.recuperacion()
    datos = {"entorno": config.entorno(), "modelo": modelo, "recuperacion": modo}
    if config.claves_modelo():  # solo cuántas, nunca sus valores
        datos["claves"] = {
            "configuradas": len(config.claves_modelo()),
            "en_enfriamiento": claves.en_enfriamiento(),
        }
    try:
        activo = respaldo.elegir_modelo().nombre
    except respaldo.ModeloNoDisponible as error:
        datos |= {
            "estado": "error",
            "modelo_activo": "ninguno",
            "motivo": str(error),
        }
        return JSONResponse(datos, status_code=503)
    if modo == "vectorial":
        motivo = recuperar.motivo_no_disponible()
        if motivo and config.respaldo_permitido():
            return {"estado": "ok", "modelo_activo": activo, **datos,
                    "recuperacion_activa": "palabras", "motivo": motivo}
        if motivo:
            datos |= {"estado": "error", "modelo_activo": activo, "motivo": motivo}
            return JSONResponse(datos, status_code=503)
    return {"estado": "ok", "modelo_activo": activo, **datos}


@app.post(
    "/consultas",
    response_model=Respuesta,
    response_model_exclude_none=True,
    tags=["consultas"],
    summary="Consultar el material",
    responses={422: ERRORES[422], 503: ERRORES[503]},
)
def consultar(consulta: Consulta, request: Request):
    """Devuelve la respuesta y los documentos que la respaldan."""
    cupo = demo.reservar(_ip_visitante(request))
    try:
        datos = logica.consultar(
            consulta.pregunta, consulta.sesion, request.headers.get("x-cliente-pais")
        )
    except Exception:
        demo.devolver(cupo)
        raise
    if cupo:
        restantes = cupo.restantes
        if datos.get("sugerencia") == logica.FALLO_DE_LA_SUGERENCIA:
            demo.devolver(cupo)
            restantes = None if restantes is None else restantes + 1
        datos = datos | {"restantes": restantes}
    return Respuesta(**datos)


def _ip_visitante(request):
    """La interfaz la manda en X-Cliente-Ip. Se confía porque en la demo
    pública el puerto de la API no se publica."""
    directa = request.client.host if request.client else ""
    return request.headers.get("x-cliente-ip") or directa


MENSAJES_DE_LIMITE = {
    "visitante": "Ya usaste tus preguntas de prueba de hoy.",
    "global": "La demo llegó a su tope de preguntas de hoy.",
    "envios": "Ya recibimos tus datos hoy.",
    "envios_global": "El formulario llegó a su tope de hoy. Vuelve a intentarlo mañana.",
}


@app.exception_handler(demo.LimiteAlcanzado)
async def limite_alcanzado(request: Request, exc: demo.LimiteAlcanzado):
    observabilidad.anotar(limite=exc.motivo)
    return errores.error(
        429, "limite_alcanzado", MENSAJES_DE_LIMITE[exc.motivo],
        limite=True, motivo=exc.motivo, maximo=exc.maximo,
    )


# Fuera del esquema público: son de la demo, no de la API del curso.


@app.post("/interesados", include_in_schema=False)
def dejar_contacto(interesado: Interesado, request: Request):
    """Guarda el contacto de quien quiere saber del producto."""
    if not interesado.referencia:  # al robot se le responde igual
        demo.guardar_interesado(_ip_visitante(request), interesado.model_dump())
    return {"estado": "recibido"}


@app.get("/interesados", include_in_schema=False)
def ver_interesados(request: Request, formato: Literal["json", "csv"] = "json"):
    """Solo para el dueño (Authorization: Bearer INTERESADOS_CLAVE)."""
    clave = config.clave_interesados()
    if not clave:
        raise HTTPException(404, "Not Found")
    recibida = request.headers.get("authorization", "")
    if not hmac.compare_digest(recibida.encode(), f"Bearer {clave}".encode()):
        raise HTTPException(401, "Falta la clave o no es válida.", {"WWW-Authenticate": "Bearer"})
    filas = demo.listar_interesados()
    if formato == "json":
        return JSONResponse({"interesados": filas}, headers={"Cache-Control": "no-store"})
    salida = io.StringIO()
    escritor = csv.DictWriter(salida, demo.CAMPOS)
    escritor.writeheader()
    escritor.writerows({c: _celda(v) for c, v in fila.items()} for fila in filas)
    return Response(salida.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Cache-Control": "no-store"})


def _celda(texto):
    """Una celda que empieza como fórmula se ejecutaría al abrir el CSV."""
    return "'" + texto if texto.startswith(("=", "+", "-", "@", "\t", "\r")) else texto


@app.delete(
    "/sesiones/{sesion}",
    status_code=204,
    tags=["consultas"],
    summary="Olvidar una conversación",
    responses={422: ERRORES[422]},
)
def olvidar_sesion(
    sesion: Annotated[
        str,
        Path(
            pattern=FORMATO_SESION.pattern,
            description="Identificador de la conversación.",
            examples=["a3f9c2d1-77be"],
        ),
    ],
):
    """Borra lo que el servicio recuerda de esa conversación; si no existe, no hace nada."""
    logica.olvidar(sesion)


@app.get(
    "/curso",
    response_model=Curso,
    tags=["lecciones"],
    summary="Describir el curso",
)
def describir_curso():
    """Título, módulos y lecciones en orden, sin su contenido."""
    return logica.describir_curso()


@app.get(
    "/lecciones/{leccion_id}",
    response_model=Leccion,
    tags=["lecciones"],
    summary="Obtener una lección",
    responses=ERRORES,
)
def consultar_leccion(
    leccion_id: Annotated[
        str,
        Path(
            pattern=r"^[a-z0-9-]+$",
            max_length=60,
            description="Identificador slug en minúsculas.",
            examples=["chunking"],
        ),
    ],
):
    """Devuelve el contenido de la lección en Markdown."""
    leccion = logica.obtener_leccion(leccion_id)
    if leccion is None:
        raise HTTPException(404, f"No existe la lección {leccion_id}.")
    return Leccion(
        id=leccion_id,
        titulo=leccion["titulo"],
        contenido_md=leccion["md"],
    )
