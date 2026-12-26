"""Embeddings de Gemini con LangChain, medidos y con el límite del plan gratuito.

GoogleGenerativeAIEmbeddings hace el trabajo (Bloque 24). Esta clase lo
envuelve para tres cosas que un servicio necesita y el curso deja fuera:
anotar el tiempo de la consulta y su uso estimado en la traza, partir los
documentos en tandas, y esperar si el proveedor responde 429. El nivel
gratuito cuenta cada texto como una petición y permite 100 por minuto
(medido el 2026-12-09 con gemini-embedding-001); las tandas de LOTE textos
se espacian para quedar bajo POR_MINUTO.
"""

import functools
import time

from langchain_core.embeddings import Embeddings

from servicio import claves, config, observabilidad

LOTE = 40
POR_MINUTO = 90
ESPERA_429_S = 35
INTENTOS_429 = 6          # al indexar, hay tiempo de esperar
INTENTOS_CONSULTA = 1     # una consulta no espera: con un solo worker bloquearía el servicio


@functools.cache
def cliente_gemini(clave):
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    return GoogleGenerativeAIEmbeddings(model=config.modelo_embedding(), api_key=clave)


class EmbeddingsGemini(Embeddings):
    def __init__(self, base=None):
        self._base = base  # las pruebas entran aquí; el servicio rota las claves

    def _consulta(self, texto):
        if self._base is not None:
            return self._base.embed_query(texto)
        return claves.rotar("embeddings", lambda clave: cliente_gemini(clave).embed_query(texto))

    def _tanda(self, textos):
        if self._base is not None:
            return self._base.embed_documents(textos)
        return claves.rotar_sin_enfriar(lambda clave: cliente_gemini(clave).embed_documents(textos))

    def _con_espera(self, funcion, argumento, intentos=INTENTOS_429):
        for intento in range(intentos):
            try:
                return funcion(argumento)
            except Exception as error:  # el proveedor falla de muchas formas
                mensaje = str(error)
                limite = "429" in mensaje or "RESOURCE_EXHAUSTED" in mensaje
                # La cuota diaria no vuelve en segundos: esperar no sirve.
                if not limite or "PerDay" in mensaje or intento == intentos - 1:
                    raise
                time.sleep(ESPERA_429_S)

    def _anotar(self, operacion, textos):
        # La API no devuelve el uso: se estima con 4 caracteres por token,
        # suficiente para el orden de magnitud del costo.
        observabilidad.anotar_uso(
            operacion, config.modelo_embedding(), sum(len(t) for t in textos) // 4
        )

    def embed_query(self, text):
        with observabilidad.medir("embed_consulta"):
            vector = self._con_espera(self._consulta, text, INTENTOS_CONSULTA)
        self._anotar("embeddings", [text])
        return vector

    def embed_documents(self, texts):
        vectores = []
        for i in range(0, len(texts), LOTE):
            if i:
                time.sleep(60 * LOTE / POR_MINUTO)
            vectores.extend(self._con_espera(self._tanda, texts[i:i + LOTE]))
        self._anotar("embeddings", texts)
        return vectores


@functools.cache
def gemini():
    return EmbeddingsGemini()
