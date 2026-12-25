#!/usr/bin/env python3
"""Precios por juego de ChollosGamer.

Cada día (GitHub Actions, precios.yml):
  1. Lee .github/precios/juegos.json (los juegos de pago con página de precios).
  2. Pide a Steam los precios de hoy (API pública appdetails, cc=es, todos de golpe).
  3. Lee el precio de cada juego en su ficha de Instant Gaming (meta itemprop="price"),
     despacio y sin saltarse ningún control: si nos bloquean, se deja de pedir y la
     web enseña solo el enlace.
  4. Lee de una vez los catálogos de afiliados de Loaded y Eneba (.github/motor/tiendas.py; Loaded solo
     con los secretos IMPACT_SID e IMPACT_TOKEN).
  5. Guarda los precios de hoy en datos/precios.json y el histórico en datos/historial.json (solo los cambios;
     ver historial.py), y rehace /precios/ y /precios/<juego>/ con su gráfica.

Uso:
  python3 .github/precios/precios.py            # descarga precios y rehace páginas
  python3 .github/precios/precios.py --sin-red  # solo rehace páginas con lo guardado
"""
import datetime as dt
import html
import json
import os
import re
import sys
import statistics
import time
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # también cuando lo carga intenciones/generar.py
import comparar
import historial
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "boletin"))
import avisos  # formularios de avisos por correo (apagados mientras boletin/config.json no tenga «usuario»)

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
JUEGOS = os.path.join(RAIZ, ".github", "precios", "juegos.json")
DATOS = os.path.join(RAIZ, "datos", "precios.json")
HISTORIAL = os.path.join(RAIZ, "datos", "historial.json")
WEB = "https://chollosgamer.es"
IGR = "?igr=gamer-deb35d"
UA = "Mozilla/5.0 (compatible; ChollosGamerPrecios/1.0; +https://chollosgamer.es/como-comprobamos-los-precios.html)"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
# Último cambio de plantilla de las fichas de precios. Subirla SOLO al cambiar de verdad su contenido: es la fecha mínima
# que llevan en el sitemap (la del día, aunque no cambie nada, hace que Google deje de fiarse de ella).
REVISION = "2026-12-24"
MAX_TITULO = 65
MAX_DIAS_IG = 3  # un precio de IG más viejo que esto no se enseña
# Loaded y Eneba salen de sus catálogos de afiliados (.github/motor/tiendas.py).
MAX_DIAS_CLAVES = 1     # el de hoy o el de ayer: si el catálogo falla dos días, deja de enseñarse
MINIMO_CLAVE = 0.05     # por debajo del 5 % del precio normal de Steam suele ser otra cosa (como en motor.py)
COMISION = (100, 0.15)  # Eneba cobra comisión aparte: solo «gana» si mejora en más de 1 € o un 15 % (como en motor.py)

try:
    from zoneinfo import ZoneInfo
    MADRID = ZoneInfo("Europe/Madrid")
except Exception:  # pragma: no cover
    MADRID = dt.timezone(dt.timedelta(hours=1))


def esc(t):
    return html.escape(str(t), quote=True)


def euros(cent):
    e, c = divmod(int(round(cent)), 100)
    s = f"{e:,}".replace(",", ".")
    return f"{s},{c:02d} €"


