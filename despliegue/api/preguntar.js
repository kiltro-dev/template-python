// Reenvía POST /preguntar al servidor con la IP y el país del visitante que pone Vercel (un
// rewrite no entrega el país) y una clave compartida: así el servidor no acepta llamadas directas
// que los falsifiquen.
const DESTINO = "https://lucerna.155.181.47.15.nip.io/preguntar";
const MAXIMO = 32 * 1024;

export const config = { runtime: "edge" };

const json = (estado, cuerpo, extra) =>
  new Response(JSON.stringify(cuerpo), {
    status: estado,
    headers: { "content-type": "application/json", "cache-control": "no-store", ...extra },
  });

export default async function preguntar(req) {
  if (req.method !== "POST") return new Response(null, { status: 405, headers: { allow: "POST" } });
  const cuerpo = await req.text();
  if (cuerpo.length > MAXIMO) return json(413, { codigo: "grande" });
  const ip = (req.headers.get("x-vercel-forwarded-for") || req.headers.get("x-real-ip") || "").split(",")[0].trim();
  const cabeceras = {
    "content-type": req.headers.get("content-type") || "application/json",
    "x-visitante-ip": ip,
    "x-visitante-pais": req.headers.get("x-vercel-ip-country") || "",
    "x-proxy-clave": process.env.PROXY_CLAVE || "",
  };
  const traza = req.headers.get("x-request-id");
  if (traza) cabeceras["x-request-id"] = traza;
  try {
    const r = await fetch(DESTINO, { method: "POST", headers: cabeceras, body: cuerpo });
    const salida = {
      "content-type": r.headers.get("content-type") || "application/json",
      "cache-control": "no-store",
    };
    // La página muestra la traza bajo cada respuesta.
    if (r.headers.get("x-request-id")) salida["x-request-id"] = r.headers.get("x-request-id");
    return new Response(r.body, { status: r.status, headers: salida });
  } catch {
    return json(502, { codigo: "api_no_disponible", mensaje: "No se pudo contactar a la demo." });
  }
}
