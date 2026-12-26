# Despliegue de la demo pública

Ruta: navegador → `lucerna-tutor.vercel.app` (proxy de Vercel, `vercel.json`) → Caddy del
servidor (`lucerna.caddy`) → contenedor `lucerna-interfaz` → `lucerna-api`. La API no se publica.
`/preguntar` no pasa por el rewrite sino por una función (`api/preguntar.js`).

| Archivo | Qué hace |
|---|---|
| `compose.servidor.yaml` | Override: sin puertos en el host, `restart`, red `gateway`, nombre único de la API |
| `lucerna.caddy` | Sitio del gateway Caddy (va en `~/gateway/sites/`) |
| `vercel.json` | Proxy de Vercel que reenvía todo al sitio de Caddy, salvo `/preguntar` |
| `api/preguntar.js` | Función de Vercel (edge): reenvía la pregunta con la IP, el país y `PROXY_CLAVE` |
| `actualizar.sh` | Despliegue continuo: si `main` avanzó y su CI pasó, actualiza, reconstruye y comprueba `/salud`; si no queda sano, vuelve al commit anterior |
| `lucerna-actualizar.{service,timer}` | systemd: corre `actualizar.sh` cada 5 minutos |

El repo es público: no hay runners propios. El servidor tira de GitHub y consulta el resultado de la
CI por la API pública. Registro en `~/lucerna-despliegue.log`.

Una sola vez en el servidor: `.env` con permisos 600 (ver `.env.example`), el índice en `indice/`,
`sudo chown 10001:10001 datos` y los archivos de systemd en `/etc/systemd/system/`.

## `PROXY_CLAVE`

Clave compartida entre la función de Vercel y la interfaz (generarla con `openssl rand -hex 32`).
Con ella en el servidor, `/preguntar` responde 403 `{"codigo":"directo"}` a lo que no la traiga, y
la API recibe el país del visitante: en el EEE, Suiza y el Reino Unido no llama a Gemini
(`servicio/region.py`). Sin ella no se exige nada **ni se aplica la regla de región**.

Va en dos lugares, con el mismo valor: la variable de entorno `PROXY_CLAVE` del proyecto de Vercel
(producción) y el `.env` del servidor. Orden:

1. En Vercel, crear `PROXY_CLAVE` (no cambia nada hasta el siguiente despliegue).
2. En el servidor, esperar a que `actualizar.sh` despliegue `main` (sin la clave en `.env` todo sigue
   como antes).
3. Desplegar en Vercel esta carpeta (`vercel.json` y `api/`).
4. Enseguida, agregar `PROXY_CLAVE` al `.env` del servidor y recrear los contenedores:
   `docker compose -f compose.yaml -f despliegue/compose.servidor.yaml up -d`.

Al revés (la clave en el servidor antes que la función en Vercel) el chat queda respondiendo 403.
Entre los pasos 3 y 4 la interfaz no ve la IP real y los visitantes comparten cupo: hacerlos
seguidos. Para volver atrás, quitar la clave del `.env` y repetir el `up -d`, y en Vercel volver al
despliegue anterior.

Interesados: `sudo python3 ver_interesados.py` (lee `datos/demo.db`), o
`curl -H "Authorization: Bearer $INTERESADOS_CLAVE" http://lucerna-api:8000/interesados` desde la red del proyecto.
