"""Datos de la prueba de transferencia de Lucerna.

Un lector que no conoce el proyecto lo pone en marcha usando solo
README.md y docs/api.md. Lo que le cuesta se anota aquí, con su causa.
Los datos son los que informó cada lector; no se retocaron.
"""

LECTOR = (
    "agentes de IA sin contexto del proyecto, uno distinto por pasada "
    "(no personas); cada uno informó por su cuenta"
)

META = {"minutos": 30, "preguntas": 0}

CAUSAS = ("documentacion", "entorno", "expectativa", "producto")
ESTADOS = ("resuelta", "declarada")

# Los minutos son lo que duró el trabajo del agente (unos 45 a 65
# segundos, redondeado a 1). No son comparables con los de una persona.
PASADAS = [
    {"numero": n, "minutos": 1, "llego_a_respuesta": True,
     "preguntas_al_autor": 4}
    for n in (1, 2, 3, 4, 5)
]


def _obs(id_, pasada, momento, que_paso, pregunto, causa, arreglo,
         verificacion=None, estado="resuelta", ref=None):
    obs = {
        "id": id_, "pasada": pasada, "momento": momento,
        "que_paso": que_paso, "pregunto": pregunto, "causa": causa,
        "arreglo": arreglo, "estado": estado,
    }
    if verificacion:
        obs["verificacion"] = verificacion
    if ref:
        obs["ref"] = ref
    return obs


