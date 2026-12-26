# Despliegue de la demo pública

Ruta: navegador → `lucerna-tutor.vercel.app` (proxy de Vercel, `vercel.json`) → Caddy del
servidor (`lucerna.caddy`) → contenedor `lucerna-interfaz` → `lucerna-api`. La API no se publica.

| Archivo | Qué hace |
|---|---|
| `compose.servidor.yaml` | Override: sin puertos en el host, `restart`, red `gateway`, nombre único de la API |
| `lucerna.caddy` | Sitio del gateway Caddy (va en `~/gateway/sites/`) |
| `vercel.json` | Proxy de Vercel que reenvía todo al sitio de Caddy |
| `actualizar.sh` | Despliegue continuo: si `main` avanzó y su CI pasó, actualiza, reconstruye y comprueba `/salud`; si no queda sano, vuelve al commit anterior |
| `lucerna-actualizar.{service,timer}` | systemd: corre `actualizar.sh` cada 5 minutos |

El repo es público: no hay runners propios. El servidor tira de GitHub y consulta el resultado de la
CI por la API pública. Registro en `~/lucerna-despliegue.log`.

Una sola vez en el servidor: `.env` con permisos 600 (ver `.env.example`), el índice en `indice/`,
`sudo chown 10001:10001 datos` y los archivos de systemd en `/etc/systemd/system/`.

Interesados: `sudo python3 ver_interesados.py` (lee `datos/demo.db`), o
`curl -H "Authorization: Bearer $INTERESADOS_CLAVE" http://lucerna-api:8000/interesados` desde la red del proyecto.
