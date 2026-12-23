#!/usr/bin/env python3
"""Precios por juego de ChollosGamer.

Cada día (GitHub Actions, precios.yml):
  1. Lee .github/precios/juegos.json (los juegos de pago con página de precios).
  2. Pide a Steam los precios de hoy (API pública appdetails, cc=es, todos de golpe).
  3. Lee el precio de cada juego en su ficha de Instant Gaming (meta itemprop="price"),
     despacio y sin saltarse ningún control: si nos bloquean, se deja de pedir y la
     web enseña solo el enlace.
  4. Guarda los precios de hoy en datos/precios.json y el histórico en datos/historial.json (solo los cambios;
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
import time
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # también cuando lo carga intenciones/generar.py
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
MAX_DIAS_IG = 3  # un precio de IG más viejo que esto no se enseña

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


def eventos_steam():
    t = open(os.path.join(RAIZ, "articulos", "calendario-rebajas-steam.html"), encoding="utf-8").read()
    m = re.search(r"data-eventos='([^']+)'", t)
    return [e for e in json.loads(m.group(1)) if not e.get("s")] if m else []


def texto_rebajas(hoy, rebajado):
    for e in eventos_steam():
        if e["i"] <= hoy <= e["f"]:
            return (f"Ahora mismo están las <strong>{esc(e['n'])}</strong>, hasta el {fecha_corta(e['f'])}. "
                    "Es cuando más juegos bajan a la vez.")
        if e["i"] > hoy:
            return (f"Las próximas grandes rebajas son las <strong>{esc(e['n'])}</strong>: del {fecha_corta(e['i'])} "
                    f"al {fecha_corta(e['f'])}." + ("" if rebajado else " Hoy no está rebajado: si no tienes prisa, puede merecer la pena esperar."))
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


OFFSETS_REL = (1, 13, 41, 97)
TODOS = []   # lista de juegos (se rellena en main) para el bloque «Juegos parecidos»


def relacionados(j):
    """6 enlaces distintos por ficha (reparto circular: cada ficha recibe enlaces de otras)."""
    ids = [x["id"] for x in TODOS]
    if j["id"] not in ids:
        return ""
    i, n, res = ids.index(j["id"]), len(ids), []
    for o in OFFSETS_REL:
        for k in ((i + o) % n, (i - o) % n):
            if k != i and k not in res and len(res) < 6:
                res.append(k)
    lis = "".join(f'<li><a href="/precios/{TODOS[k]["id"]}/">Precio de {esc(TODOS[k]["nombre"])}</a></li>' for k in res)
    return f'<section class="ficha-bloque"><h2 class="titulo-seccion">Otros juegos que vigilamos</h2><ul>{lis}</ul></section>'


def pagina_juego(j, g, h, hoy):
    sp, ip = vigente(g, hoy)
    nombre = j["nombre"]
    url = f"{WEB}/precios/{j['id']}/"
    img, og = portada(j)
    steam_url = f"https://store.steampowered.com/app/{j['steam']}/"
    ig_url = (j["ig"] + IGR) if j.get("ig") else None
    cuando = esc(fecha_larga(datos_globales["actualizado"]))
    hora = datos_globales["actualizado"][11:16]

    filas, ofertas = [], []
    if sp and not sp.get("gratis"):
        rebaja = f'<span class="pr-desc">-{sp["desc"]} %</span>' if sp["desc"] else "Sin rebaja"
        filas.append(f"""          <tr><th>Steam <span class="pr-tipo">tienda oficial</span></th><td class="pr-precio">{euros(sp["final"])}</td><td>{euros(sp["inicial"])}</td><td>{rebaja}</td>
            <td><a class="lm-enlace" href="{steam_url}" target="_blank" rel="noopener noreferrer">Ir a Steam ↗</a></td></tr>""")
        ofertas.append(sp["final"])
    if ig_url:
        if ip:
            ahorro = ""
            if sp and not sp.get("gratis") and sp["inicial"] > ip["precio"]:
                ahorro = f'<span class="pr-desc">-{round(100 - ip["precio"] * 100 / sp["inicial"])} %</span>'
            precio_td, ahorro_td = euros(ip["precio"]), (ahorro or "—")
            ofertas.append(ip["precio"])
        else:
            precio_td, ahorro_td = "Míralo en la tienda", "—"
        filas.append(f"""          <tr><th>Instant Gaming <span class="pr-tipo">clave de {esc(tienda_ig(j["ig"]))}</span></th><td class="pr-precio">{precio_td}</td><td>{euros(sp["inicial"]) if sp and not sp.get("gratis") else "—"}</td><td>{ahorro_td}</td>
            <td><a class="lm-enlace lm-enlace-ig" href="{esc(ig_url)}" target="_blank" rel="sponsored nofollow noopener">Ir a Instant Gaming ↗</a><span class="marca-afiliado">Enlace de afiliado</span></td></tr>""")

    # quién gana
    if sp and not sp.get("gratis") and ip:
        if ip["precio"] < sp["final"]:
            dif = sp["final"] - ip["precio"]
            gana = (f'<p class="pr-gana-texto">Lo más barato hoy: <strong>{euros(ip["precio"])}</strong> en Instant Gaming '
                    f'(clave de {esc(tienda_ig(j["ig"]))}), {euros(dif)} menos que en Steam.</p>'
                    f'<a class="boton boton-principal" href="{esc(ig_url)}" target="_blank" rel="sponsored nofollow noopener">Comprar en Instant Gaming por {euros(ip["precio"])} ↗</a>'
                    '<span class="marca-afiliado">Enlace de afiliado</span>')
        else:
            gana = (f'<p class="pr-gana-texto">Lo más barato hoy: <strong>{euros(sp["final"])}</strong> en Steam, '
                    'la tienda oficial. Hoy no compensa comprar la clave.</p>'
                    f'<a class="boton boton-principal" href="{steam_url}" target="_blank" rel="noopener noreferrer">Ver en Steam por {euros(sp["final"])} ↗</a>')
    elif sp and not sp.get("gratis"):
        gana = (f'<p class="pr-gana-texto">Precio de hoy en Steam: <strong>{euros(sp["final"])}</strong>'
                + (f' (rebajado un {sp["desc"]} %)' if sp["desc"] else "") + ".</p>"
                f'<a class="boton boton-principal" href="{steam_url}" target="_blank" rel="noopener noreferrer">Ver en Steam ↗</a>')
    else:
        gana = '<p class="pr-gana-texto">Hoy no hemos podido comprobar el precio. Míralo en la tienda con los botones de abajo.</p>'

    # ¿es buen precio?
    juicio = []
    ms, mi = historial.minimo(h, j["id"], "steam"), historial.minimo(h, j["id"], "ig")
    desde_st, desde_ig = historial.desde(h, j["id"], "steam"), historial.desde(h, j["id"], "ig")
    mom = momento(sp, ip, ms, hoy, bool(desde_st and desde_st < hoy))
    momento_html = f'<p class="pr-momento"><strong>{mom[0]}.</strong> {mom[1]}</p>\n      ' if mom else ""
    minimos = [m for m in (ms and (ms[0], ms[1], "Steam"), mi and (mi[0], mi[1], "Instant Gaming")) if m]
    m0 = min(minimos) if minimos else None
    nota_min = f"Lo más barato que lo hemos visto: <strong>{euros(m0[0])}</strong> en {m0[2]}, el {fecha_corta(m0[1])}. " if m0 else ""
    if sp and not sp.get("gratis"):
        if ms and ms[0] < sp["final"]:
            juicio.append(f"En Steam lo hemos visto más barato: <strong>{euros(ms[0])}</strong> el {fecha_corta(ms[1])}.")
        elif sp["desc"] and desde_st and desde_st < hoy:
            juicio.append(f"En Steam está al precio más bajo que hemos visto desde que lo seguimos ({fecha_corta(desde_st)}).")
        elif not sp["desc"]:
            juicio.append("En Steam está a su precio normal, sin rebaja.")
    if ip:
        if mi and mi[0] < ip["precio"]:
            juicio.append(f"En Instant Gaming lo hemos visto a <strong>{euros(mi[0])}</strong> el {fecha_corta(mi[1])}.")
        elif desde_ig and desde_ig < hoy:
            juicio.append(f"En Instant Gaming está al precio más bajo que hemos visto desde el {fecha_corta(desde_ig)}.")
    juicio_html = " ".join(juicio) or "Acabamos de empezar a seguir este juego: aún no tenemos precios guardados con los que compararlo."

    titulo = f"Precio de {nombre} en PC hoy: dónde es más barato"
    if len(titulo) > 65:
        titulo = f"Precio de {nombre} en PC hoy"
    if len(titulo) > 65:
        titulo = f"{nombre}: precio hoy"[:65]
    partes = []
    if sp and not sp.get("gratis"):
        partes.append(f"Steam {euros(sp['final'])}" + (f" (-{sp['desc']} %)" if sp["desc"] else ""))
    if ip:
        partes.append(f"clave desde {euros(ip['precio'])}")
    desc = f"Precio de {nombre} para PC hoy" + (": " + " y ".join(partes) if partes else "") + \
        ". Comparamos cada día y te decimos si es buen momento para comprarlo."
    if len(desc) > 160:
        desc = f"Precio de {nombre} para PC hoy, comparado cada día. Te decimos dónde es más barato y si es buen momento."
    if len(desc) > 160:
        desc = desc[:157].rsplit(" ", 1)[0] + "…"

    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "name": titulo, "description": desc, "url": url, "inLanguage": "es-ES",
         "dateModified": hoy, "isPartOf": {"@type": "WebSite", "name": "ChollosGamer", "url": WEB + "/"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": WEB + "/"},
            {"@type": "ListItem", "position": 2, "name": "Precios de juegos de PC", "item": WEB + "/precios/"},
            {"@type": "ListItem", "position": 3, "name": f"Precio de {nombre}", "item": url}]}]}
    if ofertas:
        ld["@graph"].append({"@type": "Product", "name": f"{nombre} (PC)", "image": og, "category": "Videojuegos",
                             "offers": {"@type": "AggregateOffer", "priceCurrency": "EUR",
                                        "lowPrice": f"{min(ofertas) / 100:.2f}", "highPrice": f"{max(ofertas) / 100:.2f}",
                                        "offerCount": len(ofertas)}})

    cab, pie, *_ = COMUN
    return f"""{cabeza(titulo, desc, url, og, ld, '  <script src="/js/mi-lista.js" defer></script>' + chr(10) + '  <script src="/js/historial.js" defer></script>' + chr(10))}{cab}<main class="contenedor pagina-categoria ficha-requisitos ficha-precios">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <a href="/precios/">Precios</a> › <span>{esc(nombre)}</span></nav>
    <div class="ficha-cabecera">
      <img class="ficha-portada" src="{img}" alt="{esc(nombre)}" width="460" height="215">
      <div>
        <h1 class="titulo-categoria">Precio de {esc(nombre)} en PC: ¿dónde es más barato hoy?</h1>
        <p class="intro-categoria">Comparamos <strong>cada mañana</strong> el precio de {esc(nombre)} en Steam y en Instant Gaming, y guardamos el histórico para decirte si es buen momento para comprarlo.</p>
        <p class="pr-fecha">Precios comprobados el {cuando} a las {hora}. Pueden cambiar en cualquier momento.</p>
      </div>
    </div>

    <section class="ficha-bloque pr-gana" aria-labelledby="titulo-gana">
      <h2 class="titulo-seccion" id="titulo-gana">Lo más barato hoy</h2>
      {gana}
      <div><button type="button" class="ml-boton" id="ml-boton" data-juego="{j["id"]}" data-nombre="{esc(nombre)}" data-precio="{min(ofertas) if ofertas else 0}" aria-pressed="false" hidden>☆ Avísame cuando baje</button><a class="ml-ver lm-enlace" id="ml-ver" href="/mi-lista/" hidden>Ver mi lista</a></div>
    </section>
{avisos.bloque_juego(j)}
    <section class="ficha-bloque" aria-labelledby="titulo-tabla">
      <h2 class="titulo-seccion" id="titulo-tabla">Precios de hoy</h2>
      <div class="tabla-scroll"><table class="pr-tabla">
        <thead><tr><th>Tienda</th><th>Precio hoy</th><th>Precio normal</th><th>Rebaja</th><th></th></tr></thead>
        <tbody>
{chr(10).join(filas)}
        </tbody>
      </table></div>
      <p class="lm-nota">Precios en euros con IVA para España. La clave se activa en la plataforma que pone entre paréntesis.</p>
    </section>

    {historial.seccion(h, j["id"], nombre, hoy, nota_min)}

    <section class="ficha-bloque lm-explica" aria-labelledby="titulo-bueno">
      <h2 class="titulo-seccion" id="titulo-bueno">¿Es buen momento para comprar {esc(nombre)}?</h2>
      {momento_html}<p>{juicio_html}</p>
      <p>{texto_rebajas(hoy, bool(sp and sp.get("desc")))} <a href="/articulos/calendario-rebajas-steam.html">Ver el calendario de rebajas</a>.</p>
    </section>

    <section class="ficha-bloque lm-explica" aria-labelledby="titulo-clave">
      <h2 class="titulo-seccion" id="titulo-clave">¿Steam o clave? Qué cambia</h2>
      <ul>
        <li><strong>En Steam</strong> pagas a la tienda oficial y tienes su política de devoluciones: si lo has jugado menos de 2 horas y lo compraste hace menos de 14 días, puedes pedir el reembolso. <a href="/articulos/devoluciones-steam.html">Cómo devolver un juego en Steam</a>.</li>
        <li><strong>Con una clave</strong> pagas menos muchas veces, pero la devolución depende de la tienda donde la compras, no de Steam. Una vez activada, el juego queda en tu biblioteca igual que si lo compraras en Steam.</li>
        <li>Antes de comprar, mira si tu PC lo mueve: <a href="{esc(j["ficha"])}">requisitos de {esc(nombre)}</a>.</li>
      </ul>
    </section>

    <section class="ficha-bloque" aria-labelledby="titulo-mas">
      <h2 class="titulo-seccion" id="titulo-mas">Más para ahorrar</h2>
      <p class="pr-enlaces"><a class="lm-enlace" href="/precios/">Precios de todos los juegos</a> <a class="lm-enlace" href="/pc/#ofertas">Ofertas de PC de esta semana</a> <a class="lm-enlace" href="/minimos-historicos/">Mínimos históricos</a></p>
    </section>
    {relacionados(j)}
  </main>
{pie}"""


def pagina_indice(juegos, datos, hoy):
    tarjetas = []
    orden = []
    for j in juegos:
        g = datos["juegos"].get(j["id"], {})
        sp, ip = vigente(g, hoy)
        if not sp or sp.get("gratis"):
            continue
        mejor = min([sp["final"]] + ([ip["precio"]] if ip else []))
        desc = round(100 - mejor * 100 / sp["inicial"]) if sp["inicial"] else 0
        orden.append((-desc, j["nombre"].lower(), j, sp, ip, mejor, desc))
    orden.sort(key=lambda x: (x[0], x[1]))
    for _, _, j, sp, ip, mejor, desc in orden:
        img, _ = portada(j)
        cat = "rebajado" if sp["desc"] else "normal"
        plat = "barato" if mejor < 1000 else ("medio" if mejor < 3000 else "caro")
        busca = re.sub(r"[^a-z0-9 ]", " ", j["nombre"].lower().translate(str.maketrans("áéíóúüñ", "aeiouun")))
        linea = f"Steam: {euros(sp['final'])}" + (f" (-{sp['desc']} %)" if sp["desc"] else "")
        if ip:
            linea += f". Clave: {euros(ip['precio'])}"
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
    desc = f"Precio de hoy de {n} juegos de PC en Steam y en Instant Gaming, comparado cada mañana. Ordenados por rebaja, con el más barato de cada uno."
    url = WEB + "/precios/"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": titulo, "description": desc, "url": url, "inLanguage": "es-ES", "dateModified": hoy},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": WEB + "/"},
            {"@type": "ListItem", "position": 2, "name": "Precios de juegos de PC", "item": url}]}]}
    cab, pie, *_ = COMUN
    hora = datos["actualizado"][11:16]
    return f"""{cabeza(titulo, desc, url, WEB + "/img/juegos/ofertas/1091500.jpg", ld, '  <script src="/js/soluciones.js" defer></script>' + chr(10))}{cab}<main class="contenedor pagina-categoria">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <span>Precios de juegos de PC</span></nav>
    <h1 class="titulo-categoria">Precios de juegos de PC hoy</h1>
    <p class="intro-categoria">El precio de <strong>{n} juegos</strong> en Steam y en Instant Gaming, comprobado cada mañana. Arriba, los que más han bajado. Entra en un juego para ver dónde es más barato y si es buen momento para comprarlo. Pulsa <strong>«Avísame cuando baje»</strong> y lo verás en <a href="/mi-lista/">tu lista</a>.</p>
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
    return f"""{cabeza(titulo, desc, url, WEB + "/img/juegos/ofertas/1091500.jpg", ld, '  <script src="/js/mi-lista.js" defer></script>' + chr(10))}{cab}<main class="contenedor pagina-categoria">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <a href="/precios/">Precios</a> › <span>Mi lista</span></nav>
    <h1 class="titulo-categoria">Mi lista: avísame cuando baje</h1>
    <p class="intro-categoria">Los juegos que has guardado con el botón <strong>«Avísame cuando baje»</strong>, comparados con el precio de hoy (lo comprobamos cada mañana). Se guarda <strong>solo en este navegador</strong>: no hace falta registrarse y no sale de tu dispositivo.</p>
    <p class="ml-resumen" id="ml-resumen" aria-live="polite" hidden></p>
    <div class="ml-lista" id="ml-lista"></div>
    <p id="ml-vacia" hidden>Tu lista está vacía. Entra en <a href="/precios/">los precios de cualquier juego</a> y pulsa «Avísame cuando baje».</p>
    <section class="ficha-bloque lm-explica" aria-labelledby="titulo-avisos">
      <h2 class="titulo-seccion" id="titulo-avisos">¿Quieres el aviso en el móvil?</h2>{avisos.bloque_mi_lista()}
    </section>
  </main>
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


def sitemap(juegos, hoy):
    f = os.path.join(RAIZ, "sitemap.xml")
    t = open(f, encoding="utf-8").read()
    urls = [WEB + "/precios/", WEB + "/mi-lista/"] + [f"{WEB}/precios/{j['id']}/" for j in juegos]
    for u in urls:
        linea = f"  <url><loc>{u}</loc><lastmod>{hoy}</lastmod></url>"
        pat = re.compile(r"  <url><loc>" + re.escape(u) + r"</loc><lastmod>[^<]*</lastmod></url>")
        if pat.search(t):
            t = pat.sub(linea, t)
        else:
            t = t.replace("</urlset>", linea + "\n</urlset>")
    open(f, "w", encoding="utf-8").write(t)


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
    TODOS[:] = [x for x in juegos if tiene_pagina(x)]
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
    open(os.path.join(RAIZ, "precios", "index.html"), "w", encoding="utf-8").write(pagina_indice(juegos, datos, hoy_datos))
    os.makedirs(os.path.join(RAIZ, "mi-lista"), exist_ok=True)
    open(os.path.join(RAIZ, "mi-lista", "index.html"), "w", encoding="utf-8").write(pagina_mi_lista())
    if avisos.activo():
        os.makedirs(os.path.join(RAIZ, "avisos"), exist_ok=True)
        open(os.path.join(RAIZ, "avisos", "index.html"), "w", encoding="utf-8").write(avisos.pagina_avisos(cabeza, COMUN))
    avisos.aplicar_legal()
    sitemap(con_pagina, hoy_datos)
    avisos.sitemap(hoy_datos)
    print(f"Páginas de precios: {len(con_pagina)}")


COMUN = None
datos_globales = None

if __name__ == "__main__":
    main()
