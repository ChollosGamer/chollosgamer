#!/usr/bin/env python3
"""Avisos de bajada de precio y boletín semanal de ChollosGamer (Buttondown).

Qué hace:
  - formularios de suscripción (HTML puro, sin JavaScript ni cookies nuestras) que envían el correo
    directamente a Buttondown; Buttondown manda el correo de confirmación (doble opt-in) y guarda al suscriptor.
  - el aviso de un juego usa la etiqueta «precio-<id>»; el boletín, la etiqueta «boletin».
  - páginas y textos legales solo si .github/boletin/config.json tiene «usuario». Si está vacío, no cambia nada.

Uso (desde la raíz del repo):
  python3 .github/boletin/avisos.py semanal            # imprime el boletín semanal (Markdown)
  python3 .github/boletin/avisos.py semanal --enviar   # lo crea en Buttondown como BORRADOR (necesita BUTTONDOWN_API_KEY)
  python3 .github/boletin/avisos.py alertas [--enviar] # avisos de bajada: un correo por juego, solo a su etiqueta
    Solo de juegos cuya etiqueta «precio-<id>» ya existe en Buttondown (la crea quien se apunta), y nunca dos veces el mismo
    juego al mismo precio. Si Buttondown no deja leer las etiquetas o los correos, no se crea ninguno.
Con BOLETIN_ESTADO=programado el correo se pone en cola de envío (about_to_send) en vez de borrador.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "precios"))
import historial

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HISTORIAL = os.path.join(RAIZ, "datos", "historial.json")
CONFIG = os.path.join(RAIZ, ".github", "boletin", "config.json")
WEB = "https://chollosgamer.es"
MIN_BAJADA_PCT = 10   # un aviso de bajada solo sale si el precio baja al menos un 10 %...
MIN_BAJADA_CENT = 300  # ...o 3 €


def usuario():
    try:
        u = json.load(open(CONFIG, encoding="utf-8")).get("usuario", "").strip()
    except Exception:
        return ""
    return u if re.fullmatch(r"[A-Za-z0-9_-]{1,60}", u) else ""


def configurado():
    """Hay cuenta de Buttondown: se mantienen los envíos y el texto de privacidad de quien ya esté apuntado."""
    return bool(usuario())


def activo():
    """Se enseñan los formularios: hay cuenta y config.json no tiene «mostrar»: false."""
    try:
        return configurado() and json.load(open(CONFIG, encoding="utf-8")).get("mostrar", True) is not False
    except Exception:
        return False


def esc(t):
    return html.escape(str(t), quote=True)


def euros(c):
    return f"{c / 100:.2f}".replace(".", ",") + " €"


# ------------------------------------------------------------ formularios
def csp(texto):
    """Permite enviar formularios solo a Buttondown (el resto de la web sigue sin formularios)."""
    if not activo():
        return texto
    return texto.replace("form-action 'none'", "form-action https://buttondown.com")


def formulario(tag, boton, id_=""):
    """Formulario de suscripción. tag = etiqueta de Buttondown (precio-<juego> o boletin)."""
    u = usuario()
    if not activo():
        return ""
    i = f"av-{id_ or tag}"
    return f"""<form class="av-form" action="https://buttondown.com/api/emails/embed-subscribe/{u}" method="post" target="_blank" rel="noopener">
        <label for="{i}-mail">Tu correo electrónico</label>
        <input type="email" id="{i}-mail" name="email" required autocomplete="email" placeholder="tucorreo@ejemplo.com">
        <input type="hidden" name="tag" value="{esc(tag)}">
        <label class="av-ok"><input type="checkbox" required> <span>Acepto recibir estos correos y la <a href="/legal/privacidad.html#avisos-correo">política de privacidad</a>. Puedo darme de baja en cualquier momento.</span></label>
        <button type="submit" class="ml-boton">{esc(boton)}</button>
        <p class="lm-nota">Te enviaremos un correo para confirmar tu dirección. Sin confirmar, no te escribimos.</p>
      </form>"""


def bloque_juego(j):
    """Bloque «Aviso por correo» para /precios/<id>/ (vacío si la función está apagada)."""
    f = formulario("precio-" + j["id"], "Avísame por correo", j["id"])
    if not f:
        return ""
    return f"""
    <section class="ficha-bloque" aria-labelledby="titulo-aviso-correo">
      <h2 class="titulo-seccion" id="titulo-aviso-correo">Avísame por correo cuando baje</h2>
      <p>Si {esc(j["nombre"])} baja de precio en Steam o en Instant Gaming, te mandamos un correo. Sin cuenta ni contraseña; solo recibes avisos de este juego.</p>
      {f}
    </section>
