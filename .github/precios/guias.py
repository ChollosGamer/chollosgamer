#!/usr/bin/env python3
"""Precios de las guías (articulos/*.html): los pone al día o los caduca. No usa la red.

Lee datos/precios.json (lo rellena precios.py cada mañana) y rehace SOLO lo que lleva marca en el HTML.
Se puede repetir las veces que haga falta: con los mismos datos y el mismo día, el resultado es idéntico.

Marcas (se escriben a mano una vez en la guía):
  <tr data-juego="celeste">  o  <div class="oferta" data-juego="celeste">
      Fila de tabla o tarjeta de un juego de .github/precios/juegos.json. Se rehacen precios, enlaces y sello.
  data-oferta="474|2027-01-04T19:00:00+01:00"   (junto a data-juego)
      Precio de Steam en céntimos y fin de esa oferta, leídos en Steam. La fecha solo se enseña mientras el precio
      siga siendo ese y no haya pasado: nuestros datos no traen la fecha de fin y no se inventa.
  <tbody data-llenar="steam:500|10">
      Guías «por menos de X €»: la tabla se queda solo con juegos que hoy cumplen el tope, 10 como mucho. El que deja de
      cumplirlo sale y entra otro de recomendados.json. Reglas (tope en céntimos): «steam» = su precio en Steam; «clave» = en
      Steam no, pero en la opción más barata sí; «siempre» = su precio normal en Steam; «rebajado» = el normal no, pero hoy sí.
      Si una tabla no se llena, sus huecos pasan a la siguiente. El número de juegos y los ejemplos del título, la descripción,
      el JSON-LD y los enlaces de otras páginas se cuadran solos.
  <span data-lista="aventura rol">   hasta tres juegos de esas tablas con alguna de esas etiquetas (etiquetas.txt).
  <tr data-manual="2026-12-24">  o  <div class="oferta" data-manual="2026-12-24">
      Precio mirado a mano ese día (consolas y otros juegos sin datos). Vale hasta data-fin y, si no
      tiene, DIAS_MANUAL días; después pasa a «Sin comprobar» y pierde el sello. Para renovarlo: poner precio, sello y fecha nuevos.
  <span data-precio="steam:elden-ring">, <span data-precio="eneba:elden-ring">   precio dentro de un texto.
  <span data-hasta="2027-01-04T19:00:00+01:00">frase</span>   se borra al pasar la fecha (vale cualquier etiqueta).
  <span data-fecha-precios>24 de diciembre de 2026</span>   día de los precios. Los más viejos lo dicen a su lado.

Frases que cambian en una fecha (fin de rebajas, Reyes…): .github/precios/cambios-guias.json. Se aplican también a la portada,
/pc/, /ps5/ y /switch/. Los títulos de las guías en el buscador (buscar/indice.json) se copian de cada guía.

Sellos: gana Steam salvo que una clave (Instant Gaming, Loaded) baje de su precio en 0,50 € o más, o la reventa (Eneba) lo haga
con su comisión contada. «Chollazo» si cuesta la mitad o menos del precio normal de Steam; si no, «Más barato».

Uso: python3 .github/precios/guias.py [--comprobar] [--fecha 2027-01-05T08:00]
  --comprobar: no escribe nada, solo dice qué cambiaría      --fecha: como si fuera ese momento (para probar en una copia)
"""
import datetime as dt
import glob
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precios as P  # noqa: E402

DIAS_MANUAL = 7   # como DIAS_VISTO en motor.py
MARGEN = 50       # céntimos: por menos, la clave sale «casi igual» que Steam con la comisión de pago
SELLO = {"chollazo": '<span class="sello-chollazo">Chollazo</span>', "mas-barato": '<span class="sello-barato">Más barato</span>'}
AFILIADO = 'target="_blank" rel="sponsored nofollow noopener"'
NOMBRE = {"steam": "Steam", "ig": "Instant Gaming", "loaded": "Loaded", "eneba": "Eneba"}
SIN = "Sin comprobar"
AQUI = os.path.dirname(os.path.abspath(__file__))
CAMBIOS = os.path.join(AQUI, "cambios-guias.json")
RECOMENDADOS = os.path.join(AQUI, "recomendados.json")
ETIQUETAS = os.path.join(AQUI, "..", "intenciones", "etiquetas.txt")
INDICE = os.path.join(P.RAIZ, "buscar", "indice.json")
OTRAS = ["index.html", "pc/index.html", "ps5/index.html", "switch/index.html"]   # páginas que enlazan a las guías
DIAS_AVISO = 14   # una frase de cambios-guias.json que no aparece se avisa solo estos días
GENERO = {"terror": "terror", "mundo-abierto": "mundo abierto", "rol": "rol", "shooter": "disparos", "estrategia": "estrategia",
          "simulacion": "simulación", "supervivencia": "supervivencia", "carreras": "carreras", "lucha": "lucha", "indie": "indie",
          "plataformas": "plataformas", "roguelike": "roguelike", "aventura": "aventura", "cooperativo": "cooperativo",
          "online": "juego online", "deportes": "deportes", "gestion": "gestión", "soulslike": "estilo Souls", "accion": "acción"}

