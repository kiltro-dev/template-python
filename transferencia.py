"""Datos de la prueba de transferencia de Lucerna.

Un lector que no conoce el proyecto lo pone en marcha usando solo
README.md y docs/api.md. Lo que le cuesta se anota aquí, con su causa.
Los datos son los que informó cada lector; no se retocaron.
"""

LECTOR = (
    "dos personas sin contexto del proyecto, una por pasada, que "
    "usaron solo README.md y docs/api.md y anotaron por su cuenta; "
    "figuran de forma anonima"
)

META = {"minutos": 30, "preguntas": 0}

CAUSAS = ("documentacion", "entorno", "expectativa", "producto")
ESTADOS = ("resuelta", "declarada")

# La única pasada de la prueba es la de la persona: minutos y preguntas
# son los que ella anotó, tal cual.
PASADAS = [
    {"numero": 1, "minutos": 20, "llego_a_respuesta": True,
     "preguntas_al_autor": 0},
    {"numero": 2, "minutos": 15, "llego_a_respuesta": True,
     "preguntas_al_autor": 0},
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
    _obs("T-01", 1, "arrancar",
         "Vio el «ok» de /salud y no supo si debia seguir despues, "
         "porque el enunciado de la tarea decia que terminaba ahi.",
         False, "expectativa",
         "El README dice que ver ok confirma que el servicio esta "
         "listo, pero que la comprobacion no termina ahi: siguen los "
         "pasos 4 a 6.",
         ("README.md", "la comprobación no termina ahí")),
    _obs("T-02", 1, "juzgar respuestas",
         "Sintio que no se separa bien que se prueba por la API y que "
         "directo en la interfaz.", False, "documentacion",
         "El README abre Como comprobar con dos formas de probar el "
         "mismo servicio e indica que paso usa cada una.",
         ("README.md", "Hay dos formas de probar el mismo servicio")),
    _obs("T-03", 1, "juzgar respuestas",
         "Preguntas como «hola» o «de que trata este curso» recibieron "
         "el mensaje generico «No encuentro esa informacion»; las que "
         "nombran un tema del curso, la leccion con su traza.",
         False, "producto",
         "Es la busqueda por palabras: no entiende el sentido de la "
         "pregunta. Se declara como limitacion.",
         estado="declarada", ref="LIM-02"),
    # --- pasada 2 (otra persona, con el README ya corregido) ---------
    _obs("T-04", 2, "juzgar respuestas",
         "No tuvo atascos ni preguntas. Sugirio que se pudieran subir "
         "archivos al tutor para que los corrija; el servicio solo "
         "responde preguntas de texto.", False, "producto",
         "Queda fuera del alcance del producto. Se declara como "
         "limitacion.", estado="declarada", ref="LIM-04"),
]
