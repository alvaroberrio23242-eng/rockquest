import html, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, ".")
from app import create_app
from app.models.banda import Banda
from app.models.grammy import Grammy
from app.models.linea_tiempo_data import HITOS
from app.services.utils import slugify

UA = {"User-Agent": "RutaRockera/1.0 (berriobenjamin16@gmail.com)"}
DEST = Path("app/static/images")

def abrir(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()

def api(sitio, **p):
    p.update(action="query", format="json")
    return json.loads(abrir(f"https://{sitio}/w/api.php?" + urllib.parse.urlencode(p))).get("query", {})

def buscar(sitio, texto):
    q = api(sitio, generator="search", gsrsearch=texto, gsrlimit=3,
            prop="pageimages", piprop="name", pilicense="free")
    for pag in sorted(q.get("pages", {}).values(), key=lambda x: x["index"]):
        archivo = pag.get("pageimage", "")
        if not archivo.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        info = api("commons.wikimedia.org", titles="File:" + archivo, prop="imageinfo",
                   iiprop="url|extmetadata", iiurlwidth=640)
        for f in info.get("pages", {}).values():
            if "imageinfo" in f:
                return f["imageinfo"][0]
    return None

def limpio(valor):
    return re.sub("<[^>]+>", "", html.unescape(valor or "")).strip()

app = create_app()
with app.app_context():
    tareas = [("bandas", b.nombre, "en.wikipedia.org", b.nombre + " rock band") for b in Banda.query]
    tareas += [("grammys", g.ganador, "en.wikipedia.org", g.ganador + " musician") for g in Grammy.query]
    tareas += [("linea", h["titulo"], "es.wikipedia.org", h["titulo"]) for h in HITOS]

registro = DEST / "creditos.json"
creditos = json.loads(registro.read_text("utf-8")) if registro.exists() else {}
faltan = []
for cat, nombre, sitio, texto in dict.fromkeys(tareas):
    carpeta = DEST / cat
    carpeta.mkdir(parents=True, exist_ok=True)
    slug = slugify(nombre)
    if list(carpeta.glob(slug + ".*")):
        continue
    try:
        i = buscar(sitio, texto)
        if not i:
            faltan.append(f"{cat}: {nombre}")
            continue
        url = i.get("thumburl") or i["url"]
        ext = ".png" if urllib.parse.urlparse(url).path.lower().endswith(".png") else ".jpg"
        (carpeta / (slug + ext)).write_bytes(abrir(url))
        m = i.get("extmetadata", {})
        creditos[f"{cat}/{slug}{ext}"] = [nombre, limpio(m.get("Artist", {}).get("value")),
            limpio(m.get("LicenseShortName", {}).get("value")), i["descriptionurl"]]
        print("OK", cat, nombre)
        time.sleep(1)
    except Exception as e:
        faltan.append(f"{cat}: {nombre} ({e})")

registro.write_text(json.dumps(creditos, ensure_ascii=False, indent=1), "utf-8")
filas = "".join(
    f'<li>{html.escape(n)}: {html.escape(a or "autor en la fuente")}, {html.escape(l)} '
    f'(<a href="{html.escape(u)}">fuente</a>)</li>' for n, a, l, u in creditos.values())
(DEST / "creditos.html").write_text(
    f'<!doctype html><meta charset="utf-8"><title>Creditos</title><h1>Creditos de fotos</h1><ul>{filas}</ul>', "utf-8")
print(f"Fotos: {len(creditos)} | Sin foto: {len(faltan)}")
print("\n".join(faltan))