RE_TR = re.compile(r"<tr data-(?:juego|manual)=[^>]*>.*?</tr>", re.S)
RE_TARJETA = re.compile(r'<div class="oferta"[^>]*\bdata-(?:juego|manual)=[^>]*>.*?<a class="boton[^>]*>.*?</a>', re.S)
RE_FILAS = re.compile(r'<div class="precio-fila.*</div>', re.S)   # de la primera a la última fila de la tarjeta
RE_FILA = re.compile(r'<div class="precio-fila ([^"]*)"[^>]*>.*?</div>', re.S)
RE_LLENAR = re.compile(r'(<tbody data-llenar="([^"]+)">\s*)(.*?)(\s*</tbody>)', re.S)
RE_NUMERO = re.compile(r"\b\d+(?= (?:juegos|chollos)\b)")
RE_EJEMPLOS = re.compile(r'(\(|: )([^():…<>"]+)…')
RE_CABEZA = re.compile(r'<title>.*?</title>|<h1>.*?</h1>|<meta [^>]*>|"(?:headline|description)":"[^"]*"', re.S)
RE_VISTO = re.compile(r"<br><small data-visto>.*?</small>")


class MalMarcada(Exception):
    pass


def attr(t, nombre):
    """Atributo de la primera etiqueta de t."""
    m = re.search(rf'\b{nombre}="([^"]*)"', t[:t.index(">")])
    return m.group(1) if m else None


def leer_precio(g, tienda, hoy):
    """(estado, dato): «ok», «agotado», «viejo» (hay dato, pero ya no vale) o «nada» (sin dato)."""
    x = g.get(tienda)
    if not x or x.get("gratis"):
        return "nada", None
    dias = (dt.date.fromisoformat(hoy) - dt.date.fromisoformat(x["fecha"])).days
    if dias > {"steam": 1, "ig": P.MAX_DIAS_IG}.get(tienda, P.MAX_DIAS_CLAVES):
        return "viejo", None
    if not x.get("stock", True):
        return "agotado", None
    return "ok", dict(x, precio=x["final"] if tienda == "steam" else x["precio"])


class Juego:
    """Todo lo que hace falta para pintar una fila, ya decidido."""

    def __init__(self, marca, j, g, ahora, fecha, tiendas):
        hoy = ahora.date().isoformat()
        self.j, self.fecha = j, fecha
        self.p, self.estado = {}, {}
        for t in tiendas:
            self.estado[t], self.p[t] = leer_precio(g, t, hoy)
            if t == "ig" and not j.get("ig"):
                self.estado[t], self.p[t] = "nada", None
        s = self.p["steam"]
        self.gana, self.sello = None, ""
        if s:   # sin precio de Steam no hay con qué comparar: nadie lleva sello
            total = {"steam": s["precio"] - MARGEN + 1}   # la clave gana si baja 0,50 € o más
            for t in tiendas:
                if t != "steam" and self.p[t]:
                    total[t] = P.con_comision(self.p[t]["precio"]) if t == "eneba" else self.p[t]["precio"]
            claves = [t for t in total if t not in ("steam", "eneba") and total[t] < total["steam"]]
            mejor = min(claves, key=total.get, default="steam")
            if "eneba" in total and total["eneba"] < (s["precio"] if mejor == "steam" else total[mejor]):
                mejor = "eneba"
            self.gana = mejor
            self.clase = "chollazo" if self.p[mejor]["precio"] * 2 <= s["inicial"] else "mas-barato"
            self.sello = SELLO[self.clase]
        # fin de la oferta de Steam: solo si el precio sigue siendo el que se miró
        self.fin = None
        oferta = attr(marca, "data-oferta")
        if oferta and s and s["desc"]:
            precio, fin = oferta.split("|")
            if int(precio) == s["precio"] and dt.datetime.fromisoformat(fin) > ahora:
                self.fin = fin

    def hasta(self, prefijo):
        return f"{prefijo}hasta el {P.fecha_corta(self.fin)}" if self.fin else ""

    def visto(self, t):
        f = self.p[t]["fecha"]
        return f" (visto el {P.fecha_corta(f)})" if f < self.fecha else ""

    def euros(self, t):
        return P.euros(self.p[t]["precio"])

    def url(self, t):
        return html.escape(self.j["ig"] + P.IGR if t == "ig" else self.p[t]["enlace"], quote=True)

    def clave_de(self, t):
        """Lanzador de la clave de Instant Gaming. Loaded y Eneba: el catálogo solo trae claves de Steam."""
        return P.tienda_ig(self.j["ig"]) if t == "ig" else "Steam"


# ---------------------------------------------------------------- tablas
def celda(fila, etiqueta, nuevo):
    patron = re.compile(rf'(<td data-label="{re.escape(etiqueta)}">)(.*?)(</td>)', re.S)
    if len(patron.findall(fila)) != 1:
        raise MalMarcada(f"falta la columna «{etiqueta}»")
    return patron.sub(lambda m: m.group(1) + (nuevo(m.group(2)) if callable(nuevo) else nuevo) + m.group(3), fila)


