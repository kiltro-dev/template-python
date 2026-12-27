"""Demo pública: cupo de preguntas por visitante y contactos interesados.

Todo va a un SQLite (DEMO_DB). La IP nunca se guarda: solo su HMAC con una
sal. Los días se cuentan en UTC.
"""

import contextlib
import hashlib
import hmac
import ipaddress
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from typing import NamedTuple

from servicio import config
from servicio.config import ConfiguracionIncompleta

ENVIOS_POR_DIA = 3
# Tope de todo el formulario: la huella del visitante sale de una cabecera que
# quien entre directo al servidor puede inventar, así que el spam se corta aquí.
ENVIOS_GLOBALES_POR_DIA = 30
CAMPOS = ("fecha", "nombre", "email", "organizacion", "mensaje")

# Sin SAL_VISITANTES: una al azar por arranque (al reiniciar, el cupo por
# visitante vuelve a cero; el tope diario se mantiene).
_SAL_AL_AZAR = secrets.token_hex(32)

_ESQUEMA = (
    "CREATE TABLE IF NOT EXISTS consultas ("
    "dia TEXT, visitante TEXT, n INTEGER NOT NULL, PRIMARY KEY (dia, visitante))",
    "CREATE TABLE IF NOT EXISTS interesados ("
    "id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, visitante TEXT NOT NULL, "
    "nombre TEXT NOT NULL, email TEXT NOT NULL, organizacion TEXT NOT NULL, "
    "mensaje TEXT NOT NULL)",
)


class LimiteAlcanzado(Exception):
    """Se llegó a un tope: motivo "visitante", "global", "envios" o "envios_global"."""

    def __init__(self, motivo, maximo):
        super().__init__(motivo)
        self.motivo, self.maximo = motivo, maximo


class Cupo(NamedTuple):
    """Una pregunta ya descontada; restantes es None sin tope por visitante."""

    dia: str
    visitante: str
    restantes: int | None
    maximo: int


def hoy():
    return datetime.now(timezone.utc).date().isoformat()


def huella(ip):
    """HMAC-SHA256 de la IP. En IPv6 cuenta la red /64, que es de un solo abonado."""
    try:
        direccion = ipaddress.ip_address(ip)
        if direccion.version == 6:
            direccion = direccion.ipv4_mapped or ipaddress.ip_network(
                f"{direccion}/64", strict=False
            )
        ip = str(direccion)
    except ValueError:
        pass  # no es una IP (cliente de pruebas, cabecera rara): vale el texto
    sal = os.environ.get("SAL_VISITANTES") or _SAL_AL_AZAR
    return hmac.new(sal.encode(), ip.encode(), hashlib.sha256).hexdigest()


@contextlib.contextmanager
def _base():
    """Conexión en una transacción exclusiva de escritura; crea lo que falte."""
    ruta = config.demo_db()
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.closing(sqlite3.connect(ruta, timeout=10, isolation_level=None)) as base:
            base.execute("BEGIN IMMEDIATE")
            for sentencia in _ESQUEMA:
                base.execute(sentencia)
            yield base
            base.execute("COMMIT")  # si algo falla antes, al cerrar se deshace
    except (OSError, sqlite3.Error) as error:
        raise ConfiguracionIncompleta(
            f"no se puede usar la base de DEMO_DB ({type(error).__name__})"
        ) from error


def comprobar():
    """Al arrancar: si la demo pública está activa, la base tiene que escribirse."""
    topes = config.limite_preguntas_ip(), config.limite_preguntas_dia()
    if any(topes) or config.clave_interesados():
        with _base():
            pass


def reservar(ip):
    """Descuenta una pregunta antes de responderla, así dos a la vez no pasan
    ambas con el último cupo. Sin topes no hace nada y devuelve None."""
    por_ip, por_dia = config.limite_preguntas_ip(), config.limite_preguntas_dia()
    if not por_ip and not por_dia:
        return None
    dia, visitante = hoy(), huella(ip)
    with _base() as base:
        base.execute("DELETE FROM consultas WHERE dia < ?", (dia,))
        propias = base.execute(
            "SELECT COALESCE(SUM(n), 0) FROM consultas WHERE dia = ? AND visitante = ?",
            (dia, visitante),
        ).fetchone()[0]
        total = base.execute(
            "SELECT COALESCE(SUM(n), 0) FROM consultas WHERE dia = ?", (dia,)
        ).fetchone()[0]
        if por_ip and propias >= por_ip:
            raise LimiteAlcanzado("visitante", por_ip)
        if por_dia and total >= por_dia:
            raise LimiteAlcanzado("global", por_dia)
        base.execute(
            "INSERT INTO consultas VALUES (?, ?, 1) "
            "ON CONFLICT (dia, visitante) DO UPDATE SET n = n + 1",
            (dia, visitante),
        )
    restantes = None
    if por_ip:
        restantes = por_ip - propias - 1
        if por_dia:
            restantes = min(restantes, por_dia - total - 1)
    return Cupo(dia, visitante, restantes, por_ip)


def devolver(cupo):
    """La pregunta no se llegó a responder: no cuenta."""
    if cupo is None:
        return
    with _base() as base:
        base.execute(
            "UPDATE consultas SET n = n - 1 WHERE dia = ? AND visitante = ? AND n > 0",
            (cupo.dia, cupo.visitante),
        )


def guardar_interesado(ip, datos):
    visitante = huella(ip)
    ahora = datetime.now(timezone.utc)
    with _base() as base:
        envios = base.execute(
            "SELECT COUNT(*) FROM interesados WHERE visitante = ? AND fecha >= ?",
            (visitante, ahora.date().isoformat()),
        ).fetchone()[0]
        if envios >= ENVIOS_POR_DIA:
            raise LimiteAlcanzado("envios", ENVIOS_POR_DIA)
        del_dia = base.execute(
            "SELECT COUNT(*) FROM interesados WHERE fecha >= ?",
            (ahora.date().isoformat(),),
        ).fetchone()[0]
        if del_dia >= ENVIOS_GLOBALES_POR_DIA:
            raise LimiteAlcanzado("envios_global", ENVIOS_GLOBALES_POR_DIA)
        base.execute(
            f"INSERT INTO interesados (visitante, {', '.join(CAMPOS)}) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (visitante, ahora.isoformat(timespec="seconds"),
             *(datos[c] for c in CAMPOS[1:])),
        )


def listar_interesados():
    """Del más nuevo al más antiguo, sin la huella del visitante."""
    with _base() as base:
        filas = base.execute(
            f"SELECT {', '.join(CAMPOS)} FROM interesados ORDER BY id DESC"
        ).fetchall()
    return [dict(zip(CAMPOS, fila)) for fila in filas]