def fecha_larga(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def fecha_corta(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.day} de {MESES[d.month - 1]}"


def pedir(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es-ES,es;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


# ---------------------------------------------------------------- precios
def precios_steam(juegos):
    """{appid: {"inicial", "final", "desc"} | "gratis"}. Lotes de 40."""
    ids = [str(j["steam"]) for j in juegos]
    out = {}
    for i in range(0, len(ids), 40):
        lote = ",".join(ids[i:i + 40])
        url = f"https://store.steampowered.com/api/appdetails?appids={lote}&cc=es&l=spanish&filters=price_overview"
        for intento in range(3):
            try:
                _, txt = pedir(url)
                datos = json.loads(txt) or {}
                break
            except Exception as e:  # red o límite de Steam: esperar y repetir
                print(f"Steam: fallo ({e}), reintento {intento + 1}")
                time.sleep(20)
        else:
            continue
        for k, v in datos.items():
            if not v or not v.get("success"):
                continue
            d = v.get("data")
            po = d.get("price_overview") if isinstance(d, dict) else None
            if not po:
                out[k] = "gratis"
            elif po.get("currency") == "EUR":
                out[k] = {"inicial": po["initial"], "final": po["final"], "desc": po["discount_percent"]}
        time.sleep(2)
    return out


# Desde un servidor de EE. UU. (GitHub Actions) Instant Gaming da «content» en DÓLARES; el precio en euros está en data-price-eur.
RE_PRECIO_EUR = re.compile(r'<meta itemprop="price"[^>]*data-price-eur="([0-9.]+)"')
RE_PRECIO = re.compile(r'<meta itemprop="price" content="([0-9.]+)"')
RE_MONEDA = re.compile(r'<meta itemprop="priceCurrency" content="(\w+)"')
RE_STOCK = re.compile(r'<meta itemprop="availability" content="[^"]*/(\w+)"')


def precio_ig(url):
    """(céntimos, hay_stock) o None. Lanza PermissionError si nos bloquean."""
    try:
        status, txt = pedir(url)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429, 503):
            raise PermissionError(e.code)
        return None
    m = RE_PRECIO_EUR.search(txt)
    if not m:
        moneda = RE_MONEDA.search(txt)
        m = RE_PRECIO.search(txt) if moneda and moneda.group(1) == "EUR" else None  # nunca otra moneda como si fueran euros
    if not m:
        if "challenge-platform" in txt or "cf-chl" in txt or "Just a moment" in txt:
            raise PermissionError("control")
        return None
    if float(m.group(1)) <= 0:
        return None  # fichas sin precio (agotadas o por salir)
    s = RE_STOCK.search(txt)
    return int(round(float(m.group(1)) * 100)), (not s or s.group(1) == "InStock")


def migrar(datos, h):
    """Pasa el histórico antiguo de Steam (un punto por día dentro de precios.json) a historial.json. Solo actúa la primera vez.
    El de Instant Gaming no se pasa: hasta el 22 dic 2026 se guardó en dólares por error."""
    for juego, g in datos["juegos"].items():
        if "hist" not in g:
            continue
        for fecha, steam, _ in g.pop("hist"):
            historial.anotar(h, juego, "steam", fecha, steam)
        g.pop("ig", None)


def actualizar(juegos, datos, h, hoy):
    st = precios_steam(juegos)
    print(f"Steam: {len(st)} de {len(juegos)} juegos")
    if len(st) < len(juegos) * 0.8:
        print("Steam devolvió pocos juegos: no toco los precios de Steam de hoy.")
        st = {}
    bloqueado = False
    ig_ok = 0
    for j in juegos:
        g = datos["juegos"].setdefault(j["id"], {})
        s = st.get(str(j["steam"]))
        if isinstance(s, dict):
            g["steam"] = dict(s, fecha=hoy)
        elif s == "gratis":
            g["steam"] = {"gratis": True, "fecha": hoy}
        if j.get("ig") and not bloqueado:
            try:
                r = precio_ig(j["ig"])
                if r:
                    g["ig"] = {"precio": r[0], "stock": r[1], "fecha": hoy}
                    ig_ok += 1
            except PermissionError as e:
                print(f"Instant Gaming nos ha frenado ({e}): paro aquí y no insisto.")
                bloqueado = True
            except Exception as e:
                print(f"IG {j['id']}: {e}")
            time.sleep(3)
        # histórico: se apunta solo si cambia. Sin lectura de hoy o sin stock = None (la gráfica se corta)
        sp = g.get("steam", {})
        ip = g.get("ig", {})
        if not sp.get("gratis"):
            historial.anotar(h, j["id"], "steam", hoy, sp.get("final") if sp.get("fecha") == hoy else None)
        if j.get("ig"):
            historial.anotar(h, j["id"], "ig", hoy, ip.get("precio") if ip.get("fecha") == hoy and ip.get("stock") else None)
    print(f"Instant Gaming: {ig_ok} precios")
    datos["actualizado"] = dt.datetime.now(MADRID).strftime("%Y-%m-%dT%H:%M")


def tiendas_motor():
    """.github/motor/tiendas.py. Se importa aquí dentro porque él importa este módulo."""
    ruta = os.path.join(RAIZ, ".github", "motor")
    if ruta not in sys.path:
        sys.path.append(ruta)
    import tiendas
    return tiendas


def creible(precio, steam):
    """Falso si es tan barato frente a su precio normal que seguramente no es este juego."""
    return not steam or steam.get("gratis") or precio >= steam["inicial"] * MINIMO_CLAVE


def actualizar_claves(juegos, datos, hoy):
    """Loaded y Eneba dan un catálogo con todo: se lee una vez para todos los juegos."""
    F = tiendas_motor()
    nombres = {str(j["steam"]): j["nombre"] for j in juegos}
    loaded, eneba = F.Loaded({}, nombres), F.Eneba(nombres)
    for clave, tienda, leida in (("loaded", loaded, bool(loaded.catalogo)), ("eneba", eneba, eneba.leida)):
        if not leida:
            continue  # sin catálogo de hoy no se toca nada: lo de ayer caduca solo
        for j in juegos:
            g = datos["juegos"].setdefault(j["id"], {})
            o = tienda.oferta(str(j["steam"]))
            if o and o.get("stock", True) and creible(o["precio"], g.get("steam")):
                g[clave] = {"precio": o["precio"], "enlace": o["afiliado"], "fecha": hoy}
                if o.get("region"):
                    g[clave]["region"] = o["region"]
            else:
                g.pop(clave, None)


# ---------------------------------------------------------------- plantilla
def trozos_comunes():
    """Cabecera, pie y meta comunes, copiados del índice de requisitos (así los cambios de menú llegan solos)."""
    src = open(os.path.join(RAIZ, "requisitos", "index.html"), encoding="utf-8").read()
    cab = src[src.index("<body>") + len("<body>"):src.index("<main")]
    cab = cab.replace(' aria-current="page"', "")
    pie = src[src.index("</main>") + len("</main>"):]
    meta = src[src.index("<!-- meta-comun -->"):src.index("<!-- /meta-comun -->") + len("<!-- /meta-comun -->")]
    csp = re.search(r'  <meta http-equiv="Content-Security-Policy"[^\n]*\n', meta).group(0)
    fijos = "".join(l + "\n" for l in meta.split("\n") if re.search(r'name="referrer"|theme-color|rel="icon"|apple-touch-icon', l))
    scripts = "".join(l + "\n" for l in meta.split("\n") if "visitas.js" in l or "navidad.js" in l)
    return cab, pie, csp, fijos, scripts


def marcar_menu(cab, ruta):
    """Marca en el menú la sección actual (trozos_comunes la devuelve sin marcar)."""
    return cab.replace(f'<a href="{ruta}">', f'<a href="{ruta}" aria-current="page">', 1)


def cabeza(titulo, desc, url, imagen, ldjson, extra=""):
    _, _, csp, fijos, scripts = COMUN
    csp = avisos.csp(csp)
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(titulo)}</title>
  <meta name="description" content="{esc(desc)}">
  <!-- meta-comun -->
{csp}{fijos}  <link rel="canonical" href="{url}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="ChollosGamer">
  <meta property="og:locale" content="es_ES">
  <meta property="og:title" content="{esc(titulo)}">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{imagen}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@ChollosGamerES">
  <script type="application/ld+json">{json.dumps(ldjson, ensure_ascii=False, separators=(",", ":"))}</script>
{scripts}  <!-- /meta-comun -->
{extra}  <link rel="stylesheet" href="/css/estilo.css">
  <link rel="stylesheet" href="/css/lo-mueve.css">