def enlace_steam(vieja):
    m = re.search(r'<a href="https://store\.steampowered\.com/app/\d+/".*?</a>', vieja, re.S)
    if not m:
        raise MalMarcada("falta el enlace a Steam")
    return m.group(0)


def celda_steam(k, tipo):
    """Columna «Steam» o «Tienda oficial». Conserva el enlace y las notas <small data-nota>."""
    def pintar(vieja):
        s = k.p["steam"]
        notas = "".join(f"<br>{n}" for n in re.findall(r"<small data-nota>.*?</small>", vieja))
        if not s:
            return f"<small>{SIN}</small>{notas}<br>{enlace_steam(vieja)}"
        sello = k.sello + " " if tipo == "steam-ig" and k.gana == "steam" else ""
        t = f"{sello}<strong>{k.euros('steam')}</strong>" + (" <small>Steam</small>" if tipo == "oficial" else "")
        if s["desc"]:
            hasta = k.hasta(", oferta " if tipo == "oficial" else ", ")
            t += f"<br><small>antes {P.euros(s['inicial'])}{hasta}</small>"
        if k.visto("steam"):
            t += f"<br><small>{k.visto('steam').strip(' ()')}</small>"
        return t + notas + "<br>" + enlace_steam(vieja)
    return pintar


def ver(k, t, texto="Ver"):
    return f'<a class="enlace-afiliado" href="{k.url(t)}" {AFILIADO}>{texto} ↗</a> <span class="marca-afiliado">Afiliado</span>'


def celda_mas_barato(k):
    """Columna «Dónde sale más barato»: la que gana y, debajo, las demás."""
    if k.gana == "steam":
        t = f"{k.sello} en <strong>Steam</strong>"
    elif k.gana:
        desde, nota = ("desde ", "reventa, más comisión de pago") if k.gana == "eneba" else ("", "más comisión de pago")
        t = (f"{k.sello} {desde}<strong>{k.euros(k.gana)}</strong> en {NOMBRE[k.gana]} <small>({nota}){k.visto(k.gana)}</small>"
             f"<br>{ver(k, k.gana)}")
    else:
        t = f"<small>{SIN}</small>"
    for c in ("ig", "eneba"):
        nombre = "Eneba (reventa)" if c == "eneba" else NOMBRE[c]
        if c == k.gana or (k.estado[c] == "nada" and not (c == "ig" and k.j.get("ig"))):
            continue   # esa tienda no lo tiene en nuestros datos: no se dice nada de ella
        if k.estado[c] != "ok":
            que = "agotado ahora mismo" if k.estado[c] == "agotado" else "sin comprobar"
            t += f"<br><small>{nombre}: {que}</small>"
        elif k.p["steam"] and k.p[c]["precio"] >= k.p["steam"]["precio"]:
            que = "más caro que Steam" if k.p[c]["precio"] > k.p["steam"]["precio"] else "igual que Steam"
            t += f"<br><small>{nombre}: {k.euros(c)}, {que}{k.visto(c)}</small>"
        else:
            t += f"<br><small>{nombre}: {k.euros(c)} más comisión de pago{k.visto(c)}</small> {ver(k, c)}"
    return t


def celda_ig(k, tipo):
    """Columna «Instant Gaming»."""
    oficial = tipo == "oficial"
    en_steam = f"{k.sello} en Steam<br>" if oficial and k.gana == "steam" else ""
    if k.estado["ig"] == "agotado":
        return en_steam + ("<small>Instant Gaming lo tiene agotado ahora mismo</small>" if oficial else "<small>Agotado ahora mismo</small>")
    if k.estado["ig"] != "ok":
        return en_steam + (f"<small>Instant Gaming: {SIN.lower()}</small>" if oficial else f"<small>{SIN}</small>")
    clave = f" <small>clave de {html.escape(k.clave_de('ig'))}</small>" if oficial else ""
    visto = f"<br><small>{k.visto('ig').strip(' ()')}</small>" if k.visto("ig") else ""
    if k.gana == "steam":
        dif = k.p["ig"]["precio"] - k.p["steam"]["precio"]
        nota = "más caro que Steam ahora" if dif > 0 else "igual que Steam" if dif == 0 else "más comisión de pago: casi igual que Steam"
        return f"{en_steam}{'Instant Gaming: ' if oficial else ''}{k.euros('ig')}<br><small>{nota}</small>{visto}"
    sello = k.sello + " " if k.gana == "ig" else ""
    return f"{sello}<strong>{k.euros('ig')}</strong>{clave}{visto}<br>{ver(k, 'ig', 'Instant Gaming')}"


