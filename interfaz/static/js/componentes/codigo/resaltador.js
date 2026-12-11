import { crear } from "../../utils/dom.js";

/* ---------- Resaltado de código (mínimo, sin dependencias) ---------- */
var PY_KW = "\\b(?:and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield|match|case)\\b";
var SH_KW = "\\b(?:if|then|else|elif|fi|for|while|do|done|case|esac|in|function|export|source)\\b";
var SH_CMD = "\\b(?:docker|compose|uv|git|curl|pip|python3?|pytest|uvicorn|cd|cp|mv|rm|mkdir|ls|cat|grep|sed|tail|head|echo|env|jq|tee|sleep|kill)\\b";
var Q2 = '"(?:\\\\.|[^"\\\\\\n])*"';
var Q1 = "'(?:\\\\.|[^'\\\\\\n])*'";
var TRIPLE = "[rRbBfFuU]{0,2}(?:\"\"\"[\\s\\S]*?\"\"\"|'''[\\s\\S]*?''')";
export var REGLAS = {
  python: [["c", "#[^\\n]*"], ["s", TRIPLE], ["s", "[rRbBfFuU]{0,2}(?:" + Q2 + "|" + Q1 + ")"],
    ["d", "(?<![\\w)\\]])@[\\w.]+"], ["n", "\\b\\d[\\d_]*(?:\\.\\d+)?(?:[eE][+-]?\\d+)?\\b"], ["k", PY_KW],
    ["n", "\\b(?:True|False|None|self|cls)\\b"],
    ["b", "\\b(?:print|len|range|str|int|float|dict|list|set|tuple|open|isinstance|sum|min|max|sorted|enumerate|zip|map|any|all|type|super|round|abs)\\b(?=\\()"],
    ["f", "\\b[A-Za-z_]\\w*(?=\\()"]],
  bash: [["c", "(?:^|(?<=\\s))#[^\\n]*"], ["s", Q2], ["s", "'[^']*'"], ["v", "\\$\\{[^}\\n]*\\}|\\$\\w+"],
    ["n", "(?<=\\s)--?[A-Za-z][\\w-]*"], ["k", SH_KW], ["b", SH_CMD]],
  json: [["k", '"(?:\\\\.|[^"\\\\\\n])*"(?=\\s*:)'], ["s", Q2], ["n", "-?\\b\\d+(?:\\.\\d+)?(?:[eE][+-]?\\d+)?\\b"], ["b", "\\b(?:true|false|null)\\b"]],
  yaml: [["c", "#[^\\n]*"], ["k", "^[ \\t-]*[\\w.\\-\"]+(?=\\s*[:=])"], ["k", "^\\s*\\[[^\\]\\n]+\\]"], ["s", Q2], ["s", Q1], ["n", "\\b\\d+(?:\\.\\d+)?\\b"], ["b", "\\b(?:true|false|null|yes|no)\\b"]],
  dockerfile: [["c", "^\\s*#[^\\n]*"], ["k", "^\\s*(?:FROM|RUN|CMD|COPY|ADD|ENV|ARG|WORKDIR|EXPOSE|ENTRYPOINT|USER|VOLUME|HEALTHCHECK|LABEL|AS)\\b"], ["s", Q2], ["v", "\\$\\{?\\w+\\}?"], ["n", "(?<=\\s)--[\\w-]+"]]
};
export var ALIAS = { py: "python", sh: "bash", shell: "bash", zsh: "bash", console: "bash", yml: "yaml", toml: "yaml", docker: "dockerfile" };
export var ROTULO = { python: "Python", bash: "Terminal", json: "JSON", yaml: "Configuración", dockerfile: "Dockerfile", text: "Salida", markdown: "Markdown" };
var compiladas = {};
function compilar(lenguaje) {
  if (!compiladas[lenguaje]) {
    var reglas = REGLAS[lenguaje];
    compiladas[lenguaje] = {
      re: new RegExp(reglas.map(function (r) { return "(" + r[1] + ")"; }).join("|"), "gm"),
      clases: reglas.map(function (r) { return r[0]; })
    };
  }
  return compiladas[lenguaje];
}
export function resaltar(codigo, lenguaje) {
  var texto = codigo.textContent, c = compilar(lenguaje), re = c.re, ultimo = 0, m;
  var trozos = document.createDocumentFragment();
  re.lastIndex = 0;
  while ((m = re.exec(texto)) !== null) {
    if (m[0] === "") { re.lastIndex++; continue; }
    if (m.index > ultimo) trozos.appendChild(document.createTextNode(texto.slice(ultimo, m.index)));
    var k = 1; while (m[k] === undefined) k++;
    trozos.appendChild(crear("span", "tk-" + c.clases[k - 1], m[0]));
    ultimo = m.index + m[0].length;
  }
  if (ultimo < texto.length) trozos.appendChild(document.createTextNode(texto.slice(ultimo)));
  codigo.textContent = "";
  codigo.appendChild(trozos);
}