OBSERVACIONES = [
    # --- pasada 1 ------------------------------------------------------
    _obs("T-01", 1, "arrancar",
         "Tras el up, la interfaz aparecia en starting y el README "
         "decia healthy.", True, "documentacion",
         "El README avisa de que puede tardar y pide repetir el "
         "comando.", ("README.md", "repite el comando")),
    _obs("T-02", 1, "hacer preguntas",
         "Pregunto como se guardan las claves de API y recibio No "
         "encuentro, aunque la leccion de seguridad lo trata.", True,
         "producto",
         "Se declara como limitacion: la busqueda es por palabras y no "
         "entiende el sentido.", estado="declarada", ref="LIM-02"),
    _obs("T-03", 1, "hacer preguntas",
         "Pregunto cuantos modulos tiene el curso y recibio No "
         "encuentro; no supo si era un fallo.", True, "documentacion",
         "api.md dice que el tutor responde sobre el contenido de las "
         "lecciones y que la estructura se consulta con GET /curso.",
         ("docs/api.md", "estructura del curso")),
    _obs("T-04", 1, "comprobar",
         "No supo si los scripts opcionales funcionan sin un entorno "
         "de Python preparado.", True, "documentacion",
         "El README dice que necesitan Docker y el entorno de "
         "desarrollo.", ("README.md",
                         "necesita Docker y el entorno de desarrollo")),
    _obs("T-05", 1, "hacer preguntas",
         "fuentes trae chunking.md y /lecciones pide chunking; lo "
         "dedujo.", False, "documentacion",
         "api.md explica que la respuesta no repite el nombre de la "
         "leccion y que el id va sin .md.",
         ("docs/api.md", "no repite el nombre de la lección")),
    _obs("T-06", 1, "provocar un error",
         "El error por falta de Content-Type habla de un objeto "
         "invalido y no del problema.", False, "documentacion",
         "Ejemplo E-15 con el error real y nota de que el texto de "
         "problema esta en ingles.", ("docs/api.md", "E-15")),
    _obs("T-07", 1, "detener",
         "Tras el down quedan las imagenes en el disco y no se decia.",
         False, "documentacion",
         "El README explica que down las deja para el proximo "
         "arranque.", ("README.md", "deja las imágenes construidas")),
    # --- pasada 2 ------------------------------------------------------
    _obs("T-08", 2, "hacer preguntas",
         "No sabia que temas cubre el curso; solo vio 18 lecciones.",
         True, "documentacion",
         "El README apunta a GET /curso y a la tabla de lecciones de "
         "api.md.", ("README.md", "la tabla de lecciones")),
    _obs("T-09", 2, "hacer preguntas",
         "Pregunto como evitar que el modelo invente datos y recibio "
         "No encuentro; no supo si era fallo.", True, "producto",
         "Es la misma limitacion de la busqueda por palabras; api.md "
         "da consejos para formular la pregunta.",
         estado="declarada", ref="LIM-02"),
    _obs("T-10", 2, "juzgar respuestas",
         "No supo como comprobar una respuesta sin leer la leccion "
         "entera.", True, "documentacion",
         "api.md explica como comprobar los datos de una respuesta "
         "con un comando.", ("docs/api.md", "No hace falta leer la lección entera")),
    _obs("T-11", 2, "leer una leccion",
         "El contenido llega como JSON con saltos de linea escritos; "
         "dificil de leer en la terminal.", True, "documentacion",
         "api.md da un comando que lo imprime legible y la direccion "
         "de la interfaz.",
         ("docs/api.md", "contenido_md` es texto Markdown")),
    # --- pasada 3 ------------------------------------------------------
    _obs("T-12", 3, "arrancar",
         "No sabia si el primer arranque necesita red ni cuanto "
         "tarda.", True, "documentacion",
         "El README dice que la primera vez descarga imagenes y "
         "necesita conexion.",
         ("README.md", "necesita conexión a internet")),
    _obs("T-13", 3, "leer una leccion",
         "El comando para leer la leccion usa python3 y el README "
         "decia que no hace falta Python.", True, "documentacion",
         "api.md ofrece la alternativa sin Python: el JSON sin "
         "filtrar, o la interfaz.", ("docs/api.md", "Si no tienes Python")),
    _obs("T-14", 3, "juzgar respuestas",
         "Busco en la leccion la frase de la respuesta y no aparecia; "
         "api.md decia que si.", True, "documentacion",
         "Se corrigio api.md: la respuesta copia tambien el resumen "
         "de la leccion, que no esta en contenido_md; se comprueban "
         "los datos, con un comando.", ("docs/api.md", "grep -o")),
    _obs("T-15", 3, "juzgar respuestas",
         "No supo distinguir el curso no lo cubre de la busqueda no "
         "lo encontro.", True, "documentacion",
         "api.md da un comando que busca una palabra en las lecciones "
         "de la tabla.", ("docs/api.md", "for l in seguridad")),
    # --- pasada 4 ------------------------------------------------------
    _obs("T-16", 4, "arrancar",
         "El README decia desde la raiz del repositorio sin decir "
         "como obtenerlo.", True, "documentacion",
         "El README da el comando git clone y dice cual es la "
         "raiz.", ("README.md", "git clone https")),
    _obs("T-17", 4, "comprobar",
         "El README citaba MODELO=simulado sin decir donde se fija.",
         True, "documentacion",
         "El README dice que es el valor por omisión y que no hace "
         "falta fijarlo.", ("README.md", "no tienes que fijarlo")),
    _obs("T-18", 4, "juzgar respuestas",
         "El modelo simulado devolvio un resumen que no contestaba lo "
         "preguntado y no habia criterio de correcta.", True,
         "documentacion",
         "api.md define cuando cuenta como correcta una respuesta del "
         "modelo simulado.", ("docs/api.md", "Cuenta como correcta")),
    _obs("T-19", 4, "juzgar respuestas",
         "La respuesta nombra gemini-embedding-2 y el README declara "
         "gemini-embedding-001 por omision.", True, "producto",
         "Se declara como limitacion: el corpus ensena un modelo de "
         "embeddings distinto del que Lucerna usa por omision.",
         estado="declarada", ref="LIM-03"),
    # --- pasada 5 ------------------------------------------------------
    _obs("T-20", 5, "arrancar",
         "El repositorio se llama template-python y el producto "
         "Lucerna; no se explicaba.", True, "documentacion",
         "El README aclara que el repositorio conserva el nombre del "
         "curso.", ("README.md", "conserva el nombre del curso")),
    _obs("T-21", 5, "arrancar",
         "No supo cuanto tarda el primer arranque y dudo si estaba "
         "colgado.", True, "entorno",
         "No se promete una cifra: depende de la conexion y del "
         "equipo. El README dice como saber que sigue trabajando.",
         ("README.md", "depende de tu conexión y de tu equipo")),
    _obs("T-22", 5, "juzgar respuestas",
         "El modelo simulado repitio la respuesta general ante una "
         "pregunta especifica; la explicacion estaba en un parrafo "
         "largo.", True, "documentacion",
         "api.md pone ese aviso en una vineta propia al principio de "
         "Como leer la respuesta.",
         ("docs/api.md", "El modelo simulado no redacta")),
    _obs("T-23", 5, "juzgar respuestas",
         "Para comprobar un dato sin cifra improviso un filtro.", True,
         "documentacion",
         "api.md da un ejemplo con grep para un termino sin cifra.",
         ("docs/api.md", "grep -o -i solape")),
]