def fila_tabla(fila, k):
    columnas = set(re.findall(r'<td data-label="([^"]+)">', fila))
    if "Steam hoy" in columnas:
        s, ig = k.p["steam"], k.p["ig"]
        if s:
            baja = f" <small>(-{s['desc']}%)</small>" if s["desc"] else ""
            visto = f" <small>{k.visto('steam').strip()}</small>" if k.visto("steam") else ""
            fila = celda(fila, "Steam hoy", f"<strong>{k.euros('steam')}</strong>{baja}{visto}")
        else:
            fila = celda(fila, "Steam hoy", f"<small>{SIN}</small>")
        visto = f" <small>{k.visto('ig').strip()}</small>" if ig and k.visto("ig") else ""
        fila = celda(fila, "Instant Gaming", k.euros("ig") + visto if ig else
                     f"<small>{'Agotado' if k.estado['ig'] == 'agotado' else SIN}</small>")
        if k.gana == "ig":
            donde = (f'<a class="enlace-afiliado" href="{k.url("ig")}" {AFILIADO}>Instant Gaming ↗</a> '
                     f'<small>(−{P.euros(s["precio"] - ig["precio"])})</small> <span class="marca-afiliado">Afiliado</span>')
        else:
            donde = (f'<a href="https://store.steampowered.com/app/{k.j["steam"]}/" target="_blank" rel="noopener noreferrer">Steam ↗</a>')
            if not k.gana:
                donde = f"<small>{SIN}</small> {donde}"
        return celda(fila, "Más barato", donde)
    if "Tienda oficial" in columnas:
        return celda(celda(fila, "Tienda oficial", celda_steam(k, "oficial")), "Instant Gaming", celda_ig(k, "oficial"))
    if "Más barato" in columnas:
        return celda(celda(fila, "Steam", celda_steam(k, "steam")), "Más barato", celda_mas_barato(k))
    return celda(celda(fila, "Steam", celda_steam(k, "steam-ig")), "Instant Gaming", celda_ig(k, "steam-ig"))


def tiendas_de(marca):
    """Con qué tiendas compara cada fila: las que se ven en ella."""
    if marca.startswith("<div"):
        return ("steam", "ig", "loaded", "eneba") if attr(marca, "data-loaded") is not None else ("steam", "ig", "eneba")
    if "Steam hoy" in marca or 'data-label="Más barato"' not in marca:
        return ("steam", "ig")
    return ("steam", "ig", "eneba")


# ---------------------------------------------------------------- tarjetas
def fila_tarjeta(clase, tipo, precio, nota, k=None, tienda=None):
    sello = ""
    if k and k.gana == tienda:
        clase, sello = f"{clase} {k.clase}", k.sello + " "
    enlace = ""
    if k and tienda != "steam":
        reventa = " enlace-reventa" if tienda == "eneba" else ""
        enlace = (f'\n          <a class="enlace-afiliado{reventa}" href="{k.url(tienda)}" {AFILIADO}>Ver en {NOMBRE[tienda]} ↗</a>'
                  '<span class="marca-afiliado">Enlace de afiliado</span>')
    nota = f"\n          <small>{nota}</small>" if nota else ""
    return (f'<div class="precio-fila {clase}">\n          <span class="precio-tipo">{sello}{tipo}</span>\n'
            f'          <span class="precio">{precio}</span>{nota}{enlace}\n        </div>')


def filas_tarjeta(k):
    s = k.p["steam"]
    tipo = "Tienda oficial · Steam"
    if not s:
        out = [fila_tarjeta("precio-oficial", tipo, SIN, "Hoy no hemos podido comprobar este precio: míralo en la tienda.")]
    elif s["desc"]:
        out = [fila_tarjeta("precio-oficial", tipo, f"<s>{P.euros(s['inicial'])}</s> <strong>{k.euros('steam')}</strong> <em>-{s['desc']}%</em>",
                            f"Oferta de Steam{k.hasta(' ')}{k.visto('steam')}.", k, "steam")]
    else:
        out = [fila_tarjeta("precio-oficial", tipo, f"<strong>{k.euros('steam')}</strong>", f"Ahora sin rebaja{k.visto('steam')}.", k, "steam")]
    for t in ("ig", "loaded", "eneba"):
        if t not in k.p:
            continue
        clase = "precio-reventa" if t == "eneba" else "precio-tienda"
        tipo = f"{'Reventa' if t == 'eneba' else 'Tienda de claves'} · {NOMBRE[t]}"
        x = k.p[t]
        if k.estado[t] == "agotado":
            out.append(fila_tarjeta(clase + " sin-oferta", tipo, "No disponible", f"Ahora mismo está agotado en {NOMBRE[t]}."))
        elif not x:
            out.append(fila_tarjeta(clase + " sin-oferta", tipo, SIN, f"Hoy no tenemos precio de {NOMBRE[t]}."))
        elif s and x["precio"] >= s["precio"]:
            out.append(fila_tarjeta(clase + " sin-oferta", tipo, "No mejora a Steam",
                                    f"En {NOMBRE[t]} cuesta {k.euros(t)}{k.visto(t)}: aquí gana Steam."))
        elif t == "eneba":
            nota = (f"Clave de Steam, región {html.escape(x.get('region') or 'sin indicar')}{k.visto(t)}. Al pagar se suma una comisión que no está "
                    "incluida aquí. Es un mercado de reventa: <strong>revisa la valoración del vendedor</strong> antes de pagar.")
            out.append(fila_tarjeta(clase, tipo, f"desde <strong>{k.euros(t)}</strong>", nota, k, t))
        else:
            lanzador = k.clave_de(t)
            nota = "Clave de Steam" if lanzador == "Steam" else f"Clave de <strong>{html.escape(lanzador)}</strong> (no de Steam)"
            nota += k.visto(t) + "."
            if s:
                ahorro = s["precio"] - x["precio"]
                nota += (f" Te ahorras unos {P.euros(ahorro)} frente a Steam (antes de la comisión de pago)." if ahorro >= MARGEN
                         else " Con la comisión de pago sale casi igual que en Steam.")
            out.append(fila_tarjeta(clase, tipo, f"<strong>{k.euros(t)}</strong>", nota, k, t))
    return "\n        ".join(out)