</head>
<body>"""


def tienda_ig(url):
    for clave, nombre in (("-steam", "Steam"), ("gog-com", "GOG"), ("rockstar", "Rockstar Games Launcher"),
                          ("ubisoft", "Ubisoft Connect"), ("ea-app", "EA app"), ("origin", "EA app"), ("battle-net", "Battle.net"),
                          ("epic", "Epic Games"), ("microsoft-store", "Microsoft Store")):
        if clave in url:
            return nombre
    return "PC"


def portada(j):
    """La misma imagen que usa la ficha de requisitos."""
    f = os.path.join(RAIZ, j["ficha"].strip("/"), "index.html")
    try:
        t = open(f, encoding="utf-8").read()
        m = re.search(r'<img class="ficha-portada" src="([^"]+)"', t)
        og = re.search(r'<meta property="og:image" content="([^"]+)"', t)
        return m.group(1), og.group(1)
    except Exception:
        return f"/img/juegos/ofertas/{j['steam']}.webp", f"{WEB}/img/juegos/ofertas/{j['steam']}.jpg"


def credito(img):
    """Crédito de la carátula. Las de /img/juegos/ofertas/ salen de Steam; de las demás no consta la tienda."""
    return "Carátula: Steam. Pertenece a su editora." if "/ofertas/" in img else "Imagen oficial del juego. Pertenece a su editora."


def eventos_steam():
    t = open(os.path.join(RAIZ, "articulos", "calendario-rebajas-steam.html"), encoding="utf-8").read()
    m = re.search(r"data-eventos='([^']+)'", t)
    return [e for e in json.loads(m.group(1)) if not e.get("s")] if m else []


def texto_rebajas(hoy):
    for e in eventos_steam():
        if e["i"] <= hoy <= e["f"]:
            return f"Las <strong>{esc(e['n'])}</strong> acaban el {fecha_corta(e['f'])}."
        if e["i"] > hoy:
            return f"Próximas grandes rebajas: <strong>{esc(e['n'])}</strong>, del {fecha_corta(e['i'])} al {fecha_corta(e['f'])}."
    return "Steam hace grandes rebajas en invierno, primavera, verano y otoño."


def vigente(g, hoy):
    """Precios que se pueden enseñar: Steam de hoy o ayer; IG de hace 3 días como mucho y con stock."""
    d0 = dt.date.fromisoformat(hoy)
    sp, ip = g.get("steam"), g.get("ig")
    if sp and (d0 - dt.date.fromisoformat(sp["fecha"])).days > 1:
        sp = None
    if ip and ((d0 - dt.date.fromisoformat(ip["fecha"])).days > MAX_DIAS_IG or not ip.get("stock")):
        ip = None
    return sp, ip


def vigente_claves(g, hoy):
    """(Loaded, Eneba) que se pueden enseñar. La reventa, solo si es más barata que Steam: si no, no pinta nada."""
    d0 = dt.date.fromisoformat(hoy)
    lo, en = (x if x and (d0 - dt.date.fromisoformat(x["fecha"])).days <= MAX_DIAS_CLAVES else None
              for x in (g.get("loaded"), g.get("eneba")))
    sp = vigente(g, hoy)[0]
    if en and not (sp and not sp.get("gratis") and en["precio"] < sp["final"]):
        en = None
    return lo, en


def clave_barata(ip, lo):
    """La clave más barata sin comisiones aparte (Instant Gaming o Loaded), o None."""
    return min((x for x in (ip, lo) if x), key=lambda x: x["precio"], default=None)


def con_comision(precio):
    return precio + max(COMISION[0], precio * COMISION[1])


def proximas_rebajas(hoy):
    """(nombre, inicio, ¿ya han empezado?, fin) de las grandes rebajas de Steam más cercanas, o None."""
    for e in eventos_steam():
        if hoy <= e["f"]:
            return e["n"], e["i"], e["i"] <= hoy, e["f"]
    return None


def momento(sp, ip, ms, hoy, con_historial):
    """(titular, explicación) de «¿Es buen momento para comprar?». Solo usa datos guardados y el calendario de Steam."""
    if not sp or sp.get("gratis"):
        return None
    reb = proximas_rebajas(hoy)
    clave = round(100 - ip["precio"] * 100 / sp["inicial"]) if ip and sp["inicial"] else 0
    if sp["desc"]:
        if ms and ms[0] < sp["final"]:
            return ("Puedes esperar un poco más",
                    f"Está rebajado, pero desde que lo seguimos ha llegado a costar {euros(ms[0])} en Steam.")
        visto = " y no lo hemos visto más barato desde que lo seguimos" if con_historial else ""
        if sp["desc"] >= 50:
            return ("Buen momento para comprar", f"Está a mitad de precio o menos en Steam (-{sp['desc']} %){visto}.")
        if sp["desc"] >= 25:
            return ("Buen momento si lo quieres ya", f"Tiene una rebaja decente en Steam (-{sp['desc']} %){visto}.")
        return ("Rebaja pequeña: sin prisa", f"Solo baja un {sp['desc']} % en Steam. En las grandes rebajas muchos juegos bajan más.")
    if clave >= 30:
        return ("En Steam, mejor esperar; la clave ya compensa",
                f"En Steam está a precio normal, pero la clave cuesta hoy un {clave} % menos que ese precio.")
    if reb and not reb[2]:
        return ("Mejor esperar si no tienes prisa",
                f"Hoy está a precio normal. Las próximas grandes rebajas empiezan el {fecha_corta(reb[1])}.")
    return ("Mejor esperar si no tienes prisa", "Hoy está a precio normal, sin rebaja en Steam.")


TODOS = []      # juegos con página de precios (se rellena en main)
MERCADO = {}    # id -> precios de hoy de cada juego (ver mercado)


def mercado(juegos, datos, hoy):
    """{id: {"nombre", "sp", "clave", "mejor", "desc"}} de los juegos con precio de hoy, para comparar unos con otros."""
    out = {}
    for j in juegos:
        g = datos["juegos"].get(j["id"], {})
        sp, ip = vigente(g, hoy)
        if not sp or sp.get("gratis") or not sp.get("inicial"):
            continue
        clave = clave_barata(ip, vigente_claves(g, hoy)[0])
        mejor = min([sp["final"]] + ([clave["precio"]] if clave else []))
        out[j["id"]] = {"nombre": j["nombre"], "sp": sp, "clave": clave, "mejor": mejor,
                        "desc": max(0, round(100 - mejor * 100 / sp["inicial"]))}
    return out


def frases_recorrido(h, juego, hoy):
    """Qué ha hecho el precio desde que lo medimos, tienda por tienda. Sin cambios, solo se dice si llevamos una semana mirando."""
    out = []
    for tienda, rotulo in (("steam", "Steam"), ("ig", "Instant Gaming")):
        r = historial.recorrido(h, juego, tienda, hoy)
        if not r:
            continue
        if r["cambios"]:
            f, de, a = r["cambios"][-1]
            veces = len(r["cambios"])
            t = f"<strong>En {rotulo}</strong> {'bajó' if a < de else 'subió'} de {euros(de)} a {euros(a)} el {fecha_corta(f)}"
            if veces > 1:
                t += f". Es su {veces}.º cambio desde el {fecha_corta(r['desde'])}, cuando costaba {euros(r['inicio'])}"
            out.append(t + ".")
        elif r["dias"] >= 7:
            out.append(f"<strong>En {rotulo}</strong> no se ha movido de {euros(r['inicio'])} en los {r['dias']} días que llevamos mirándolo.")
    return out


def frases_mercado(juego):
    """Cómo queda el precio de hoy frente al de los demás juegos que vigilamos."""
    x = MERCADO.get(juego)
    if not x or len(MERCADO) < 100:
        return []
    out, sp = [], x["sp"]
    rebajas = [y["sp"]["desc"] for y in MERCADO.values() if y["sp"]["desc"]]
    if sp["desc"] and len(rebajas) >= 30:
        mas, tipica = sum(d > sp["desc"] for d in rebajas), round(statistics.median(rebajas))
        if mas <= len(rebajas) * .15:
            out.append(f"Su -{sp['desc']} % es de las mayores rebajas de Steam hoy: " + (f"solo {mas} de los {len(rebajas)} juegos rebajados que vigilamos "
                       f"{'baja' if mas == 1 else 'bajan'} más." if mas else f"ninguno de los {len(rebajas)} juegos rebajados que vigilamos baja más."))
        elif sp["desc"] <= tipica - 10:
            out.append(f"La rebaja típica de hoy en Steam es del {tipica} %: {mas} juegos de los que vigilamos bajan más que este.")
        elif sp["desc"] >= tipica + 10:
            out.append(f"Su -{sp['desc']} % mejora la rebaja típica de hoy en Steam, que es del {tipica} %.")
    elif not sp["desc"] and len(rebajas) >= len(MERCADO) * .5:
        out.append(f"Es de los pocos sin rebaja: hoy la tienen en Steam {len(rebajas)} de los {len(MERCADO)} juegos que vigilamos.")

    t = comparar.genero(juego)
    grupo = [MERCADO[k]["mejor"] for k in comparar.grupos().get(t, ()) if k in MERCADO and k != juego]
    if t and len(grupo) >= comparar.MIN_GRUPO:
        de, caros = comparar.GENEROS[t], sum(p > x["mejor"] for p in grupo)
        if caros >= len(grupo) * .65:
            out.append(f"Está entre los baratos de su género: {caros} de los otros {len(grupo)} juegos {de} cuestan hoy más.")
        elif caros <= len(grupo) * .25:
            out.append(f"Está entre los caros de su género: solo {caros} de los otros {len(grupo)} juegos {de} cuestan hoy más." if caros
                       else f"Es el más caro hoy de los {len(grupo) + 1} juegos {de} que vigilamos.")
        else:
            out.append(f"El precio típico hoy de los juegos {de} es {euros(statistics.median(grupo))}: este está {'por encima' if x['mejor'] > statistics.median(grupo) else 'por debajo'}.")

    if x["clave"]:
        ahorro = sp["final"] - x["clave"]["precio"]
        ahorros = [y["sp"]["final"] - y["clave"]["precio"] for y in MERCADO.values() if y["clave"]]
        mejores = sum(a > ahorro for a in ahorros)
        if ahorro >= 300 and mejores <= len(ahorros) * .2:
            out.append(f"Es de los juegos en los que más se nota comprar la clave: te ahorras {euros(ahorro)} frente a Steam"
                       + (f", y solo {mejores} de los {len(ahorros)} con clave ahorran más." if mejores else ", más que en ningún otro."))
        elif ahorro < 0:
            out.append(f"Aquí la clave no compensa: cuesta {euros(-ahorro)} más que en Steam. Pasa hoy en {sum(a < 0 for a in ahorros)} de los {len(ahorros)} juegos con clave.")
    return out


def frase_pc(j):
    """Qué PC necesita, con enlace a su ficha de requisitos."""
    x = comparar.juegos().get(j["id"])
    enlace = f'<a href="{esc(j["ficha"])}">requisitos de {esc(j["nombre"])}</a>'
    if not x:
        return f"Antes de comprar, mira si tu PC lo mueve: {enlace}."
    n, p = comparar.nivel_ficha, comparar.puntos()
    altas = [g for g, clave, _ in sorted(comparar.GRAFICAS, key=lambda g: p[g[1]]) if comparar.se_sabe(x, p[clave]) and n(x, p[clave], clave) >= 3]
    ram = f"{comparar.gb(x['min']['ram'])} de RAM"
    if not comparar.se_sabe(x):  # sin gráfica mínima publicada solo se habla de las que llegan a la recomendada
        t = f" Para jugarlo en alto a 1080p, calcula desde una {altas[0]}." if altas and x.get("rec") else ""
        return f"<strong>Tu PC:</strong> pide como mínimo {ram}, pero no publica qué gráfica necesita.{t} Mira los {enlace}."
    if len(altas) == len(comparar.GRAFICAS):
        t = f"va en alto hasta con la {altas[0]}, la gráfica integrada de muchos portátiles"
    elif altas:
        t = f"para jugarlo en alto a 1080p, calcula desde una {altas[0]}"
    else:
        t = "es muy exigente: ninguna de las gráficas de nuestras comparativas lo mueve en alto"
    if x["min"].get("aprox"):  # solo da la memoria o la versión de DirectX: el nivel es una estimación
        return f"<strong>Tu PC:</strong> pide como mínimo {ram} y no nombra ningún modelo de gráfica; según nuestra estimación, {t}. Compruébalo en los {enlace}."
    minimo = esc(comparar.minimo(x))
    return f"<strong>Tu PC:</strong> pide como mínimo {minimo} y {ram}; {t}. Compruébalo en los {enlace}."


def parecidos(j):
    """Tabla con juegos del mismo tipo y su precio de hoy. Si hay bastantes más baratos, solo esos."""
    x = MERCADO.get(j["id"])
    todos = [k for k in comparar.parecidos(j["id"]) if k in MERCADO] if x else []
    if len(todos) < 3:
        return ""
    baratos = [k for k in todos if MERCADO[k]["mejor"] <= x["mejor"] * .8]
    if len(baratos) >= 4:
        sel, titulo = comparar.elegir(baratos, 6), f"Parecidos a {esc(j['nombre'])} por menos dinero"
    else:
        sel, titulo = comparar.elegir(todos, 6), f"Juegos parecidos a {esc(j['nombre'])}, a precio de hoy"
    este, filas = comparar.juegos()[j["id"]], ""
    for k in sel:
        y = MERCADO[k]
        rebaja = f' <span class="pr-desc">-{y["desc"]} %</span>' if y["desc"] else ""
        filas += (f'<tr><th scope="row"><a href="/precios/{k}/">{esc(y["nombre"])}</a></th><td>{euros(y["mejor"])}{rebaja}</td>'
                  f"<td>{comparar.frente(este, comparar.juegos()[k])}</td></tr>")
    comun = comparar.en_comun(j["id"], sel)
    intro = f"<p>Tienen en común: {comun}.</p>\n      " if comun else ""
    return f"""
    <section class="ficha-bloque" aria-labelledby="titulo-parecidos">
      <h2 class="titulo-seccion" id="titulo-parecidos">{titulo}</h2>
      {intro}<div class="tabla-scroll"><table class="tabla-comparar"><thead><tr><th scope="col">Juego</th><th scope="col">Desde</th><th scope="col">PC</th></tr></thead><tbody>{filas}</tbody></table></div>
      <p class="pr-enlaces"><a class="lm-enlace" href="/precios/">Precios de todos los juegos</a></p>
    </section>"""


def titulo_ficha(nombre):
    """Título de hasta 65 caracteres sin cortar palabras."""
    for t in (f"Precio de {nombre} en PC hoy: dónde es más barato", f"Precio de {nombre} en PC hoy", f"Precio de {nombre} hoy", f"Precio de {nombre}"):
        if len(t) <= MAX_TITULO:
            return t
    return t[:MAX_TITULO].rsplit(" ", 1)[0].rstrip(" ,:;-–|&") + "…"


def lista_tiendas(tiendas):
    """«en Steam», «en Steam y en Instant Gaming», «en Steam, Instant Gaming, Loaded y Eneba»."""
    if len(tiendas) < 3:
        return "en " + " y en ".join(tiendas)
    return "en " + ", ".join(tiendas[:-1]) + " y " + tiendas[-1]


def modificada(h, juego):
    """Fecha que lleva la ficha en el sitemap: la del último cambio de precio, no la del día."""
    return max(REVISION, historial.ultimo_cambio(h, juego) or REVISION)


def pagina_juego(j, g, h, hoy):
    sp, ip = vigente(g, hoy)
    lo, en = vigente_claves(g, hoy)
    con_steam = bool(sp) and not sp.get("gratis")
    nombre = j["nombre"]
    url = f"{WEB}/precios/{j['id']}/"
    img, og = portada(j)
    steam_url = f"https://store.steampowered.com/app/{j['steam']}/"
    ig_url = (j["ig"] + IGR) if j.get("ig") else None
    cuando = esc(fecha_larga(datos_globales["actualizado"]))
    hora = datos_globales["actualizado"][11:16]

    filas, ofertas = [], []
    normal = euros(sp["inicial"]) if con_steam else "—"

    def ahorro(precio):
        if con_steam and sp["inicial"] > precio:
            return f'<span class="pr-desc">-{round(100 - precio * 100 / sp["inicial"])} %</span>'
        return "—"

    def fila(tienda, tipo, precio_td, rebaja, url_tienda, clase="lm-enlace", afiliado=True):
        rel = "sponsored nofollow noopener" if afiliado else "noopener noreferrer"
        marca = '<span class="marca-afiliado">Enlace de afiliado</span>' if afiliado else ""
        vacia = ' class="pr-vacio"' if rebaja == "—" else ""  # en el móvil el guion no se enseña
        filas.append(f"""          <tr><th>{tienda} <span class="pr-tipo">{tipo}</span></th><td class="pr-precio">{precio_td}</td><td class="pr-normal">{normal}</td><td{vacia}>{rebaja}</td>
            <td class="pr-ir"><a class="{clase}" href="{esc(url_tienda)}" target="_blank" rel="{rel}">Ir a {tienda} ↗</a>{marca}</td></tr>""")

    if con_steam:
        rebaja = f'<span class="pr-desc">-{sp["desc"]} %</span>' if sp["desc"] else "Sin rebaja"
        fila("Steam", "tienda oficial", euros(sp["final"]), rebaja, steam_url, afiliado=False)
        ofertas.append(sp["final"])
    if ig_url:
        if ip:
            precio_td, ahorro_td = euros(ip["precio"]), ahorro(ip["precio"])
            ofertas.append(ip["precio"])
        else:
            precio_td, ahorro_td = "Míralo en la tienda", "—"
        fila("Instant Gaming", f'clave de {esc(tienda_ig(j["ig"]))}', precio_td, ahorro_td, ig_url, "lm-enlace lm-enlace-ig")
    if lo:
        fila("Loaded", "clave de Steam", euros(lo["precio"]), ahorro(lo["precio"]), lo["enlace"])
        ofertas.append(lo["precio"])
    if en:  # sin comisión de pago: por eso no entra en «ofertas» ni lleva porcentaje de rebaja
        fila("Eneba", "reventa, clave de Steam", f'desde {euros(en["precio"])} <span class="pr-tipo">+ comisión al pagar</span>', "—", en["enlace"])

    # quién gana: de las que no cobran comisión aparte, la más barata (en empate, Steam); la reventa, solo con margen
    if con_steam:
        precio, donde, enlace, plataforma = sp["final"], "Steam", steam_url, None
        if ip and ip["precio"] < precio:
            precio, donde, enlace, plataforma = ip["precio"], "Instant Gaming", ig_url, tienda_ig(j["ig"])
        if lo and lo["precio"] < precio:
            precio, donde, enlace, plataforma = lo["precio"], "Loaded", lo["enlace"], "Steam"
        rel = "noopener noreferrer" if donde == "Steam" else "sponsored nofollow noopener"
        marca = "" if donde == "Steam" else ' <span class="marca-afiliado">Enlace de afiliado</span>'
        if en and con_comision(en["precio"]) < precio:
            gana = (f'<p class="pr-gana-texto">Lo más barato hoy: <strong>desde {euros(en["precio"])}</strong> en Eneba, '
                    'una clave de Steam de reventa. Al pagar se suma una comisión que no está incluida: mira el total antes de comprar.</p>'
                    f'<a class="boton boton-principal" href="{esc(en["enlace"])}" target="_blank" rel="sponsored nofollow noopener">Ver en Eneba ↗</a>'
                    '<span class="marca-afiliado">Enlace de afiliado</span>'
                    f'<p>Si prefieres no comprar en reventa: <a href="{esc(enlace)}" target="_blank" rel="{rel}">{euros(precio)} en {donde}</a>.{marca}</p>')
        elif donde != "Steam":
            gana = (f'<p class="pr-gana-texto">Lo más barato hoy: <strong>{euros(precio)}</strong> en {donde} '
                    f'(clave de {esc(plataforma)}), {euros(sp["final"] - precio)} menos que en Steam.</p>'
                    f'<a class="boton boton-principal" href="{esc(enlace)}" target="_blank" rel="{rel}">Comprar en {donde} por {euros(precio)} ↗</a>'
                    '<span class="marca-afiliado">Enlace de afiliado</span>')
        elif ip or lo or en:
            aviso = " La reventa, con su comisión de pago, no mejora claramente ese precio." if en else " Hoy no compensa comprar la clave."
            gana = (f'<p class="pr-gana-texto">Lo más barato hoy: <strong>{euros(sp["final"])}</strong> en Steam, '
                    f'la tienda oficial.{aviso}</p>'
                    f'<a class="boton boton-principal" href="{steam_url}" target="_blank" rel="noopener noreferrer">Ver en Steam por {euros(sp["final"])} ↗</a>')
        else:
            gana = (f'<p class="pr-gana-texto">Precio de hoy en Steam: <strong>{euros(sp["final"])}</strong>'
                    + (f' (rebajado un {sp["desc"]} %)' if sp["desc"] else "") + ".</p>"
                    f'<a class="boton boton-principal" href="{steam_url}" target="_blank" rel="noopener noreferrer">Ver en Steam ↗</a>')
    else:
        gana = '<p class="pr-gana-texto">Hoy no hemos podido comprobar el precio. Míralo en la tienda con los botones de abajo.</p>'

    # ¿es buen momento? El consejo va en grande; debajo, los datos que lo explican
    ms, mi = historial.minimo(h, j["id"], "steam"), historial.minimo(h, j["id"], "ig")
    desde_st = historial.desde(h, j["id"], "steam")
    clave = clave_barata(ip, lo)
    mom = momento(sp, clave, ms, hoy, bool(desde_st and desde_st < hoy))
    momento_html = f'<p class="pr-momento"><strong>{mom[0]}.</strong> {mom[1]}</p>\n      ' if mom else ""
    minimos = [m for m in (ms and (ms[0], ms[1], "Steam"), mi and (mi[0], mi[1], "Instant Gaming")) if m]
    m0 = min(minimos) if minimos else None
    visto = "Lo más barato de la gráfica" if lo or en else "Lo más barato que lo hemos visto"  # la gráfica solo lleva Steam e IG
    nota_min = f"{visto}: <strong>{euros(m0[0])}</strong> en {m0[2]}, el {fecha_corta(m0[1])}. " if m0 else ""
    datos_html = "".join(f"<li>{f}</li>" for f in frases_recorrido(h, j["id"], hoy) + frases_mercado(j["id"]))
    datos_html = f"<ul>{datos_html}</ul>\n      " if datos_html else ""

    titulo = titulo_ficha(nombre)
    partes = []
    if sp and not sp.get("gratis"):
        partes.append(f"Steam {euros(sp['final'])}" + (f" (-{sp['desc']} %)" if sp["desc"] else ""))
    if clave:
        partes.append(f"clave desde {euros(clave['precio'])}")
    desc = f"Precio de {nombre} para PC hoy" + (": " + " y ".join(partes) if partes else "") + \
        ". Comparamos cada día y te decimos si es buen momento para comprarlo."
    if len(desc) > 160:
        desc = f"Precio de {nombre} para PC hoy, comparado cada día. Te decimos dónde es más barato y si es buen momento."
    if len(desc) > 160:
        desc = desc[:157].rsplit(" ", 1)[0] + "…"

    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "name": titulo, "description": desc, "url": url, "inLanguage": "es-ES",
         "dateModified": modificada(h, j["id"]), "isPartOf": {"@type": "WebSite", "name": "ChollosGamer", "url": WEB + "/"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": WEB + "/"},
            {"@type": "ListItem", "position": 2, "name": "Precios de juegos de PC", "item": WEB + "/precios/"},
            {"@type": "ListItem", "position": 3, "name": f"Precio de {nombre}", "item": url}]}]}
    if ofertas:
        ld["@graph"].append({"@type": "Product", "name": f"{nombre} (PC)", "image": og, "url": url, "description": desc, "category": "Videojuegos",
                             "offers": {"@type": "AggregateOffer", "priceCurrency": "EUR",
                                        "lowPrice": f"{min(ofertas) / 100:.2f}", "highPrice": f"{max(ofertas) / 100:.2f}",
                                        "offerCount": len(ofertas)}})

    devolucion = 'en Steam tienes 14 días si has jugado <a href="/articulos/devoluciones-steam.html">menos de 2 horas</a>.'
    if ig_url or lo or en:
        devolucion += " Con una clave depende de la tienda donde la compras."
    tiendas = ["Steam"] + (["Instant Gaming"] if ig_url else []) + (["Loaded"] if lo else []) + (["Eneba"] if en else [])
    verbo = "Comparamos" if len(tiendas) > 1 else "Miramos"
    nota_tabla = "Precios en euros con IVA para España. La clave se activa en la plataforma que pone debajo de cada tienda."
    reventa = ""
    if en:
        nota_tabla += " En Eneba, al pagar se suma una comisión que no está incluida."
        reventa = ("\n        <li><strong>En reventa</strong> (Eneba) la clave la vende un tercero: antes de pagar, "
                   "mira la valoración del vendedor y el total con la comisión.</li>")

    cab, pie, *_ = COMUN
    cab = marcar_menu(cab, "/precios/")
    return f"""{cabeza(titulo, desc, url, og, ld, '  <script src="/js/mi-lista.js" defer></script>' + chr(10) + '  <script src="/js/historial.js" defer></script>' + chr(10))}{cab}<main class="contenedor pagina-categoria ficha-requisitos ficha-precios">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <a href="/precios/">Precios</a> › <span>{esc(nombre)}</span></nav>
    <div class="ficha-cabecera">
      <img class="ficha-portada" src="{img}" alt="{esc(nombre)}" width="460" height="215">
      <div>
        <h1 class="titulo-categoria">Precio de {esc(nombre)} en PC: ¿dónde es más barato hoy?</h1>
        <p class="intro-categoria">{verbo} <strong>cada mañana</strong> el precio de {esc(nombre)} {lista_tiendas(tiendas)}, con su histórico y si es buen momento para comprarlo.</p>
        <p class="pr-fecha">Precios comprobados el {cuando} a las {hora}. Pueden cambiar en cualquier momento.</p>
      </div>
    </div>
    <small class="credito-imagen">{credito(img)}</small>

    <section class="ficha-bloque pr-gana" aria-labelledby="titulo-gana">
      <h2 class="titulo-seccion" id="titulo-gana">Lo más barato hoy</h2>
      {gana}
      <div><button type="button" class="ml-boton" id="ml-boton" data-juego="{j["id"]}" data-nombre="{esc(nombre)}" data-precio="{min(ofertas) if ofertas else 0}" aria-pressed="false" hidden>☆ Avísame cuando baje</button><a class="ml-ver lm-enlace" id="ml-ver" href="/mi-lista/" hidden>Ver mi lista</a></div>
    </section>
{avisos.bloque_juego(j)}
    <section class="ficha-bloque" aria-labelledby="titulo-tabla">
      <h2 class="titulo-seccion" id="titulo-tabla">Precios de hoy</h2>
      <div class="tabla-scroll"><table class="pr-tabla pr-hoy">
        <thead><tr><th>Tienda</th><th>Precio hoy</th><th>Precio normal</th><th>Rebaja</th><th></th></tr></thead>
        <tbody>
{chr(10).join(filas)}
        </tbody>
      </table></div>
      <p class="lm-nota">{nota_tabla}</p>
    </section>

    {historial.seccion(h, j["id"], nombre, hoy, nota_min)}

    <section class="ficha-bloque lm-explica" aria-labelledby="titulo-bueno">
      <h2 class="titulo-seccion" id="titulo-bueno">¿Es buen momento para comprar {esc(nombre)}?</h2>
      {momento_html}{datos_html}<p>{texto_rebajas(hoy)} <a href="/articulos/calendario-rebajas-steam.html">Calendario de rebajas</a>.</p>
    </section>

    <section class="ficha-bloque lm-explica" aria-labelledby="titulo-antes">
      <h2 class="titulo-seccion" id="titulo-antes">Antes de comprarlo</h2>
      <ul>
        <li>{frase_pc(j)}</li>
        <li><strong>Devolución:</strong> {devolucion}</li>{reventa}
      </ul>
    </section>
{parecidos(j)}
  </main>
{pie}"""


def pagina_indice(juegos, datos, hoy, fecha):
    tarjetas = []
    orden = []
    for j in juegos:
        g = datos["juegos"].get(j["id"], {})
        sp, ip = vigente(g, hoy)
        if not sp or sp.get("gratis"):
            continue
        clave = clave_barata(ip, vigente_claves(g, hoy)[0])  # la reventa no cuenta: falta su comisión
        mejor = min([sp["final"]] + ([clave["precio"]] if clave else []))
        desc = round(100 - mejor * 100 / sp["inicial"]) if sp["inicial"] else 0
        orden.append((-desc, j["nombre"].lower(), j, sp, clave, mejor, desc))
    orden.sort(key=lambda x: (x[0], x[1]))
    for _, _, j, sp, clave, mejor, desc in orden:
        img, _ = portada(j)
        cat = "rebajado" if sp["desc"] else "normal"
        plat = "barato" if mejor < 1000 else ("medio" if mejor < 3000 else "caro")
        busca = re.sub(r"[^a-z0-9 ]", " ", j["nombre"].lower().translate(str.maketrans("áéíóúüñ", "aeiouun")))
        linea = f"Steam: {euros(sp['final'])}" + (f" (-{sp['desc']} %)" if sp["desc"] else "")
        if clave:
            linea += f". Clave: {euros(clave['precio'])}"
        etq = f'<span class="etiqueta etq-ligero">-{desc} %</span>' if desc else '<span class="etiqueta etq-medio">Precio normal</span>'
        tarjetas.append(f"""        <div class="tarjeta tarjeta-ficha" data-cat="{cat}" data-plat="{plat}" data-busca="{esc(busca)}">
          <a href="/precios/{j["id"]}/"><img src="{img}" alt="{esc(j["nombre"])}" width="460" height="215" loading="lazy"></a>
          <div class="cuerpo">
            {etq}
            <h2><a href="/precios/{j["id"]}/">Precio de {esc(j["nombre"])}</a></h2>
            <p>Desde <strong>{euros(mejor)}</strong>. {linea}.</p>
          </div>
        </div>""")
    n = len(tarjetas)
    titulo = "Precios de juegos de PC hoy: Steam o clave, ¿dónde es más barato?"
    desc = f"Precio de hoy de {n} juegos de PC en Steam y en tiendas de claves, comparado cada mañana. Ordenados por rebaja, con el más barato de cada uno."
    url = WEB + "/precios/"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": titulo, "description": desc, "url": url, "inLanguage": "es-ES", "dateModified": fecha},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": WEB + "/"},
            {"@type": "ListItem", "position": 2, "name": "Precios de juegos de PC", "item": url}]}]}
    cab, pie, *_ = COMUN
    cab = marcar_menu(cab, "/precios/")
    hora = datos["actualizado"][11:16]
    return f"""{cabeza(titulo, desc, url, WEB + "/img/juegos/ofertas/1091500.jpg", ld, '  <script src="/js/soluciones.js" defer></script>' + chr(10))}{cab}<main class="contenedor pagina-categoria">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <span>Precios de juegos de PC</span></nav>
    <h1 class="titulo-categoria">Precios de juegos de PC hoy</h1>
    <p class="intro-categoria">El precio de <strong>{n} juegos</strong> en Steam y en tiendas de claves, comprobado cada mañana. Arriba, los que más han bajado. Entra en un juego para ver dónde es más barato y si es buen momento para comprarlo. Pulsa <strong>«Avísame cuando baje»</strong> y lo verás en <a href="/mi-lista/">tu lista</a>.</p>
    <p class="pr-fecha">Precios comprobados el {esc(fecha_larga(datos["actualizado"]))} a las {hora}.</p>
    <section class="bloque-articulos" aria-labelledby="lista-precios">
      <h2 class="titulo-seccion" id="lista-precios">Todos los juegos</h2>
      <div class="buscador-soluciones">
        <label for="busca-error">Busca tu juego</label>
        <input id="busca-error" type="search" placeholder="Escribe el juego, por ejemplo: Cyberpunk, Elden Ring…" autocomplete="off">
      </div>
      <div class="filtros filtros-soluciones" data-grupo="cat" aria-label="Rebaja">
        <span class="filtros-titulo">Steam</span>
        <button type="button" class="filtro activo" data-valor="todo">Todos</button>
        <button type="button" class="filtro" data-valor="rebajado">Rebajados hoy</button>
        <button type="button" class="filtro" data-valor="normal">A precio normal</button>
      </div>
      <div class="filtros filtros-soluciones filtros-compactos" data-grupo="plat" aria-label="Precio">
        <span class="filtros-titulo">Precio</span>
        <button type="button" class="filtro activo" data-valor="todo">Todos</button>
        <button type="button" class="filtro" data-valor="barato">Menos de 10 €</button>
        <button type="button" class="filtro" data-valor="medio">De 10 a 30 €</button>
        <button type="button" class="filtro" data-valor="caro">Más de 30 €</button>
      </div>
      <p class="resultado-busqueda" id="resultado-busqueda" data-nombre="juego|juegos" aria-live="polite"></p>
      <small class="credito-imagen">Carátulas: Steam. Pertenecen a sus editoras.</small>
      <div class="rejilla">
        <span hidden></span>
{chr(10).join(tarjetas)}
      </div>
      <p class="sin-resultados" id="sin-resultados" hidden>No tenemos ese juego todavía. Míralo en <a href="/minimos-historicos/">mínimos históricos</a> o pídenoslo por Telegram.</p>
    </section>
  </main>
{pie}"""


def pagina_mi_lista():
    titulo = "Mi lista: avísame cuando bajen mis juegos"
    desc = "Guarda los juegos de PC que quieres y mira de un vistazo cuáles han bajado de precio desde que los guardaste. Sin registrarte."
    url = WEB + "/mi-lista/"
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "description": desc, "url": url, "inLanguage": "es-ES"}
    cab, pie, *_ = COMUN
    correo = avisos.bloque_mi_lista()
    bloque = f"""    <section class="ficha-bloque lm-explica" aria-labelledby="titulo-avisos">
      <h2 class="titulo-seccion" id="titulo-avisos">¿Quieres el aviso en el móvil?</h2>{correo}
    </section>
