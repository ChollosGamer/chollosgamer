"""Leer y retocar las tarjetas de oferta (<div class="oferta">) de las páginas de ChollosGamer.

Todo el HTML de las tarjetas se toca desde aquí. Cada tarjeta tiene siempre 3 filas:
tienda oficial, tienda de claves afiliada y reventa.
"""
import datetime as dt
import html
import json
import re
import urllib.parse

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
ABREV = [m[:3] for m in MESES]
RE_INICIO = re.compile(r'<div class="oferta(?: [^"]*)?"[^>]*?data-caduca="([^"]+)"[^>]*>')
RE_FILA = re.compile(r'<div class="precio-fila ([^"]*)"([^>]*)>(.*?)</div>', re.S)
RE_PRECIO = re.compile(r'<span class="precio">.*?</span>', re.S)
RE_EUROS = re.compile(r"<strong>(?:desde )?\s*([0-9.]+),(\d\d)\s*€")
SELLOS = {"chollazo": '<span class="sello-chollazo">Chollazo</span> ',
          "mas-barato": '<span class="sello-barato">Más barato</span> '}


def esc(t):
    return html.escape(str(t), quote=True)


def euros(cent):
    e, c = divmod(int(round(cent)), 100)
    return f"{e:,}".replace(",", ".") + f",{c:02d} €"


def centimos(txt):
    m = RE_EUROS.search(txt)
    return int(m.group(1).replace(".", "")) * 100 + int(m.group(2)) if m else None


def fecha_larga(d):
    return f"{d.day} de {MESES[d.month - 1]}"


def fecha_corta(d):
    return f"{d.day} {ABREV[d.month - 1]}"


def _tapar_comentarios(s):
    """Mismo largo, con los comentarios en blanco: las posiciones siguen valiendo."""
    return re.sub(r"<!--.*?-->", lambda m: " " * len(m.group(0)), s, flags=re.S)


def _fin_div(s, ini):
    """Posición justo después del </div> que cierra el <div> que empieza en ini."""
    nivel = 0
    for m in re.finditer(r"<div\b|</div>", s[ini:]):
        nivel += 1 if m.group(0) != "</div>" else -1
        if nivel == 0:
            return ini + m.end()
    raise ValueError("Tarjeta sin cerrar")


def seccion(s):
    """(inicio, fin) de <section id="ofertas">: el motor no toca nada fuera de ella."""
    t = _tapar_comentarios(s)
    ini = t.index('<section id="ofertas"')
    return ini, t.index("</section>", ini)


def tarjetas(s):
    """[(inicio, fin)] de las tarjetas de la sección de ofertas, en orden."""
    t = _tapar_comentarios(s)
    a, b = seccion(s)
    return [(m.start(), _fin_div(t, m.start())) for m in RE_INICIO.finditer(t, a, b)]


def appid(tarjeta):
    m = re.search(r"store\.steampowered\.com/app/(\d+)", tarjeta)
    return m.group(1) if m else None


def nombre(tarjeta):
    m = re.search(r"<h3[^>]*>(.*?)</h3>", tarjeta, re.S)
    return html.unescape(re.sub("<[^>]+>", "", m.group(1))).strip() if m else "?"


def caduca(tarjeta):
    return dt.datetime.fromisoformat(RE_INICIO.search(tarjeta).group(1))


def _total(fila):
    """Precio de reventa que se compara: el total pagando con tarjeta y, si no está, el «desde»."""
    # Si el total lleva cuadrito de desglose (spans dentro), solo cuenta el texto de antes del cuadrito.
    total = re.search(r'<span class="total-tarjeta[^"]*"[^>]*>(.*?)(?:<span class="desglose"|</span>)', fila, re.S)
    return centimos(total.group(1)) if total else centimos(fila)


def total_con_desglose(tienda, antes, cupon, porcentaje, comision):
    """Total con tarjeta con cuadrito al pasar el cursor (móvil: tocar). Importes en céntimos.
    antes = precio sin cupón; con cupón = antes × (1 − porcentaje/100); comisión = lo que suma el pago con tarjeta.
    Solo para filas de tienda o reventa con cupón o comisión, nunca para tiendas oficiales."""
    con_cupon = antes - round(antes * porcentaje / 100)
    total = con_cupon + comision
    return (f'<span class="total-tarjeta con-desglose" tabindex="0">Total pagando con tarjeta: <strong>desde {euros(total)}</strong> ({esc(tienda)})'
            f'<span class="desglose" role="tooltip">'
            f'<span>Precio antes del cupón <b>{euros(antes)}</b></span>'
            f'<span class="d-menos">Con cupón {esc(cupon)} (−{porcentaje} %) <b>{euros(con_cupon)}</b></span>'
            f'<span>Comisión de pago (Visa, Mastercard) <b>+{euros(comision)}</b></span>'
            f'<span class="d-total">Total con tarjeta <b>{euros(total)}</b></span></span></span>')