def poner_fin(t, fin):
    """data-fin es lo que mira js/ofertas.js para avisar «Oferta terminada»: fuera si el precio ya es otro."""
    corte = t.index(">")
    cab = re.sub(r' data-fin="[^"]*"', "", t[:corte])
    return cab + (f' data-fin="{fin}"' if fin else "") + t[corte:]


def tarjeta(t, k):
    if not RE_FILAS.search(t):
        raise MalMarcada("tarjeta sin filas de precio")
    t = RE_FILAS.sub(lambda m: filas_tarjeta(k), t, count=1)
    s = k.p["steam"]
    if not s:
        frase = "Precio de Steam sin comprobar."
    elif s["desc"]:
        frase = f"−{s['desc']} % en Steam: {k.euros('steam')}."
    else:
        frase = f"Ahora sin rebaja en Steam: {k.euros('steam')}."
    # «su mínimo histórico» solo se sabe del precio que se miró a mano: se conserva mientras la oferta siga igual
    if not k.fin:
        t = re.sub(r'(<p class="oferta-objetivo">).*?(</p>)', lambda m: m.group(1) + frase + m.group(2), t, flags=re.S)
    if s:   # si Steam no se ha leído se deja data-fin como estaba: caducará solo
        t = poner_fin(t, k.fin)
    return t


# ---------------------------------------------------------------- precios mirados a mano
def manual(t, ahora, fecha):
    dia = attr(t, "data-manual")
    fin = attr(t, "data-fin")
    if fin:
        limite = dt.datetime.fromisoformat(fin)
    else:
        limite = dt.datetime.combine(dt.date.fromisoformat(dia) + dt.timedelta(days=DIAS_MANUAL + 1), dt.time(), ahora.tzinfo)
    es_tabla = t.startswith("<tr")
    if es_tabla:
        t = RE_VISTO.sub("", t)
    if ahora < limite:
        if es_tabla and fecha and dia < fecha:   # el día de la página ya es otro: se dice de cuándo es este
            i = t.rindex("</td>")
            t = f"{t[:i]}<br><small data-visto>Precio visto el {P.fecha_corta(dia)}</small>{t[i:]}"
        return t
    if es_tabla:
        def caducar(m):
            c = re.sub(r'<span class="sello-(?:chollazo|barato)">.*?</span> ?', "", m.group(2))
            c = re.sub(r" ?<small>[^<]*(?:€|\(-\d+%\))[^<]*</small>", "", c)
            c = re.sub(r"<strong>[^<]*€</strong>", f"<small>{SIN}</small>", c)
            return m.group(1) + c + m.group(3)
        return re.sub(r'(<td data-label="(?!Juego)[^"]*">)(.*?)(</td>)', caducar, t, flags=re.S)

    def fila(m):
        clases = m.group(1).split()
        if "precio-reventa" in clases:
            return m.group(0)
        f = re.sub(r'<span class="sello-(?:chollazo|barato)">.*?</span> ?', "", m.group(0))
        f = re.sub(r'(<span class="precio">).*?(</span>)', rf"\g<1>{SIN}\g<2>", f, flags=re.S)
        f = re.sub(r"<small>.*?</small>", "<small>No hemos vuelto a comprobar este precio: míralo en la tienda.</small>", f, flags=re.S)
        limpias = [c for c in clases if c not in ("chollazo", "mas-barato")]
        return f.replace(m.group(1), " ".join(limpias), 1)
    t = RE_FILA.sub(fila, t)
    return re.sub(r'<span class="oferta-descuento">.*?</span>', "", t)


# ---------------------------------------------------------------- guías «por menos de X €»
def cumple(k, regla, tope):
    """¿Entra hoy en la tabla? None = no se sabe (sin precio de Steam)."""
    s = k.p["steam"]
    if not s:
        return None
    hoy = k.p[k.gana]["precio"] < tope
    return {"steam": s["precio"] < tope, "clave": s["precio"] >= tope and hoy,
            "siempre": s["inicial"] < tope, "rebajado": s["inicial"] >= tope and hoy}[regla]