"""


def bloque_mi_lista():
    f = formulario("boletin", "Quiero el boletín", "lista")
    if not f:
        return ""
    return f"""
      <p>Tu lista vive solo en este navegador. Si quieres recibir en el correo las mejores ofertas de la semana, apúntate al boletín (uno por semana, nada más).</p>
      {f}
      <p class="lm-nota"><a href="/avisos/">Más información sobre los avisos y el boletín</a></p>"""


def pagina_pausa(cabeza, comun):
    """/avisos/ mientras los formularios están escondidos: hay enlaces antiguos a esta dirección. No se indexa."""
    titulo = "Avisos y boletín por correo: en pausa"
    desc = "Los avisos de precio y el boletín por correo están en pausa. Mientras tanto, guarda tus juegos en Mi lista."
    url = WEB + "/avisos/"
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "description": desc, "url": url, "inLanguage": "es-ES"}
    cab, pie = comun[0], comun[1]
    cabecera = re.sub(r'<meta name="robots"[^>]*>', '<meta name="robots" content="noindex, follow">', cabeza(titulo, desc, url, WEB + "/img/juegos/ofertas/1091500.jpg", ld))
    if 'content="noindex' not in cabecera:
        cabecera = cabecera.replace("</title>", '</title>\n  <meta name="robots" content="noindex, follow">', 1)
    return f"""{cabecera}{cab}<main class="contenedor pagina-categoria">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <span>Avisos y boletín</span></nav>
    <h1 class="titulo-categoria">Los avisos por correo están en pausa</h1>
    <p class="intro-categoria">Ahora mismo no se puede pedir el aviso de bajada de un juego ni el boletín semanal por correo. Mientras tanto, entra en <a href="/precios/">los precios de cualquier juego</a>, pulsa «Avísame cuando baje» y mira en <a href="/mi-lista/">Mi lista</a> cuáles han bajado.</p>
    <p class="lm-nota">¿Ya estabas apuntado? Puedes darte de baja con el enlace de cualquier correo. Más detalles en la <a href="/legal/privacidad.html#avisos-correo">política de privacidad</a>.</p>
  </main>
{pie}"""


def pagina_avisos(cabeza, comun):
    """Página /avisos/ con el boletín semanal. cabeza = precios.cabeza; comun = (cab, pie, ...)."""
    titulo = "Boletín semanal de ofertas de PC por correo"
    desc = "Cada semana, las 5 mejores ofertas de juegos de PC en tu correo. Gratis, sin cuentas y con baja en un clic."
    url = WEB + "/avisos/"
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "description": desc, "url": url, "inLanguage": "es-ES"}
    cab, pie = comun[0], comun[1]
    return f"""{cabeza(titulo, desc, url, WEB + "/img/juegos/ofertas/1091500.jpg", ld)}{cab}<main class="contenedor pagina-categoria">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <span>Avisos y boletín</span></nav>
    <h1 class="titulo-categoria">Las mejores ofertas de PC, una vez por semana en tu correo</h1>
    <p class="intro-categoria">Cada semana te mandamos <strong>las 5 mejores ofertas</strong> que hemos comprobado (precio de Steam frente a la clave más barata) y los chollos que caducan pronto. Un correo por semana, gratis y sin publicidad que te rastree.</p>
    <section class="ficha-bloque" aria-labelledby="titulo-boletin">
      <h2 class="titulo-seccion" id="titulo-boletin">Apúntate</h2>
      {formulario("boletin", "Quiero el boletín", "boletin")}
    </section>
    <section class="ficha-bloque lm-explica" aria-labelledby="titulo-como">
      <h2 class="titulo-seccion" id="titulo-como">Cómo funciona</h2>
      <ul>
        <li><strong>Boletín semanal:</strong> las 5 mejores ofertas de la semana, con el precio de la tienda oficial y el de la clave más barata.</li>
        <li><strong>Aviso de un juego:</strong> en la página de precios de cada juego puedes pedir un correo cuando baje. <a href="/precios/">Elige un juego</a>.</li>
        <li><strong>Tus datos:</strong> solo guardamos tu correo y qué avisos has pedido, en Buttondown (servicio de correo). Te puedes dar de baja con el enlace de cada mensaje. <a href="/legal/privacidad.html#avisos-correo">Política de privacidad</a>.</li>
        <li>Algunos enlaces de los correos son de afiliado: si compras podemos recibir una pequeña comisión, sin coste extra para ti.</li>
      </ul>
    </section>
  </main>
{pie}"""


# ------------------------------------------------------------ textos legales (idempotentes)
BLOQUE_PRIV = """<!-- avisos-correo -->
    <h2 id="avisos-correo">Avisos de precio y boletín por correo</h2>
    <p>Si te apuntas a un aviso de bajada de precio o al boletín semanal, tratamos tu <strong>dirección de correo</strong> y la lista de avisos que has pedido (por ejemplo, «aviso de un juego» o «boletín»).</p>
    <ul>
      <li><strong>Finalidad:</strong> enviarte solo los correos que has pedido (avisos de precio y boletín de ofertas). No los usamos para nada más.</li>
      <li><strong>Base legal:</strong> tu consentimiento, que das al marcar la casilla y confirmar tu correo (doble confirmación). Puedes retirarlo cuando quieras.</li>
      <li><strong>Encargado del tratamiento:</strong> <a href="https://buttondown.com/legal/privacy" rel="noopener">Buttondown</a>, servicio de envío de correo que guarda tu dirección y envía los mensajes. Puede tratar los datos fuera de la Unión Europea con las garantías que indica en su política de privacidad. No vendemos ni cedemos tu correo a nadie más.</li>
      <li><strong>Conservación:</strong> hasta que te des de baja (enlace al pie de cada correo) o nos lo pidas. Al darte de baja se borra tu dirección de la lista.</li>
      <li><strong>Cookies:</strong> nuestra web no instala cookies por esto. El formulario se envía a Buttondown, que muestra su propia página de confirmación.</li>
      <li>Los correos pueden llevar enlaces de afiliado, marcados como tales.</li>
    </ul>
    <!-- /avisos-correo -->
    """
FRASE_VIEJA = "Esta web no tiene formularios, ni registro de usuarios, ni publicidad que te rastree."
FRASE_NUEVA = ("Esta web no tiene registro de usuarios ni publicidad que te rastree. El único formulario es el de los avisos de precio y el boletín por correo, "
               "que es opcional (lo explicamos más abajo).")
PAUSA = "    <p>Ahora mismo no admitimos altas nuevas. Lo que sigue se aplica a quien ya se apuntó.</p>\n"


def aplicar_legal():
    """Añade (o quita, si la función está apagada) el texto de privacidad. No toca nada más del archivo."""
    f = os.path.join(RAIZ, "legal", "privacidad.html")
    t = open(f, encoding="utf-8").read()
    n = t
    n = re.sub(r"<!-- avisos-correo -->.*?<!-- /avisos-correo -->\n    ", "", n, flags=re.S)
    n = n.replace(FRASE_NUEVA, FRASE_VIEJA)
    if activo():
        n = n.replace(FRASE_VIEJA, FRASE_NUEVA)
    if configurado():
        bloque = BLOQUE_PRIV if activo() else BLOQUE_PRIV.replace("</h2>\n", "</h2>\n" + PAUSA, 1)
        n = n.replace("    <h2>Tus derechos</h2>", "    " + bloque + "<h2>Tus derechos</h2>", 1)
    if n != t:
        open(f, "w", encoding="utf-8").write(n)
        print("legal/privacidad.html actualizado")


def sitemap(hoy):
    f = os.path.join(RAIZ, "sitemap.xml")
    t = open(f, encoding="utf-8").read()
    u = WEB + "/avisos/"
    pat = re.compile(r"  <url><loc>" + re.escape(u) + r"</loc><lastmod>[^<]*</lastmod></url>\n?")
    t2 = pat.sub("", t)
    if activo():
        t2 = t2.replace("</urlset>", f"  <url><loc>{u}</loc><lastmod>{hoy}</lastmod></url>\n</urlset>")
    if t2 != t:
        open(f, "w", encoding="utf-8").write(t2)


# ------------------------------------------------------------ contenido de correos
def cargar():
    datos = json.load(open(os.path.join(RAIZ, "datos", "precios.json"), encoding="utf-8"))
    juegos = {j["id"]: j for j in json.load(open(os.path.join(RAIZ, ".github", "precios", "juegos.json"), encoding="utf-8"))}
    return datos, juegos


def precio_hoy(g, hoy, loaded=True):
    """(precio más barato, tienda, precio normal Steam) con datos de hoy, o None. loaded=False: solo Steam e Instant Gaming."""
    s, i, lo = g.get("steam"), g.get("ig"), g.get("loaded")
    s = s if s and s.get("fecha") == hoy and not s.get("gratis") else None
    i = i if i and i.get("fecha") == hoy and i.get("stock") else None
    lo = lo if loaded and lo and lo.get("fecha") == hoy else None
    if not s:
        return None
    mejor, donde = s["final"], "Steam"
    if i and i["precio"] < mejor:
        mejor, donde = i["precio"], "Instant Gaming"
    if lo and lo["precio"] < mejor:
        mejor, donde = lo["precio"], "Loaded"
    return mejor, donde, s["inicial"], s.get("desc", 0)


def mejores(datos, juegos, n=5):
    hoy = datos["actualizado"][:10]
    h = historial.leer(HISTORIAL)
    filas = []
    for id_, g in datos["juegos"].items():
        if id_ not in juegos:
            continue
        p = precio_hoy(g, hoy)
        if not p or p[2] <= 0:
            continue
        mejor, donde, normal, desc = p
        pct = round(100 - mejor * 100 / normal)
        minimos = [m[0] for m in (historial.minimo(h, id_, "steam"), historial.minimo(h, id_, "ig")) if m]
        es_min = bool(minimos) and mejor <= min(minimos)
        desde = historial.desde(h, id_)
        seguido = bool(desde) and (dt.date.fromisoformat(hoy) - dt.date.fromisoformat(desde)).days > 3
        if pct >= 40:
            filas.append((pct + (10 if es_min and seguido else 0), id_, juegos[id_]["nombre"], mejor, normal, pct, donde))
    filas.sort(reverse=True)
    return filas[:n]


def portada_correo(id_, juegos):
    """URL absoluta de la portada (JPG, que sí se ve en los correos) sacada de la ficha de requisitos."""
    j = juegos[id_]
    try:
        t = open(os.path.join(RAIZ, j["ficha"].strip("/"), "index.html"), encoding="utf-8").read()
        return re.search(r'<meta property="og:image" content="([^"]+)"', t).group(1)
    except Exception:
        return f"{WEB}/img/juegos/ofertas/{j['steam']}.jpg"


FONDO, TARJETA, NARANJA, TEXTO, SUAVE = "#0b1533", "#14224a", "#f97316", "#ffffff", "#9fb0d8"


def html_correo(intro, secciones, pie_extra=""):
    """Correo en HTML con tablas y estilos en línea (Gmail, Outlook, móvil). Buttondown ya pone el asunto como título
    y lo mete en una caja blanca: no pintamos fondo propio, solo banner y tarjetas oscuras."""
    return f"""<!-- buttondown-editor-mode: plaintext -->
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-family:Arial,Helvetica,sans-serif"><tbody>
<tr><td><a href="{WEB}/"><img src="{WEB}/img/boletin-banner.png" alt="ChollosGamer" width="600" style="display:block;width:100%;height:auto;border:0;border-radius:10px"></a></td></tr>
<tr><td style="padding:16px 2px 4px;font-size:15px;line-height:1.5;color:#333">{intro}</td></tr>
{secciones}
<tr><td style="padding:18px 0 8px" align="center"><a href="{WEB}/" style="display:inline-block;background:{NARANJA};color:#fff;text-decoration:none;font-weight:bold;font-size:16px;padding:12px 22px;border-radius:8px">Ver todas las ofertas en chollosgamer.es</a></td></tr>
<tr><td style="padding:12px 2px 6px;font-size:12px;line-height:1.5;color:#666">{pie_extra}Algunos enlaces de la web son de afiliado: si compras podemos recibir una pequeña comisión, sin coste extra para ti. Los precios pueden cambiar en cualquier momento.</td></tr>
</tbody></table>"""


def cabecera_seccion(texto):
    return f'<tr><td style="padding:20px 2px 4px;font-size:20px;font-weight:bold;color:#0b1533;border-bottom:3px solid {NARANJA}">{esc(texto)}</td></tr>'


def tarjeta(nombre, imagen, enlace, precio, detalle, pct=None, boton="Ver dónde es más barato"):
    sello = (f'<span style="display:inline-block;background:#16a34a;color:#fff;font-weight:bold;font-size:13px;padding:2px 8px;border-radius:999px;margin-left:8px">-{pct} %</span>'
             if pct else "")
    return f"""<tr><td style="padding:10px 0 0"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{TARJETA};border-radius:10px;overflow:hidden">