def _con_dia(atributos, contenido, visto):
    """Apunta en la fila de qué día es su precio (visto=None: es de hoy, se quita la nota)."""
    atributos = re.sub(r'\s*data-visto="[^"]*"', "", atributos)
    contenido = re.sub(r' ?<span class="visto">[^<]*</span>', "", contenido)
    if visto:
        nota = f' <span class="visto">Precio visto el {fecha_corta(dt.date.fromisoformat(visto))}.</span></small>'
        contenido, n = re.subn("</small>", nota, contenido, count=1)
        atributos += f' data-visto="{visto}"' if n else ""
    return atributos, contenido


def leer(tarjeta):
    """Lo que la web dice hoy de esta oferta (céntimos)."""
    d = {"appid": appid(tarjeta), "nombre": nombre(tarjeta), "caduca": caduca(tarjeta),
         "steam": None, "inicial": None, "tienda": None, "tienda_url": None, "tienda_precio": None,
         "tienda_visto": None, "reventa": None, "reventa_tienda": None, "reventa_total": False, "reventa_visto": None, "chollazo": "sello-chollazo" in tarjeta}
    for clases, atributos, fila in RE_FILA.findall(tarjeta):
        visto = re.search(r'data-visto="([\d-]+)"', atributos)
        if "precio-oficial" in clases:
            d["steam"] = centimos(fila)
            m = re.search(r"<s>\s*([0-9.]+),(\d\d)", fila)
            d["inicial"] = int(m.group(1).replace(".", "")) * 100 + int(m.group(2)) if m else None
        elif "precio-tienda" in clases:
            m = re.search(r"·\s*([^<]+)</span>", fila)
            d["tienda"] = html.unescape(m.group(1)).strip() if m else None
            ig = re.search(r'href="(https://www\.instant-gaming\.com/[^"?]+)', fila)
            lo = re.search(r'href="https://go\.loaded\.com/[^"]*?u=([^"&]+)', fila)
            d["tienda_url"] = ig.group(1) if ig else urllib.parse.unquote(lo.group(1)) if lo else None
            d["tienda_precio"] = centimos(fila)
            d["tienda_visto"] = visto.group(1) if visto else None
        elif "precio-reventa" in clases:
            d["reventa"] = _total(fila)
            d["reventa_total"] = "total-tarjeta" in fila
            m = re.search(r"Reventa · ([^<]+)</span>", fila)
            d["reventa_tienda"] = html.unescape(m.group(1)).strip() if m else None
            d["reventa_visto"] = visto.group(1) if visto else None
    return d


def _cambiar_fila(tarjeta, clase, cambio):
    """Aplica cambio(clases, atributos, contenido) -> fila entera a la fila que lleva esa clase."""
    def f(m):
        return cambio(m.group(1), m.group(2), m.group(3)) if clase in m.group(1).split() else m.group(0)
    return RE_FILA.sub(f, tarjeta)


def _fila(clases, atributos, contenido):
    return f'<div class="precio-fila {clases}"{atributos}>{contenido}</div>'


def poner_steam(tarjeta, inicial, final, desc):
    precio = f'<span class="precio"><s>{euros(inicial)}</s> <strong>{euros(final)}</strong> <em>-{desc}%</em></span>'
    tarjeta = _cambiar_fila(tarjeta, "precio-oficial", lambda c, a, f: _fila(c, a, RE_PRECIO.sub(precio, f, count=1)))
    return re.sub(r'(<span class="oferta-descuento">)[^<]*', rf"\g<1>-{desc}%", tarjeta, count=1)


def poner_caduca(tarjeta, fin):
    tarjeta = re.sub(r'data-caduca="[^"]+"', f'data-caduca="{fin.isoformat()}"', tarjeta, count=1)
    return re.sub(r'(<p class="oferta-fin">)[^<]*', rf"\g<1>Oferta de Steam hasta el {fecha_larga(fin)}", tarjeta, count=1)