def descripcion(i, rec, etiquetas):
    if rec.get("texto"):
        return rec["texto"]
    generos = [GENERO[e] for e in etiquetas.get(i, []) if e in GENERO][:3]
    t = " y ".join([", ".join(generos[:-1]), generos[-1]] if len(generos) > 1 else generos).replace(" y indie", " e indie")
    return f"{t[:1].upper()}{t[1:]}. {rec['positivas']}&nbsp;% de reseñas positivas en Steam.".lstrip(". ")


def fila_nueva(j, rec, etiquetas, columnas):
    celdas = {"Juego": f"<strong>{html.escape(j['nombre'], quote=False)}</strong><br><small>{descripcion(j['id'], rec, etiquetas)}</small>",
              "¿En español?": rec.get("espanol", "<small>Míralo en su ficha de Steam</small>"),
              "Steam": f'<a href="https://store.steampowered.com/app/{j["steam"]}/" target="_blank" rel="noopener noreferrer">Ver en Steam ↗</a>'}
    return f'<tr data-juego="{j["id"]}">' + "".join(f'<td data-label="{c}">{celdas.get(c, "")}</td>' for c in columnas) + "</tr>"


def llenar(s, juegos, datos, ahora, recomendados, etiquetas):
    """(página, ids de los juegos de sus tablas, avisos). Los que siguen cumpliendo no se mueven de sitio."""
    usados, avisos, libres = [], [], 0

    def tabla(m):
        nonlocal libres
        regla, cuantos = m.group(2).split("|")
        regla, tope = regla.split(":")
        libres += int(cuantos)
        filas = RE_TR.findall(m.group(3))
        if not filas:
            avisos.append(f"tabla {m.group(2)}: no tiene ninguna fila de la que copiar las columnas")
            return m.group(0)
        columnas, tiendas = re.findall(r'<td data-label="([^"]+)">', filas[0]), tiendas_de(filas[0])

        def entra(i):
            return cumple(Juego("<tr>", juegos[i], datos["juegos"].get(i, {}), ahora, ahora.date().isoformat(), tiendas), regla, int(tope))

        actuales = {attr(f, "data-juego"): f for f in filas}
        estado = {i: entra(i) if i in juegos else None for i in actuales}
        elegidas = [i for i in actuales if estado[i] and i not in usados][:libres]
        # suplentes: primero los que tienen todos los datos y una descripción nuestra; luego, los mejor valorados
        orden = sorted((i for i in recomendados if i in juegos and i not in actuales and i not in usados),
                       key=lambda i: ("¿En español?" in columnas and "espanol" not in recomendados[i], "texto" not in recomendados[i],
                                      -(recomendados[i]["positivas"] or 90), -(recomendados[i]["resenas"] or 0), i))
        nuevas = []
        for i in orden:
            if len(elegidas) + len(nuevas) >= libres:
                break
            if entra(i):
                nuevas.append(i)
        # sin suplente, el que no se ha podido comprobar se queda («Sin comprobar»); el que ya no cumple, no
        huecos = libres - len(elegidas) - len(nuevas)
        dudosas = [i for i in actuales if estado[i] is None and i not in usados][:huecos]
        final = [i for i in actuales if i in elegidas or i in dudosas] + nuevas
        fuera = [i for i in actuales if i not in final]
        if fuera or nuevas:
            avisos.append(f"tabla {m.group(2)}: salen {', '.join(fuera) or 'ninguno'}; entran {', '.join(nuevas) or 'ninguno'}")
        if not final:   # no se puede quedar vacía: se deja y se avisa
            avisos.append(f"tabla {m.group(2)}: ningún juego cumple hoy, revísala a mano")
            final = list(actuales)
        usados.extend(final)
        libres = max(0, libres - len(final))
        textos = [actuales.get(i) or fila_nueva(juegos[i], recomendados[i], etiquetas, columnas) for i in final]
        return m.group(1) + "\n          ".join(textos) + m.group(4)

    return RE_LLENAR.sub(tabla, s), usados, avisos


def cuadrar(s, ids, juegos, etiquetas):
    """Número de juegos, ejemplos y listas de una guía con tablas data-llenar."""
    nombres = [juegos[i]["nombre"] for i in ids if i in juegos]
    cortos = [n for n in nombres if len(n) <= 25 and not re.search(r'[:,"…()]', n)]

    def ejemplos(m):
        viejos = html.unescape(m.group(2)).split(", ")
        quedan = [n for n in viejos if n in nombres]
        otros = [n for n in cortos if n not in quedan]
        return m.group(1) + ", ".join((quedan + otros)[:len(viejos)]) + "…"

    def cabeza(m):
        t = RE_NUMERO.sub(str(len(ids)), m.group(0))
        return RE_EJEMPLOS.sub(ejemplos, t) if "escription" in t else t

    s = RE_CABEZA.sub(cabeza, s)
    dichos = set()

    def lista(m):
        quiere = set(m.group(2).split())
        hay = [i for i in ids if i in juegos and i not in dichos and quiere & set(etiquetas.get(i, []))][:3]
        dichos.update(hay)
        n = [f'<a href="{juegos[i]["ficha"]}">{html.escape(juegos[i]["nombre"], quote=False)}</a>' for i in hay]
        if not n:
            return m.group(1) + "hoy no hay ninguno en la lista" + m.group(3)
        y = " e " if re.match(r"H?[IÍ]", juegos[hay[-1]]["nombre"], re.I) else " y "
        return m.group(1) + (", ".join(n[:-1]) + y if len(n) > 1 else "") + n[-1] + m.group(3)

    return re.sub(r'(<span data-lista="([^"]+)">).*?(</span>)', lista, s)


