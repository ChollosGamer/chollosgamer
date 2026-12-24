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
  data-tope="steam:500" / data-tope="mejor:1000"   (junto a data-juego)
      Guías «por menos de X €»: si el precio de Steam (o el de la opción más barata) pasa del tope, se avisa.
  <tr data-manual="2026-12-24">  o  <div class="oferta" data-manual="2026-12-24">
      Precio mirado a mano ese día (consolas y otros juegos sin datos). Vale DIAS_MANUAL días, o hasta data-fin si acaba
      más tarde; después pasa a «Sin comprobar» y pierde el sello. Para renovarlo: poner precio, sello y fecha nuevos.
  <span data-precio="steam:elden-ring">, <span data-precio="eneba:elden-ring">   precio dentro de un texto.
  <span data-hasta="2027-01-04T19:00:00+01:00">frase</span>   se borra al pasar la fecha (vale cualquier etiqueta).
  <span data-fecha-precios>24 de diciembre de 2026</span>   día de los precios. Los más viejos lo dicen a su lado.

Sellos: gana Steam salvo que una clave (Instant Gaming, Loaded) baje de su precio en 0,50 € o más, o la reventa (Eneba) lo haga
con su comisión contada. «Chollazo» si cuesta la mitad o menos del precio normal de Steam; si no, «Más barato».

Uso: python3 .github/precios/guias.py [--comprobar]     --comprobar: no escribe nada, solo dice qué cambiaría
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

RE_TR = re.compile(r"<tr data-(?:juego|manual)=[^>]*>.*?</tr>", re.S)
RE_TARJETA = re.compile(r'<div class="oferta"[^>]*\bdata-(?:juego|manual)=[^>]*>.*?<a class="boton[^>]*>.*?</a>', re.S)
RE_FILAS = re.compile(r'<div class="precio-fila.*</div>', re.S)   # de la primera a la última fila de la tarjeta
RE_FILA = re.compile(r'<div class="precio-fila ([^"]*)"[^>]*>.*?</div>', re.S)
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
        self.tope = ""
        if attr(marca, "data-tope") and s:
            cual, tope = attr(marca, "data-tope").split(":")
            if self.p["steam" if cual == "steam" else self.gana]["precio"] >= int(tope):
                self.tope = f"<br><small>Ahora mismo no baja de {int(tope) // 100}&nbsp;€</small>"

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
        return t + k.tope + notas + "<br>" + enlace_steam(vieja)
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
    limite = dt.datetime.combine(dt.date.fromisoformat(dia) + dt.timedelta(days=DIAS_MANUAL + 1), dt.time(), ahora.tzinfo)
    fin = attr(t, "data-fin")
    if fin:
        limite = max(limite, dt.datetime.fromisoformat(fin))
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


def poner_al_dia(s, juegos, datos, ahora):
    """(página nueva, avisos). juegos: {id: ficha de juegos.json}."""
    hoy, avisos = ahora.date().isoformat(), []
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
            if k.tope:
                avisos.append(f"{i}: ya no entra en el tope de la guía")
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


def main():
    ahora = dt.datetime.now(P.MADRID)
    with open(P.JUEGOS, encoding="utf-8") as f:
        juegos = {j["id"]: j for j in json.load(f)}
    with open(P.DATOS, encoding="utf-8") as f:
        datos = json.load(f)
    lineas = [f"## Precios de las guías ({ahora:%d/%m/%Y %H:%M})", ""]
    for ruta in sorted(glob.glob(os.path.join(P.RAIZ, "articulos", "*.html"))):
        with open(ruta, encoding="utf-8", newline="") as f:
            original = f.read()
        if not re.search(r"\bdata-(juego|manual|precio|hasta|fecha-precios)\b", original):
            continue
        salto = "\r\n" if "\r\n" in original else "\n"
        nueva, avisos = poner_al_dia(original.replace("\r\n", "\n"), juegos, datos, ahora)
        nueva = nueva.replace("\n", salto)
        if nueva != original and "--comprobar" not in sys.argv:
            with open(ruta, "w", encoding="utf-8", newline="") as f:
                f.write(nueva)
        lineas.append(f"- **{os.path.basename(ruta)}**: {'cambia' if nueva != original else 'igual'}"
                      + "".join(f"\n  - {a}" for a in avisos))
    texto = "\n".join(lineas)
    print(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto + "\n")


if __name__ == "__main__":
    main()