def fila_tienda(o, steam):
    """Contenido de la 2.ª fila. o: {tienda, precio, stock, url, afiliado, detalle}."""
    s = " " * 12
    tipo = f'\n{s}<span class="precio-tipo">Tienda de claves · {esc(o["tienda"])}</span>\n'
    if not o["stock"]:
        return "precio-tienda sin-oferta", (f'{tipo}{s}<span class="precio">No disponible</span>\n'
                                            f'{s}<small>Ahora mismo está agotado en {esc(o["tienda"])}.</small>\n          ')
    if o["precio"] >= steam:
        return "precio-tienda sin-oferta", (
            f'{tipo}{s}<span class="precio">No mejora a Steam</span>\n'
            f'{s}<small>En {esc(o["tienda"])} cuesta {euros(o["precio"])}: aquí gana Steam.</small>\n          ')
    return "precio-tienda", (
        f'{tipo}{s}<span class="precio"><strong>{euros(o["precio"])}</strong></span>\n{s}<small>{o["detalle"]}</small>\n'
        f'{s}<a class="enlace-afiliado" href="{esc(o["afiliado"])}" target="_blank" rel="sponsored nofollow noopener">'
        f'Ver en {esc(o["tienda"])} ↗</a><span class="marca-afiliado">Enlace de afiliado</span>\n          ')


def poner_tienda(tarjeta, o, steam):
    antes = leer(tarjeta)
    misma = antes["tienda"] == o["tienda"] and antes["tienda_url"] == o["url"]
    if misma and antes["tienda_precio"] and o["stock"] and o["precio"] < steam:
        # Mismo sitio, solo cambia el precio: se respeta la nota escrita a mano, salvo si compara precios.
        def cambio(c, a, f):
            f = RE_PRECIO.sub(f'<span class="precio"><strong>{euros(o["precio"])}</strong></span>', f, count=1)
            if o["precio"] != antes["tienda_precio"]:
                f = re.sub(r"<small>(?=[^<]*(?:€|Más cara|más barata))[^<]*</small>", f'<small>{o["detalle"]}</small>', f)
            return _fila(c, a, f)
        return _cambiar_fila(tarjeta, "precio-tienda", cambio)
    if antes["tienda"] == o["tienda"] and o["stock"] and o["precio"] >= steam and "No mejora a Steam" in tarjeta:
        # Sigue ganando Steam: solo se actualiza la cifra de la nota (puede llevar matices escritos a mano).
        return _cambiar_fila(tarjeta, "precio-tienda", lambda c, a, f: _fila(
            c, a, re.sub(r"[0-9.]+,\d\d €", euros(o["precio"]), f, count=1)))
    clases, contenido = fila_tienda(o, steam)
    return _cambiar_fila(tarjeta, "precio-tienda", lambda c, a, f: _fila(clases, a, contenido))


def fechar_tienda(tarjeta, visto):
    return _cambiar_fila(tarjeta, "precio-tienda", lambda c, a, f: _fila(c, *_con_dia(a, f, visto)))


def _sin_comprobar():
    s = " " * 12
    return _fila("precio-reventa sin-oferta", "", (
        f'\n{s}<span class="precio-tipo">Reventa</span>\n{s}<span class="precio">Sin comprobar</span>\n'
        f'{s}<small>Todavía no hemos mirado el precio de hoy en tiendas de reventa.</small>\n          '))


def ajustar_reventa(tarjeta, steam, steam_antes, visto):
    """La reventa no la lee el motor: el precio no se toca, pero se dice de qué día es."""
    def cambio(c, a, f):
        precio = _total(f)
        if "Nada más barato" in f:
            # Lo dijimos comparando con otro precio de Steam: si Steam ha subido, ya no lo sabemos.
            if steam_antes and steam > steam_antes:
                return _sin_comprobar()
            if steam_antes:
                f = f.replace(euros(steam_antes), euros(steam))
        elif precio is not None:
            ahorro = steam - precio
            if ahorro > 0:
                f = re.sub(r"(Te ahorras unos )[0-9.]+,\d\d €", rf"\g<1>{euros(ahorro)}", f)
            else:
                f = re.sub(r"Te ahorras unos [0-9.]+,\d\d € frente a Steam, pero es", "Hoy no mejora a Steam. Es", f)
        else:
            return _fila(c, a, f)
        return _fila(c, *_con_dia(a, f, visto))
    return _cambiar_fila(tarjeta, "precio-reventa", cambio)