def cuadrar_enlaces(s, cuantos):
    """«12 juegos de PC por menos de 10 €» en los enlaces de otras páginas. cuantos: {guía: número de juegos}."""
    for guia, n in cuantos.items():
        s = re.sub(rf'(<a [^>]*href="[^"]*{re.escape(guia)}"[^>]*>)([^<]+)', lambda m: m.group(1) + RE_NUMERO.sub(str(n), m.group(2)), s)
    return s


# ---------------------------------------------------------------- frases con fecha
def cambiar_frases(s, pagina, cambios, ahora):
    """Aplica cambios-guias.json. pagina: ruta con «/». Devuelve (página, avisos)."""
    avisos = []
    for c in cambios:
        dias = (ahora - dt.datetime.fromisoformat(c["desde"])).total_seconds() / 86400
        if dias < 0 or c["pagina"] not in ("*", pagina):
            continue
        for viejo, nuevo in c["cambios"]:
            patron = re.escape(viejo).replace(re.escape("{n}"), r"(\d+)")
            s, n = re.subn(patron, lambda m: nuevo.replace("{n}", m.group(1) if m.groups() else ""), s)
            hecho = re.search(re.escape(nuevo).replace(re.escape("{n}"), r"\d+"), s)
            if not n and not hecho and c["pagina"] != "*" and dias < DIAS_AVISO:
                avisos.append(f"no encuentro la frase que cambia el {c['desde'][:10]}: «{viejo[:60]}»")
    return s, avisos


# ---------------------------------------------------------------- página
def precio_en_texto(m, datos, hoy):
    tienda, juego = m.group(2).split(":")
    estado, x = leer_precio(datos["juegos"].get(juego, {}), tienda, hoy)
    if not x:
        t = "agotado" if estado == "agotado" else SIN.lower()
    else:
        t = ("desde " if tienda == "eneba" else "") + P.euros(x["precio"])
        if x.get("desc"):
            t += f" (−{x['desc']} %)"
    return m.group(1) + t + m.group(3)


def poner_al_dia(s, juegos, datos, ahora, recomendados=None, etiquetas=None):
    """(página nueva, avisos). juegos: {id: ficha de juegos.json}."""
    hoy, avisos, etiquetas = ahora.date().isoformat(), [], etiquetas or {}
    if "data-llenar" in s:
        s, en_tablas, avisos = llenar(s, juegos, datos, ahora, recomendados or {}, etiquetas)
        s = cuadrar(s, en_tablas, juegos, etiquetas)
    marcas = [m.group(0) for r in (RE_TR, RE_TARJETA) for m in r.finditer(s)]
    ids = [attr(x, "data-juego") for x in marcas] + [m.split(":")[1] for m in re.findall(r'data-precio="([^"]+)"', s)]
    # día que se puede poner en la página: el último en que se leyó en Steam alguno de sus juegos
    fechas = [f for i in ids if i for f in [datos["juegos"].get(i, {}).get("steam", {}).get("fecha")] if f and f <= hoy]
    fecha = max(fechas, default=None)

    def una(m):
        t = m.group(0)
        try:
            if attr(t, "data-manual"):
                return manual(t, ahora, fecha)
            i = attr(t, "data-juego")
            if i not in juegos:
                raise MalMarcada("no está en juegos.json")
            k = Juego(t if t.startswith("<tr") else t[:t.index(">") + 1], juegos[i], datos["juegos"].get(i, {}), ahora, fecha or hoy, tiendas_de(t))
            if not k.p["steam"]:
                avisos.append(f"{i}: Steam sin comprobar")
            return fila_tabla(t, k) if t.startswith("<tr") else tarjeta(t, k)
        except (MalMarcada, ValueError) as e:   # una fila rota se deja como está y se avisa: las demás siguen
            avisos.append(f"{attr(t, 'data-juego') or 'fila manual'}: no se ha tocado ({e})")
            return t

    s = RE_TARJETA.sub(una, RE_TR.sub(una, s))
    s = re.sub(r'(<span data-precio="([^"]+)">).*?(</span>)', lambda m: precio_en_texto(m, datos, hoy), s)
    s = re.sub(r' ?<(\w+) data-hasta="([^"]+)">.*?</\1>',
               lambda m: "" if dt.datetime.fromisoformat(m.group(2)) <= ahora else m.group(0), s, flags=re.S)
    if fecha:
        s = re.sub(r"(<span data-fecha-precios>).*?(</span>)", lambda m: m.group(1) + P.fecha_larga(fecha) + m.group(2), s)
        if "data-fecha-precios" in s:
            s = re.sub(r'("dateModified":")(\d{4}-\d\d-\d\d)', lambda m: m.group(1) + max(m.group(2), fecha), s, count=1)
    # frases escritas a mano con una fecha que ya ha pasado: no se tocan, pero se avisan
    texto = re.sub(r"<(script|aside|tr)\b.*?</\1>", " ", s, flags=re.S)
    for d, mes in sorted(set(re.findall(r"hasta el (\d+) de (%s)" % "|".join(P.MESES), texto))):
        f = dt.date(ahora.year, P.MESES.index(mes) + 1, int(d))
        if 0 < (ahora.date() - f).days < 180 or (ahora.date() - f).days < -180:
            avisos.append(f"el texto todavía dice «hasta el {d} de {mes}»")
    return s, avisos