<tr><td><a href="{esc(enlace)}"><img src="{esc(imagen)}" alt="{esc(nombre)}" width="560" style="display:block;width:100%;height:auto;border:0"></a></td></tr>
<tr><td style="padding:14px 16px;color:{TEXTO}"><div style="font-size:18px;font-weight:bold;color:{TEXTO}">{esc(nombre)}</div>
<div style="margin-top:6px"><span style="font-size:24px;font-weight:bold;color:{NARANJA}">{esc(precio)}</span>{sello}</div>
<div style="margin-top:4px;font-size:13px;color:{SUAVE}">{esc(detalle)}</div>
<div style="margin-top:12px"><a href="{esc(enlace)}" style="color:#fff;background:{NARANJA};text-decoration:none;font-weight:bold;font-size:14px;padding:8px 14px;border-radius:6px;display:inline-block">{esc(boton)}</a></div></td></tr>
</table></td></tr>"""


def ofertas_consola(carpeta, ahora, n):
    """Ofertas vigentes de /ps5/ o /switch/ (se leen de la propia página, que ya tiene las reglas de Alex)."""
    try:
        t = open(os.path.join(RAIZ, carpeta, "index.html"), encoding="utf-8").read()
    except Exception:
        return []
    res = []
    for blq in re.split(r'<div class="oferta"', t)[1:]:
        m = re.match(r' data-caduca="([^"]+)"', blq)
        nombre = re.search(r"<h3>(.*?)</h3>", blq, re.S)
        img = re.search(r'<img src="([^"]+)"', blq)
        precios = [int(x.replace(".", "").replace(",", "")) for x in re.findall(r'<strong>([\d.]+,\d\d) €</strong>', blq)]
        normal = re.search(r"<s>([\d.]+,\d\d) €</s>", blq)
        if not (m and nombre and img and precios and normal):
            continue
        try:
            if dt.datetime.fromisoformat(m.group(1)) < ahora:
                continue
        except ValueError:
            continue
        mejor, base = min(precios), int(normal.group(1).replace(".", "").replace(",", ""))
        if base <= 0 or mejor >= base:
            continue
        pct = round(100 - mejor * 100 / base)
        src = re.sub(r"\.webp$", ".jpg", img.group(1))
        res.append((pct, html.unescape(re.sub(r"<[^>]+>", "", nombre.group(1))).strip(), WEB + src if src.startswith("/") else src, mejor, base))
    res.sort(reverse=True)
    return res[:n]


def boletin(datos, juegos):
    hoy = datos["actualizado"][:10]
    top = mejores(datos, juegos, 3)
    f = dt.date.fromisoformat(hoy)
    asunto = f"Las mejores ofertas de videojuegos de la semana ({f.day}/{f.month})"
    ahora = dt.datetime.now(dt.timezone.utc)
    ps5, sw = ofertas_consola("ps5", ahora, 2), ofertas_consola("switch", ahora, 2)
    if not (top or ps5 or sw):
        return None, None
    sec = ""
    if top:
        sec += cabecera_seccion("🖥️ PC") + "\n" + "\n".join(
            tarjeta(nombre, portada_correo(id_, juegos), f"{WEB}/precios/{id_}/", euros(mejor),
                    f"en {donde} · precio normal {euros(normal)}", pct)
            for _, id_, nombre, mejor, normal, pct, donde in top)
    for titulo, lista, ruta in (("🎮 PlayStation 5", ps5, "ps5"), ("🕹️ Nintendo Switch", sw, "switch")):
        if lista:
            sec += "\n" + cabecera_seccion(titulo) + "\n" + "\n".join(
                tarjeta(n, img, f"{WEB}/{ruta}/#ofertas", euros(m), f"precio normal {euros(b)}", pct, "Ver la oferta")
                for pct, n, img, m, b in lista)
    cuerpo = html_correo("Los mejores chollos de la semana en PC, PlayStation y Switch, con los precios que hemos comprobado hoy.", sec,
                         "Recibes este correo porque te apuntaste al boletín de ChollosGamer; puedes darte de baja con el enlace de abajo. ")
    return asunto, cuerpo


def bajadas(datos, juegos):
    """Juegos cuyo precio más barato de hoy es menor que el que valía justo antes de hoy (datos/historial.json).
    Solo Steam e Instant Gaming: el historial no guarda Loaded y, si contara, sus juegos más baratos «bajarían» cada día."""
    h = historial.leer(HISTORIAL)
    hoy = datos["actualizado"][:10]
    res = []
    for id_, g in datos["juegos"].items():
        if id_ not in juegos:
            continue
        p = precio_hoy(g, hoy, loaded=False)
        if not p:
            continue
        previos = [historial.anterior(h, id_, t, hoy) for t in ("steam", "ig")]
        previos = [x for x in previos if x]
        if not previos:
            continue
        antes_p = min(previos)
        baja = antes_p - p[0]
        if baja > 0 and (baja * 100 / antes_p >= MIN_BAJADA_PCT or baja >= MIN_BAJADA_CENT):
            res.append((id_, juegos[id_]["nombre"], p[0], antes_p, p[1]))
    return res


def alerta(bajada, juegos):
    """(asunto, cuerpo). El asunto dice juego y precio: por él se sabe si ese aviso ya se mandó."""
    id_, nombre, ahora, antes, donde = bajada
    cuerpo = html_correo("El juego que seguías ha bajado de precio. Aquí tienes el precio de hoy.",
                         tarjeta(nombre, portada_correo(id_, juegos), f"{WEB}/precios/{id_}/", euros(ahora),
                                 f"en {donde} · antes {euros(antes)}", round(100 - ahora * 100 / antes)),
                         "Recibes este aviso porque lo pediste en chollosgamer.es; puedes darte de baja con el enlace de abajo. ")
    return f"{nombre} ha bajado a {euros(ahora)}", cuerpo


# ------------------------------------------------------------ Buttondown
def _api(metodo, ruta, clave, datos=None):
    req = urllib.request.Request("https://api.buttondown.com/v1/" + ruta, method=metodo,
                                 data=json.dumps(datos).encode() if datos is not None else None,
                                 headers={"Authorization": "Token " + clave, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}")


def id_etiqueta(clave, nombre):
    """Buttondown pide el identificador de la etiqueta (no el nombre) en los filtros. Lo busca o la crea."""
    try:
        r = _api("GET", "tags?" + urllib.parse.urlencode({"name": nombre}), clave)
        for x in r.get("results", []):
            if x.get("name") == nombre:
                return x["id"]
        return _api("POST", "tags", clave, {"name": nombre, "color": "#f97316"})["id"]
    except Exception as e:
        print("No se pudo obtener la etiqueta", nombre, "->", e)
        return None


def listar(clave, ruta, max_paginas=100):
    """Todos los elementos de una lista de la API, página a página. Error si no se puede leer entera."""
    out = []
    for n in range(1, max_paginas + 1):
        r = _api("GET", f"{ruta}?page={n}", clave)
        out += r["results"]
        if not r.get("next"):
            return out
    raise RuntimeError(f"más de {max_paginas} páginas en «{ruta}»")


def enviar_alertas(lista, juegos):
    """Un correo por cada juego que ha bajado, solo si alguien lo sigue. Devuelve cuántos ha creado."""
    clave = os.environ.get("BUTTONDOWN_API_KEY", "")
    if not clave:
        print("Sin BUTTONDOWN_API_KEY: no se crea nada en Buttondown (prueba en seco).")
        return 0
    try:
        etiquetas = {x["name"]: x["id"] for x in listar(clave, "tags")}
        ya = {x.get("subject") for x in listar(clave, "emails")}
    except Exception as e:
        print(f"::warning title=Avisos de precio sin enviar::Buttondown no deja leer las etiquetas o los correos ({e}). "
              "No se ha creado ningún aviso: sin eso no se sabe a quién mandarlo ni cuáles se mandaron ya. "
              "Mira en Buttondown si el plan incluye etiquetas y si la clave de la API tiene permiso para ellas.")
        return 0
    seguidos = [x for x in lista if "precio-" + x[0] in etiquetas]
    creados = repetidos = fallos = 0
    for x in seguidos:
        asunto, cuerpo = alerta(x, juegos)
        if asunto in ya:
            repetidos += 1
        elif crear_correo(asunto, cuerpo, tid=etiquetas["precio-" + x[0]]):
            creados += 1
            ya.add(asunto)
        else:
            fallos += 1
            if fallos == 3:
                print("Tres errores: no se intenta ninguno más.")
                break
    print(f"Avisos: {creados} creados, {repetidos} ya enviados antes, {fallos} con error. "
          f"Los otros {len(lista) - len(seguidos)} juegos que bajan no los sigue nadie.")
    return creados


def crear_correo(asunto, cuerpo, tag=None, tid=None):
    """tag: nombre de la etiqueta (se busca o se crea). tid: su identificador, si ya se sabe."""
    clave = os.environ.get("BUTTONDOWN_API_KEY", "")
    if not clave:
        print("Sin BUTTONDOWN_API_KEY: no se crea nada en Buttondown (prueba en seco).")
        return False
    estado = "about_to_send" if os.environ.get("BOLETIN_ESTADO") == "programado" else "draft"
    cuerpo_api = {"subject": asunto, "body": cuerpo, "status": estado}
    if tag or tid:
        tid = tid or id_etiqueta(clave, tag)
        if tid:
            cuerpo_api["filters"] = {"predicate": "and", "groups": [], "filters": [{"operator": "contains", "field": "subscriber.tags", "value": tid}]}
        elif estado == "draft":
            # Sin filtro, solo como borrador y avisando en el asunto: Alex elige la audiencia a mano.
            cuerpo_api["subject"] = f"[ELEGIR AUDIENCIA: etiqueta {tag}] " + asunto
        else:
            print("Sin etiqueta no se programa el envío (evita mandarlo a todos).")
            return False
    try:
        r = _api("POST", "emails", clave, cuerpo_api)
        print("Buttondown: creado", r.get("id", ""), cuerpo_api["subject"], f"({estado})")
        return True
    except urllib.error.HTTPError as e:
        print("Buttondown ERROR", e.code, e.read()[:300])
        return False
    except OSError as e:   # sin red o sin respuesta
        print("Buttondown ERROR", e)
        return False


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("semanal", "alertas"):
        print(__doc__)
        return 1
    enviar = "--enviar" in sys.argv
    if not configurado():
        print("config.json sin «usuario»: función apagada.")
        return 0
    datos, juegos = cargar()
    if sys.argv[1] == "semanal":
        asunto, cuerpo = boletin(datos, juegos)
        if not asunto:
            print("Sin ofertas suficientes esta semana: no se hace boletín.")
            return 0
        print(asunto, "\n", cuerpo)
        if enviar:
            crear_correo(asunto, cuerpo, "boletin")
    else:
        lista = bajadas(datos, juegos)
        print(f"Bajadas: {len(lista)}")
        if enviar:
            enviar_alertas(lista, juegos)
        else:
            for x in lista:
                print(" -", alerta(x, juegos)[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