def poner_eneba(tarjeta, o, steam):
    """Reventa leída hoy en el catálogo de Eneba. o=None: no tiene clave que se active en España."""
    s = " " * 12
    if o and o["precio"] < steam:
        clases, contenido = "precio-reventa", (
            f'\n{s}<span class="precio-tipo">Reventa · Eneba</span>\n'
            f'{s}<span class="precio">desde <strong>{euros(o["precio"])}</strong></span>\n'
            f'{s}<small>Clave de Steam, región {o["region"]}. Al pagar se suma una comisión que no está incluida aquí. '
            f'Es un mercado de reventa: <strong>revisa la valoración del vendedor</strong> antes de pagar.</small>\n'
            f'{s}<a class="enlace-afiliado enlace-reventa" href="{esc(o["afiliado"])}" target="_blank" '
            f'rel="sponsored nofollow noopener">Ver en Eneba ↗</a><span class="marca-afiliado">Enlace de afiliado</span>\n          ')
    else:
        nota = f'En Eneba cuesta {euros(o["precio"])}: aquí gana Steam.' if o else "Ahora mismo Eneba no tiene clave de Steam para España."
        clases, contenido = "precio-reventa sin-oferta", (
            f'\n{s}<span class="precio-tipo">Reventa · Eneba</span>\n'
            f'{s}<span class="precio">{"No mejora a Steam" if o else "No disponible"}</span>\n{s}<small>{nota}</small>\n          ')
    return _cambiar_fila(tarjeta, "precio-reventa", lambda c, a, f: _fila(clases, "", contenido))


def poner_sello(tarjeta, ganadora, sello):
    """Un solo sello por tarjeta, en la fila más barata (precio-oficial, precio-tienda o precio-reventa)."""
    def cambio(m):
        clases = [c for c in m.group(1).split() if c not in SELLOS]
        f = m.group(3)
        for s in SELLOS.values():
            f = f.replace(s, "")
        if ganadora in clases:
            clases.append(sello)
            f = f.replace('<span class="precio-tipo">', '<span class="precio-tipo">' + SELLOS[sello], 1)
        return _fila(" ".join(clases), m.group(2), f)
    return RE_FILA.sub(cambio, tarjeta)


def nueva(j, s, o, fin, imagen):
    """Tarjeta completa de un juego nuevo. La reventa sale «Sin comprobar»: nunca se inventa."""
    n, url = esc(j["nombre"]), f'https://store.steampowered.com/app/{j["steam"]}/'
    clases, contenido = fila_tienda(o, s["final"])
    ficha = f'<a class="enlace-requisitos" href="{esc(j["ficha"])}">¿Lo mueve tu PC?</a>' if j.get("ficha") else ""
    return f'''<div class="oferta" data-caduca="{fin.isoformat()}">
          <div class="oferta-portada"><img src="{esc(imagen)}" alt="{n}" width="460" height="215" loading="lazy"><span class="oferta-descuento">-{s["desc"]}%</span></div>
          <h3>{n}</h3>
          <p class="oferta-fin">Oferta de Steam hasta el {fecha_larga(fin)}{ficha}</p>
          <div class="precio-fila precio-oficial">
            <span class="precio-tipo">Tienda oficial · Steam</span>
            <span class="precio"><s>{euros(s["inicial"])}</s> <strong>{euros(s["final"])}</strong> <em>-{s["desc"]}%</em></span>
            <a class="enlace-oficial" href="{url}" target="_blank" rel="noopener noreferrer">Ver en Steam ↗</a>
          </div>
          {_fila(clases, "", contenido)}
          {_sin_comprobar()}
          <a class="boton boton-principal boton-oferta-steam" href="{url}" target="_blank" rel="noopener noreferrer">Ver en Steam ↗</a>
        </div>'''


def poner_lista(s):
    """La lista de ofertas de los datos estructurados (ItemList), con los juegos que hay de verdad en la página."""
    def cambio(m):
        d = json.loads(m.group(2))
        lista = d.get("mainEntity") or {}
        if lista.get("@type") != "ItemList" or not lista.get("itemListElement"):
            return m.group(0)
        url = lista["itemListElement"][0]["url"]
        nombres = [nombre(s[a:b]) for a, b in tarjetas(s)]
        lista["numberOfItems"] = len(nombres)
        lista["itemListElement"] = [{"@type": "ListItem", "position": i, "name": n, "url": url}
                                    for i, n in enumerate(nombres, 1)]
        return m.group(1) + json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + m.group(3)
    return re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)', cambio, s, flags=re.S)


def fecha_pagina(s):
    a, b = seccion(s)
    m = re.search(r'Precios comprobados: <time datetime="([\d-]+)">', s[a:b])
    return m.group(1) if m else None


def poner_fecha_pagina(s, hoy):
    a, b = seccion(s)
    return s[:a] + re.sub(r'(Precios comprobados: )<time datetime="[\d-]+">[^<]*</time>',
                          rf'\g<1><time datetime="{hoy.isoformat()}">{fecha_corta(hoy)} {hoy.year}</time>', s[a:b]) + s[b:]