def leer_json(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def leer_etiquetas():
    with open(ETIQUETAS, encoding="utf-8") as f:
        lineas = [x.split(":", 1) for x in f if ":" in x and not x.startswith("#")]
    return {k.strip(): v.split() for k, v in lineas}


def paginas_de_la_web():
    """{"articulos/x.html": texto con saltos LF}, y las que en el disco llevan CRLF."""
    textos, crlf = {}, set()
    for ruta in sorted(glob.glob(os.path.join(P.RAIZ, "articulos", "*.html"))) + [os.path.join(P.RAIZ, x) for x in OTRAS]:
        pagina = os.path.relpath(ruta, P.RAIZ).replace(os.sep, "/")
        with open(ruta, encoding="utf-8", newline="") as f:
            t = f.read()
        if "\r\n" in t:
            crlf.add(pagina)
        textos[pagina] = t.replace("\r\n", "\n")
    return textos, crlf


def rehacer(textos, juegos, datos, ahora, cambios, recomendados, etiquetas):
    """({página: texto nuevo}, {página: avisos})."""
    paginas, notas, cuantos = {}, {}, {}
    for pagina, s in textos.items():
        s, notas[pagina] = cambiar_frases(s, pagina, cambios, ahora)
        if re.search(r"\bdata-(juego|manual|precio|hasta|fecha-precios)\b", s):
            s, avisos = poner_al_dia(s, juegos, datos, ahora, recomendados, etiquetas)
            notas[pagina] += avisos
        if "data-llenar" in s:
            cuantos[os.path.basename(pagina)] = sum(len(RE_TR.findall(m.group(3))) for m in RE_LLENAR.finditer(s))
        paginas[pagina] = s
    return {p: cuadrar_enlaces(s, cuantos) for p, s in paginas.items()}, notas


def indice_al_dia(entradas, paginas):
    """Título y descripción de cada guía en el buscador, copiados de la propia guía."""
    for x in entradas:
        s = paginas.get(x["u"].lstrip("/"), "")
        h1, desc = (re.search(p, s, re.S) for p in (r"<h1[^>]*>(.*?)</h1>", r'<meta name="description" content="([^"]*)"'))
        if h1 and desc:
            x["t"] = html.unescape(re.sub(r"<[^>]+>", "", h1.group(1))).strip()
            x["d"] = html.unescape(desc.group(1))
    return entradas


def main():
    ahora = dt.datetime.now(P.MADRID)
    if "--fecha" in sys.argv:
        ahora = dt.datetime.fromisoformat(sys.argv[sys.argv.index("--fecha") + 1]).replace(tzinfo=P.MADRID)
    escribir = "--comprobar" not in sys.argv
    juegos = {j["id"]: j for j in leer_json(P.JUEGOS)}
    textos, crlf = paginas_de_la_web()
    paginas, notas = rehacer(textos, juegos, leer_json(P.DATOS), ahora, leer_json(CAMBIOS)["cambios"],
                             leer_json(RECOMENDADOS)["juegos"], leer_etiquetas())
    lineas = [f"## Precios de las guías ({ahora:%d/%m/%Y %H:%M})", ""]
    for pagina, s in paginas.items():
        cambia = s != textos[pagina]
        if cambia and escribir:
            with open(os.path.join(P.RAIZ, pagina), "w", encoding="utf-8", newline="\r\n" if pagina in crlf else "\n") as f:
                f.write(s)
        if cambia or notas[pagina]:
            lineas.append(f"- **{pagina}**: {'cambia' if cambia else 'igual'}" + "".join(f"\n  - {a}" for a in notas[pagina]))
    if escribir:
        with open(INDICE, encoding="utf-8") as f:
            viejo = f.read()
        nuevo = json.dumps(indice_al_dia(json.loads(viejo), paginas), ensure_ascii=False, separators=(",", ":"))
        if nuevo != viejo.strip():
            with open(INDICE, "w", encoding="utf-8", newline="\n") as f:
                f.write(nuevo)
    texto = "\n".join(lineas if len(lineas) > 2 else lineas + ["Todo igual."])
    print(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto + "\n")


if __name__ == "__main__":
    main()