""" if correo else ""
    return f"""{cabeza(titulo, desc, url, WEB + "/img/juegos/ofertas/1091500.jpg", ld, '  <script src="/js/mi-lista.js" defer></script>' + chr(10))}{cab}<main class="contenedor pagina-categoria">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <a href="/precios/">Precios</a> › <span>Mi lista</span></nav>
    <h1 class="titulo-categoria">Mi lista: avísame cuando baje</h1>
    <p class="intro-categoria">Los juegos que has guardado con el botón <strong>«Avísame cuando baje»</strong>, comparados con el precio de hoy (lo comprobamos cada mañana). Se guarda <strong>solo en este navegador</strong>: no hace falta registrarse y no sale de tu dispositivo.</p>
    <p class="ml-resumen" id="ml-resumen" aria-live="polite" hidden></p>
    <div class="ml-lista" id="ml-lista"></div>
    <p id="ml-vacia" hidden>Tu lista está vacía. Entra en <a href="/precios/">los precios de cualquier juego</a> y pulsa «Avísame cuando baje».</p>
{bloque}  </main>
{pie}"""


# ---------------------------------------------------------------- fichas y sitemap
MARCA = "<!-- precios-juego -->"


def enlazar_ficha(j):
    """Pone en la ficha de requisitos un botón a la página de precios (una sola vez)."""
    f = os.path.join(RAIZ, j["ficha"].strip("/"), "index.html")
    if not os.path.exists(f):
        return False
    t = open(f, encoding="utf-8").read()
    if MARCA in t:
        return False
    boton = f'{MARCA}<a class="lm-enlace" href="/precios/{j["id"]}/">Precios de hoy: Steam o clave</a>\n        '
    nuevo = t.replace('<a class="lm-enlace" href="/pc/#ofertas">', boton + '<a class="lm-enlace" href="/pc/#ofertas">', 1)
    if nuevo == t:
        return False
    open(f, "w", encoding="utf-8").write(nuevo)
    return True


def sitemap(fechas):
    """fechas: {dirección: fecha}. None = no ha cambiado: se deja la que tenía."""
    f = os.path.join(RAIZ, "sitemap.xml")
    t = open(f, encoding="utf-8").read()
    viejas = dict(re.findall(r"<loc>([^<]*)</loc><lastmod>([^<]*)</lastmod>", t))
    nuevas = {u: d or viejas.get(u) or REVISION for u, d in fechas.items()}
    t = re.sub(r"(<loc>([^<]*)</loc><lastmod>)[^<]*", lambda m: m.group(1) + nuevas.get(m.group(2), viejas[m.group(2)]), t)
    t = t.replace("</urlset>", "".join(f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in nuevas.items() if u not in viejas) + "</urlset>")
    open(f, "w", encoding="utf-8").write(t)
    return viejas


def main():
    global COMUN, datos_globales
    sin_red = "--sin-red" in sys.argv
    juegos = json.load(open(JUEGOS, encoding="utf-8"))
    datos = json.load(open(DATOS, encoding="utf-8")) if os.path.exists(DATOS) else {"desde": None, "juegos": {}}
    h = historial.leer(HISTORIAL)
    migrar(datos, h)
    hoy = dt.datetime.now(MADRID).date().isoformat()
    if not sin_red:
        actualizar(juegos, datos, h, hoy)
        try:
            actualizar_claves(juegos, datos, hoy)
        except Exception as e:  # un catálogo roto no puede dejar la web sin los precios de Steam e Instant Gaming
            print("Loaded y Eneba:", type(e).__name__, e)
    datos["desde"] = datos.get("desde") or hoy
    datos_globales = datos
    COMUN = trozos_comunes()
    os.makedirs(os.path.dirname(DATOS), exist_ok=True)
    with open(DATOS, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    historial.guardar(HISTORIAL, h)
    hoy_datos = datos["actualizado"][:10]
    con_pagina = []
    def tiene_pagina(x):
        sp0 = datos["juegos"].get(x["id"], {}).get("steam")
        return bool(sp0) and not sp0.get("gratis")
    comparar.comprobar()
    TODOS[:] = [x for x in juegos if tiene_pagina(x)]
    MERCADO.clear()
    MERCADO.update(mercado(TODOS, datos, hoy_datos))
    # Lista de nombres para el buscador de /buscar/ (los precios los lee del navegador en datos/precios.json)
    os.makedirs(os.path.join(RAIZ, "buscar"), exist_ok=True)
    with open(os.path.join(RAIZ, "buscar", "juegos.json"), "w", encoding="utf-8") as fh:
        json.dump([[x["id"], x["nombre"]] for x in sorted(TODOS, key=lambda y: y["nombre"].lower())], fh, ensure_ascii=False, separators=(",", ":"))
    for j in juegos:
        g = datos["juegos"].get(j["id"], {})
        sp = g.get("steam")
        if not sp or sp.get("gratis"):
            continue  # los gratis no necesitan página de precios
        d = os.path.join(RAIZ, "precios", j["id"])
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(pagina_juego(j, g, h, hoy_datos))
        enlazar_ficha(j)
        con_pagina.append(j)
    open(os.path.join(RAIZ, "precios", "index.html"), "w", encoding="utf-8").write(pagina_indice(juegos, datos, hoy_datos, max((modificada(h, x["id"]) for x in con_pagina), default=hoy_datos)))
    os.makedirs(os.path.join(RAIZ, "mi-lista"), exist_ok=True)
    open(os.path.join(RAIZ, "mi-lista", "index.html"), "w", encoding="utf-8").write(pagina_mi_lista())
    if avisos.configurado():
        os.makedirs(os.path.join(RAIZ, "avisos"), exist_ok=True)
        pagina = avisos.pagina_avisos if avisos.activo() else avisos.pagina_pausa
        open(os.path.join(RAIZ, "avisos", "index.html"), "w", encoding="utf-8").write(pagina(cabeza, COMUN))
    avisos.aplicar_legal()
    fechas = {f"{WEB}/precios/{x['id']}/": modificada(h, x["id"]) for x in con_pagina}
    viejas = sitemap({WEB + "/precios/": max(fechas.values(), default=hoy_datos), WEB + "/mi-lista/": None, **fechas})
    avisos.sitemap(viejas.get(WEB + "/avisos/", hoy_datos))  # página fija: conserva su fecha
    print(f"Páginas de precios: {len(con_pagina)}")


COMUN = None
datos_globales = None

if __name__ == "__main__":
    main()
