#!/usr/bin/env python3
"""Páginas automáticas por intención de búsqueda de ChollosGamer: /juegos/ y /juegos/<tema>/.

Se ejecutan después de .github/precios/precios.py (workflow precios.yml), con los precios de hoy
(datos/precios.json), las etiquetas de .github/intenciones/etiquetas.txt y los requisitos de
js/lo-mueve-datos.js. Solo se publica una página si tiene al menos MIN_JUEGOS juegos vigentes;
si un día baja de ese número, la página se retira sola (y sale del sitemap).

Uso (desde la raíz del repo): python3 .github/intenciones/generar.py
"""
import datetime as dt
import html
import importlib.util
import json
import os
import re
import shutil
import sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WEB = "https://chollosgamer.es"
MIN_JUEGOS = 8
MAX_TARJETAS = 60

spec = importlib.util.spec_from_file_location("precios", os.path.join(RAIZ, ".github", "precios", "precios.py"))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)
esc, euros = P.esc, P.euros

# ------------------------------------------------------------------ datos
juegos = json.load(open(P.JUEGOS, encoding="utf-8"))
datos = json.load(open(P.DATOS, encoding="utf-8"))
HOY = datos["actualizado"][:10]
ETQ = {}
for linea in open(os.path.join(RAIZ, ".github", "intenciones", "etiquetas.txt"), encoding="utf-8"):
    linea = linea.strip()
    if linea and not linea.startswith("#"):
        k, v = linea.split(":", 1)
        ETQ[k.strip()] = set(v.split())

# Steam Deck: ids que Valve marca como «Verificado» (steam-deck.txt, uno por línea; se rehace con
# store.steampowered.com/saleaction/ajaxgetdeckappcompatibilityreport?nAppID=<id>, resolved_category == 3)
_deck = os.path.join(RAIZ, ".github", "intenciones", "steam-deck.txt")
if os.path.exists(_deck):
    for linea in open(_deck, encoding="utf-8"):
        linea = linea.strip()
        if linea and not linea.startswith("#"):
            ETQ.setdefault(linea, set()).add("steam-deck")

# puntuación de gráfica mínima de cada juego (lo-mueve-datos.js): cuanto más baja, más flojo puede ser el PC
MING = {}
src = open(os.path.join(RAIZ, "js", "lo-mueve-datos.js"), encoding="utf-8").read()
for m in re.finditer(r'\{\s*id: "([^"]+)".*?min: \{\s*g: (\d+)', src, re.S):
    MING.setdefault(m.group(1), int(m.group(2)))

LISTA = []
for j in juegos:
    g = datos["juegos"].get(j["id"], {})
    sp, ip = P.vigente(g, HOY)
    if not sp or sp.get("gratis") or not sp.get("inicial"):
        continue
    mejor = min([sp["final"]] + ([ip["precio"]] if ip else []))
    LISTA.append({"j": j, "id": j["id"], "nombre": j["nombre"], "sp": sp, "ip": ip, "mejor": mejor,
                  "desc": max(0, round(100 - mejor * 100 / sp["inicial"])),
                  "etq": ETQ.get(j["id"], set()), "g": MING.get(j["id"])})
for x in LISTA:
    P.TODOS.append(x["j"])

# ------------------------------------------------------------------ temas
GENEROS = {
    "terror": ("Juegos de terror", "de terror",
               "Los de terror son los que más cambian de precio según la época: en Halloween bajan casi todos, pero fuera de esas fechas siguen saliendo ofertas serias. Si no quieres pasar miedo solo, mira los cooperativos de esta lista; si prefieres sustos de ritmo lento, busca los de exploración."),
    "mundo-abierto": ("Juegos de mundo abierto", "de mundo abierto",
                      "Un mundo abierto puede darte cien horas, así que aquí compensa pagar por la edición completa y esperar una rebaja. Fíjate en el tamaño en disco y en la gráfica mínima antes de comprar: son de los que más piden."),
    "rol": ("Juegos de rol (RPG)", "de rol",
            "El rol es el género donde mejor se amortiza cada euro: un buen RPG supera fácil las 60 horas. Mira si es de combate por turnos o de acción y si necesita jugar en inglés antes de decidir."),
    "shooter": ("Juegos de disparos", "de disparos",
                "En los shooters importa mucho que haya gente jugando: un online sin comunidad no sirve de nada. Los de campaña envejecen mejor y suelen bajar más de precio."),
    "estrategia": ("Juegos de estrategia", "de estrategia",
                   "Los de estrategia piden más procesador que gráfica y duran cientos de horas, así que aquí vale la pena esperar a una rebaja grande. Los DLC suelen costar casi tanto como el juego: comprueba qué edición compras."),
    "simulacion": ("Juegos de simulación", "de simulación",
                   "Desde granjas hasta camiones o aviones: la simulación es el género con más fieles y con DLC más caros. Compra la base primero y añade extras solo si te engancha."),
    "supervivencia": ("Juegos de supervivencia", "de supervivencia",
                      "La supervivencia gana mucho con amigos, y muchos de estos juegos están en acceso anticipado, así que cambian con cada actualización. Mira las reseñas recientes, no solo las generales."),
    "carreras": ("Juegos de coches y carreras", "de coches y carreras",
                 "Para simulación seria conviene volante, pero la mayoría se juegan bien con mando. Las rebajas de coches suelen ser de verano y de invierno."),
    "lucha": ("Juegos de lucha", "de lucha",
              "Los juegos de lucha se disfrutan más con mando y con alguien al lado, y casi todos tienen un online con cruce entre plataformas. Mira el número de personajes incluidos en la edición base."),
    "indie": ("Juegos indie", "indie",
              "Los indie son donde más fácil es encontrar joyas por poco dinero, y casi todos piden un PC muy modesto. Muchos duran menos de 10 horas, así que compáralos por horas por euro."),
    "plataformas": ("Juegos de plataformas", "de plataformas",
                    "Los de plataformas y metroidvania son de los más agradecidos con un PC flojo y con el mando. Si te gusta el reto, busca los que tienen modos de dificultad ajustables."),
    "roguelike": ("Juegos roguelike", "roguelike",
                  "El roguelike es perfecto para quien quiere partidas cortas y mucha rejugabilidad. Es el género donde más horas por euro se consiguen."),
    "aventura": ("Juegos de aventuras e historia", "de aventuras",
                 "Si lo que buscas es una buena historia, no hace falta pagar precio completo: casi todas las aventuras narrativas bajan a la mitad en cuanto pasan unos meses."),
    "cooperativo": ("Juegos cooperativos", "cooperativos",
                    "Si compras para jugar con alguien, comprueba si cada jugador necesita su copia o si basta con una (pase de amigo). Todos los de esta lista se pueden jugar en cooperativo."),
    "online": ("Juegos multijugador online", "multijugador online",
               "Antes de comprar un juego online mira que siga teniendo jugadores y si pide suscripción aparte. Los que están en oferta suelen tener la comunidad más activa del año."),
    "deportes": ("Juegos de deportes", "de deportes",
                 "Los de deportes anuales pierden valor rápido: la edición de hace un año suele costar la mitad. Si no necesitas las plantillas actuales, esperar sale mucho más barato."),
    "gestion": ("Juegos de gestión y construcción", "de gestión y construcción",
                "Gestionar, construir y optimizar engancha mucho y se juega en cualquier PC con CPU decente. Son de los que más horas dan por euro."),
    "soulslike": ("Juegos tipo Souls", "tipo Souls",
                  "Difíciles pero justos: los soulslike castigan los errores y premian aprender. Si es tu primero, empieza por uno con buena fama de curva razonable."),
    "steam-deck": ("Juegos verificados para Steam Deck", "verificados para Steam Deck",
                   "Verificado es la nota más alta de Valve: el juego funciona en la Steam Deck sin tocar nada, con los controles bien puestos y el texto legible. Es una nota de Valve, no nuestra, y puede cambiar con las actualizaciones. Si juegas fuera de casa, también ayuda mirar la gráfica mínima en la ficha."),
    "accion": ("Juegos de acción", "de acción",
               "La acción es el género más amplio: desde hack and slash hasta sigilo. Mira siempre los requisitos si tu PC es de hace más de cuatro años."),
}
BARATOS = {  # género -> tope en céntimos
    "terror": 1500, "cooperativo": 1500, "rol": 2000, "supervivencia": 1500, "indie": 1000,
    "mundo-abierto": 2000, "estrategia": 1500, "shooter": 2000, "simulacion": 1500, "carreras": 2000,
    "steam-deck": 1000,
}
PRECIOS = [500, 1000, 2000]


def tramos(topes):
    """[(desde, hasta)] sin solaparse: si cada lista empezara en 0 €, todas enseñarían los mismos juegos de céntimos."""
    return list(zip([0] + topes, topes))


def en_tramo(desde, hasta):
    """Texto que se añade al título: «: de 5 a 10 €» (nada en el primer tramo)."""
    return f": de {desde // 100} a {hasta // 100} €" if desde else ""



ARTICULOS = {  # etiqueta -> (url, texto) de artículos que ya existen
    "terror": ("/articulos/juegos-terror-oferta.html", "Guía de juegos de terror en oferta"),
    "cooperativo": ("/juegos-multijugador/", "Juegos para jugar con amigos"),
    "online": ("/juegos-multijugador/", "Juegos para jugar con amigos"),
}


BARATO, REBAJA, DIFERENCIA = "Los más baratos primero", "Mayor rebaja primero", "Mayor diferencia de precio primero"


def pagina(slug, h1, titulo, desc, filtro, orden, intro, etiqueta=None, extra=None, tienda=None, subtitulo=BARATO):
    """extra: (slug, texto) de otra lista que se enlaza en la introducción si hoy está publicada."""
    sel = sorted([x for x in LISTA if filtro(x)], key=orden)
    h1, titulo, desc = (s.replace("Steam Deck para PC", "Steam Deck") for s in (h1, titulo, desc))
    return {"slug": slug, "h1": h1, "titulo": titulo, "desc": desc, "sel": sel, "intro": intro, "etq": etiqueta, "extra": extra, "tienda": tienda, "subtitulo": subtitulo}


def ordenar_precio(x):
    return (x["mejor"], x["nombre"].lower())


def ordenar_desc(x):
    return (-x["desc"], x["mejor"], x["nombre"].lower())


def cuanto(desde, hasta):
    return f"entre {desde // 100} y {hasta // 100} €" if desde else f"menos de {hasta // 100} €"


def mas_baratos(prefijo, desde):
    """Enlace al tramo de precio anterior."""
    return (f"{prefijo}menos-de-{desde // 100}-euros", f"Ver los de menos de {desde // 100} €") if desde else None


def construir():
    paginas = []
    for tag, (plural, de, texto) in GENEROS.items():
        # los géneros con lista «-baratos» van por rebaja: por precio, las dos enseñarían lo mismo
        rebaja = tag in BARATOS
        paginas.append(pagina(
            tag, f"{plural} para PC: precios de hoy",
            f"{plural} para PC: precios de hoy",
            f"Juegos {de} para PC con el precio de hoy en Steam e Instant Gaming comparado. {REBAJA if rebaja else BARATO}.",
            lambda x, t=tag: t in x["etq"], ordenar_desc if rebaja else ordenar_precio, texto, tag,
            subtitulo=REBAJA if rebaja else BARATO))
    for tag, tope in BARATOS.items():
        plural, de, _ = GENEROS[tag]
        e = tope // 100
        paginas.append(pagina(
            f"{tag}-baratos", f"{plural} baratos: por menos de {e} €",
            f"{plural} baratos: por menos de {e} € hoy",
            f"Juegos {de} para PC por menos de {e} € hoy, con el precio más bajo entre Steam e Instant Gaming. Lista que se actualiza cada mañana.",
            lambda x, t=tag, m=tope: t in x["etq"] and x["mejor"] < m, ordenar_precio,
            f"Solo entran juegos {de} que hoy cuestan menos de {e} € pagando lo mínimo entre Steam e Instant Gaming. Si no ves el que buscas, puede que hoy cueste más o que no esté entre los primeros: búscalo en «Precios de todos los juegos», al final de esta página.",
            tag, (tag, f"Ver todos los {plural.lower()}")))
    for desde, tope in tramos(PRECIOS):
        e, rango = tope // 100, en_tramo(desde, tope)
        paginas.append(pagina(
            f"menos-de-{e}-euros", f"Juegos de PC por menos de {e} € hoy{rango}",
            f"Juegos de PC por menos de {e} € hoy{rango}" if desde else f"Juegos de PC por menos de {e} €: ofertas de hoy",
            f"Los juegos de PC que hoy cuestan {cuanto(desde, tope)}, comparando Steam e Instant Gaming. Ordenados por precio y actualizados cada mañana.",
            lambda x, d=desde, m=tope: d <= x["mejor"] < m, ordenar_precio,
            f"Juegos de nuestro catálogo que hoy cuestan {cuanto(desde, tope)}, mirando el precio más bajo entre Steam e Instant Gaming. Cambia a diario: lo que ves aquí es lo que cuesta hoy, no un precio de hace semanas.",
            extra=mas_baratos("", desde)))
    paginas.append(pagina(
        "mitad-de-precio", "Juegos de PC a mitad de precio hoy: rebajas del 50 al 74 %",
        "Juegos de PC a mitad de precio hoy: rebajas del 50 al 74 %",
        "Juegos de PC con entre un 50 y un 74 % de descuento sobre el precio oficial de Steam, mirando también Instant Gaming. Ordenados por la mayor rebaja.",
        lambda x: 50 <= x["desc"] < 75, ordenar_desc,
        "Juegos que hoy cuestan entre la mitad y la cuarta parte de su precio oficial en Steam, contando la clave más barata de Instant Gaming cuando mejora a Steam. Ojo: un 50 % no siempre es un chollo si el juego ya estaba rebajado por costumbre; mira el mínimo histórico en la ficha de cada uno.",
        extra=("steam-ofertas-del-75", "Ver las rebajas de Steam del 75 % o más"), subtitulo=REBAJA))
    paginas.append(pagina(
        "rebajados-hoy", "Juegos de PC rebajados hoy en Steam",
        "Juegos de PC rebajados hoy en Steam: lista actualizada",
        "Juegos de PC con rebaja hoy en Steam, ordenados por el mayor descuento, con el precio de Instant Gaming al lado para comparar.",
        lambda x: x["sp"]["desc"] > 0, lambda x: (-x["sp"]["desc"],) + ordenar_steam(x),
        "Los juegos de nuestro catálogo que hoy tienen una rebaja activa en Steam, de mayor a menor descuento. Comprobamos precios cada mañana a las 7:41, hora de Madrid.",
        tienda="steam", subtitulo=REBAJA))
    paginas.append(pagina(
        "mas-baratos-en-instant-gaming", "Juegos que hoy salen más baratos en Instant Gaming que en Steam",
        "Juegos más baratos en Instant Gaming que en Steam hoy",
        "Juegos de PC que hoy cuestan al menos 1 € menos en Instant Gaming que en Steam, con la diferencia exacta. Se comprueba cada mañana.",
        lambda x: x["ip"] and x["ip"]["precio"] <= x["sp"]["final"] - 100,
        lambda x: (-(x["sp"]["final"] - x["ip"]["precio"]), x["nombre"].lower()),
        "Aquí solo salen los juegos en los que la clave de Instant Gaming (enlace de afiliado) mejora a Steam por 1 € o más. Es una clave de activación: si prefieres la devolución de Steam, mira la tienda oficial. En cada ficha explicamos las diferencias.",
        subtitulo=DIFERENCIA))
    paginas.append(pagina(
        "para-pc-flojo", "Juegos baratos para PC de pocos recursos",
        "Juegos baratos para PC flojo o portátil antiguo: precios hoy",
        "Juegos de PC baratos que se mueven con una gráfica modesta (nivel GTX 1060 o menos), con el precio de hoy. Mira la ficha para comprobar tu equipo.",
        lambda x: x["g"] is not None and x["g"] <= 65 and x["mejor"] <= 3000, lambda x: (x["g"],) + ordenar_precio(x),
        "Juegos cuya gráfica mínima oficial es de nivel GTX 1060 o inferior, y que hoy cuestan 30 € o menos. En cada uno puedes pulsar «¿Lo mueve mi PC?» para comprobar tu equipo concreto antes de pagar. Nada de adivinar: usamos los requisitos oficiales de la tienda.",
        subtitulo="Los que menos gráfica piden primero"))
    paginas += por_tienda()
    return paginas


def ig_precio(x):
    return x["ip"]["precio"]


def ordenar_ig(x):
    return (ig_precio(x), x["nombre"].lower())


def ordenar_steam(x):
    return (x["sp"]["final"], x["nombre"].lower())


def desc_ig(x):
    return max(0, round(100 - ig_precio(x) * 100 / x["sp"]["inicial"]))


IG_GENEROS = ["terror", "rol", "cooperativo", "indie", "mundo-abierto", "estrategia", "shooter", "simulacion", "supervivencia", "carreras", "aventura", "accion"]


def por_tienda():
    """Listas por tienda: cada una ordena y enseña el precio de ESA tienda (Steam o Instant Gaming)."""
    out = []
    nota_ig = " Son claves de activación para Steam: se canjean en tu cuenta y el juego se instala igual. Si prefieres la devolución de Steam, compra en la tienda oficial."
    for desde, tope in tramos(PRECIOS + [3000]):
        e, rango = tope // 100, en_tramo(desde, tope)
        out.append(pagina(
            f"instant-gaming-menos-de-{e}-euros", f"Juegos en Instant Gaming por menos de {e} €{rango}",
            f"Juegos en Instant Gaming por menos de {e} € hoy{rango}",
            f"Juegos de PC que hoy cuestan {cuanto(desde, tope)} en Instant Gaming, ordenados por precio y con el precio de Steam al lado para comparar.",
            lambda x, d=desde, m=tope: x["ip"] and d <= ig_precio(x) < m, ordenar_ig,
            f"Juegos de nuestro catálogo que hoy tienen clave en Instant Gaming y cuestan {cuanto(desde, tope)}, con stock comprobado esta mañana.{nota_ig}",
            extra=mas_baratos("instant-gaming-", desde), tienda="ig"))
    out.append(pagina(
        "instant-gaming-mayores-descuentos", "Instant Gaming: los juegos con más descuento hoy",
        "Instant Gaming: juegos con más descuento hoy (vs Steam)",
        "Los juegos de PC que más baratos salen en Instant Gaming respecto al precio oficial de Steam, ordenados por el mayor descuento.",
        lambda x: x["ip"] and desc_ig(x) >= 50, lambda x: (-desc_ig(x), ig_precio(x), x["nombre"].lower()),
        "Descuento calculado sobre el precio oficial de lanzamiento en Steam, sin rebaja. Un 70 % aquí puede ser solo 10 puntos más que la rebaja de Steam: mira siempre los dos precios que enseñamos en cada tarjeta." + nota_ig,
        tienda="ig", subtitulo=REBAJA))
    for tag in IG_GENEROS:
        plural, de, _ = GENEROS[tag]
        out.append(pagina(
            f"instant-gaming-{tag}", f"Juegos {de} en Instant Gaming: precios de hoy",
            f"Juegos {de} en Instant Gaming: precios de hoy",
            f"Juegos {de} que hoy tienen clave en Instant Gaming, del más barato al más caro, con el precio de Steam para comparar.",
            lambda x, t=tag: x["ip"] and t in x["etq"], ordenar_ig,
            f"Juegos {de} con clave de Instant Gaming en stock hoy.{nota_ig}",
            tag, tienda="ig"))
    for desde, tope in tramos(PRECIOS + [3000]):
        e, rango = tope // 100, en_tramo(desde, tope)
        out.append(pagina(
            f"steam-menos-de-{e}-euros", f"Juegos en Steam por menos de {e} €{rango}",
            f"Juegos en Steam por menos de {e} € hoy{rango}",
            f"Juegos de PC que hoy cuestan {cuanto(desde, tope)} en la tienda oficial de Steam, ordenados por precio, con su rebaja y el precio de Instant Gaming.",
            lambda x, d=desde, m=tope: d <= x["sp"]["final"] < m, ordenar_steam,
            f"Juegos de nuestro catálogo que hoy cuestan {cuanto(desde, tope)} en Steam, la tienda oficial. Es el precio de la tienda: tiene devolución y sin intermediarios. Si hay clave más barata en Instant Gaming, la verás en cada tarjeta.",
            extra=mas_baratos("steam-", desde), tienda="steam"))
    out.append(pagina(
        "steam-ofertas-del-75", "Steam: juegos con 75 % de descuento o más hoy",
        "Steam: juegos con 75 % de descuento o más hoy",
        "Juegos de PC con un 75 % de rebaja o más hoy en Steam, ordenados por precio, con el precio de Instant Gaming al lado.",
        lambda x: x["sp"]["desc"] >= 75, ordenar_steam,
        "Rebajas de Steam de un 75 % o más sobre el precio oficial. Casi siempre son juegos de varios años; si buscas novedades, mira la lista de rebajados hoy.",
        tienda="steam"))
    out.append(pagina(
        "steam-mas-baratos-que-instant-gaming", "Juegos que hoy salen más baratos en Steam que en Instant Gaming",
        "Juegos más baratos en Steam que en Instant Gaming hoy",
        "Juegos de PC en los que hoy compensa más comprar en Steam que en Instant Gaming, con la diferencia exacta de precio.",
        lambda x: x["ip"] and x["sp"]["final"] < ig_precio(x), lambda x: (-(ig_precio(x) - x["sp"]["final"]), x["nombre"].lower()),
        "Cuando Steam rebaja más que las tiendas de claves, la tienda oficial gana: mejor precio y con devolución. Por eso esta lista existe: no todo lo de Instant Gaming es más barato.",
        tienda="steam", subtitulo=DIFERENCIA))
    return out


# ------------------------------------------------------------------ HTML
def tarjeta(x, tienda=None):
    j, sp, ip = x["j"], x["sp"], x["ip"]
    img, _ = P.portada(j)
    linea = f"Steam: {euros(sp['final'])}" + (f" (-{sp['desc']} %)" if sp["desc"] else "")
    if ip:
        linea += f". Clave: {euros(ip['precio'])}"
    etq = f'<span class="etiqueta etq-ligero">-{x["desc"]} %</span>' if x["desc"] else '<span class="etiqueta etq-medio">Precio normal</span>'
    if tienda == "ig":
        etq = f'<span class="etiqueta etq-ligero">-{desc_ig(x)} % sobre el precio oficial</span>' if desc_ig(x) else '<span class="etiqueta etq-medio">Igual que Steam</span>'
        return f"""        <div class="tarjeta tarjeta-ficha">
          <a href="/precios/{x["id"]}/"><img src="{img}" alt="{esc(x["nombre"])}" width="460" height="215" loading="lazy"></a>
          <div class="cuerpo">
            {etq}
            <h2><a href="/precios/{x["id"]}/">Precio de {esc(x["nombre"])}</a></h2>
            <p>En Instant Gaming: <strong>{euros(ig_precio(x))}</strong>. Steam: {euros(sp["final"])}. <a href="{esc(j["ficha"])}">Requisitos</a></p>
          </div>
        </div>"""
    if tienda == "steam":
        etq = f'<span class="etiqueta etq-ligero">-{sp["desc"]} %</span>' if sp["desc"] else '<span class="etiqueta etq-medio">Precio normal</span>'
        p_ig = f". Instant Gaming: {euros(ip['precio'])}" if ip else ""
        return f"""        <div class="tarjeta tarjeta-ficha">
          <a href="/precios/{x["id"]}/"><img src="{img}" alt="{esc(x["nombre"])}" width="460" height="215" loading="lazy"></a>
          <div class="cuerpo">
            {etq}
            <h2><a href="/precios/{x["id"]}/">Precio de {esc(x["nombre"])}</a></h2>
            <p>En Steam: <strong>{euros(sp["final"])}</strong>{f" (antes {euros(sp['inicial'])})" if sp["desc"] else ""}{p_ig}. <a href="{esc(j["ficha"])}">Requisitos</a></p>
          </div>
        </div>"""
    return f"""        <div class="tarjeta tarjeta-ficha">
          <a href="/precios/{x["id"]}/"><img src="{img}" alt="{esc(x["nombre"])}" width="460" height="215" loading="lazy"></a>
          <div class="cuerpo">
            {etq}
            <h2><a href="/precios/{x["id"]}/">Precio de {esc(x["nombre"])}</a></h2>
            <p>Desde <strong>{euros(x["mejor"])}</strong>. {linea}. <a href="{esc(j["ficha"])}">Requisitos</a></p>
          </div>
        </div>"""


def credito(sel):
    """Crédito de las carátulas de la lista (casi todas salen de Steam; de alguna no consta la tienda)."""
    de_steam = all("/ofertas/" in P.portada(x["j"])[0] for x in sel)
    return "Carátulas: Steam. Pertenecen a sus editoras." if de_steam else "Carátulas: Steam y webs oficiales de los juegos. Pertenecen a sus editoras."


def precio_tienda(x, tienda):
    return ig_precio(x) if tienda == "ig" else x["sp"]["final"] if tienda == "steam" else x["mejor"]


def desc_tienda(x, tienda):
    return desc_ig(x) if tienda == "ig" else x["sp"]["desc"] if tienda == "steam" else x["desc"]


def visibles(p):
    """Los juegos que de verdad se ven en la página de la lista."""
    return p["sel"][:MAX_TARJETAS]


def datos_curiosos(sel, tienda=None):
    n = len(sel)
    barato = min(sel, key={"ig": ordenar_ig, "steam": ordenar_steam}.get(tienda, ordenar_precio))
    mayor = max(sel, key=lambda x: (desc_tienda(x, tienda), -precio_tienda(x, tienda)))
    bajo10 = sum(1 for x in sel if precio_tienda(x, tienda) < 1000)
    rebaj = sum(1 for x in sel if x["sp"]["desc"] > 0)
    t = (f"Hoy hay <strong>{n} juegos</strong> que cumplen esta búsqueda{f'; aquí ves los {MAX_TARJETAS} primeros' if n > MAX_TARJETAS else ''}. El más barato es "
         f"<a href=\"/precios/{barato['id']}/\">{esc(barato['nombre'])}</a> a {euros(precio_tienda(barato, tienda))}")
    if desc_tienda(mayor, tienda) >= 20:
        t += f" y la mayor rebaja es la de <a href=\"/precios/{mayor['id']}/\">{esc(mayor['nombre'])}</a> (-{desc_tienda(mayor, tienda)} % sobre el precio oficial)"
    t += f". {rebaj} de ellos tienen rebaja activa en Steam"
    if 0 < bajo10 < n:
        t += f" y {bajo10} cuestan menos de 10 €"
    return t + "."


def relacionadas(p, publicadas, n=10):
    otras = [q for q in publicadas if q["slug"] != p["slug"]]
    prio = []
    if p["etq"]:
        prio = [q for q in otras if q["etq"] == p["etq"]]
    resto = [q for q in otras if q not in prio]
    # reparto determinista: empieza donde está la página, para que cada una enlace a otras distintas
    i = [q["slug"] for q in publicadas].index(p["slug"])
    resto.sort(key=lambda q: ([r["slug"] for r in publicadas].index(q["slug"]) - i) % len(publicadas))
    sel = (prio + resto)[:n]
    return "".join(f'<li><a href="/juegos/{q["slug"]}/">{esc(q["h1"])}</a></li>' for q in sel)


def html_pagina(p, publicadas):
    cab, pie, *_ = P.COMUN
    cab = P.marcar_menu(cab, "/juegos/")
    url = f"{WEB}/juegos/{p['slug']}/"
    sel = visibles(p)
    og = P.portada(p["sel"][0]["j"])[1]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": p["titulo"], "description": p["desc"], "url": url, "inLanguage": "es-ES", "dateModified": HOY,
         "mainEntity": {"@type": "ItemList", "numberOfItems": len(sel),
                        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": x["nombre"], "url": f"{WEB}/precios/{x['id']}/"} for i, x in enumerate(sel[:20])]}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": WEB + "/"},
            {"@type": "ListItem", "position": 2, "name": "Juegos de PC por búsqueda", "item": WEB + "/juegos/"},
            {"@type": "ListItem", "position": 3, "name": p["h1"], "item": url}]}]}
    art = ""
    if p["etq"] in ARTICULOS:
        u, t = ARTICULOS[p["etq"]]
        art = f'<li><a href="{u}">{esc(t)}</a></li>'
    extra = ""
    if p["extra"] and any(q["slug"] == p["extra"][0] for q in publicadas):
        extra = f' <a href="/juegos/{p["extra"][0]}/">{esc(p["extra"][1])}</a>.'
    return f"""{P.cabeza(p["titulo"], p["desc"], url, og, ld)}{cab}<main class="contenedor pagina-categoria">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <a href="/juegos/">Juegos de PC por búsqueda</a> › <span>{esc(p["h1"])}</span></nav>
    <h1 class="titulo-categoria">{esc(p["h1"])}</h1>
    <p class="intro-categoria">{datos_curiosos(p["sel"], p.get("tienda"))}</p>
    <p class="intro-categoria">{esc(p["intro"])}{extra}</p>
    <p class="pr-fecha">Precios comprobados el {esc(P.fecha_larga(datos["actualizado"]))} a las {datos["actualizado"][11:16]}. Se actualizan solos cada mañana.</p>
    <section class="bloque-articulos" aria-labelledby="lista-juegos">
      <h2 class="titulo-seccion" id="lista-juegos">{p["subtitulo"]}</h2>
      <small class="credito-imagen">{credito(sel)}</small>
      <div class="rejilla">
        <span hidden></span>
{chr(10).join(tarjeta(x, p.get("tienda")) for x in sel)}
      </div>
    </section>
    <section class="ficha-bloque" aria-labelledby="otras-busquedas">
      <h2 class="titulo-seccion" id="otras-busquedas">Otras listas que te pueden interesar</h2>
      <ul>{art}{relacionadas(p, publicadas)}</ul>
      <p class="pr-enlaces"><a class="lm-enlace" href="/precios/">Precios de todos los juegos</a> <a class="lm-enlace" href="/pc/#ofertas">Ofertas de PC de esta semana</a> <a class="lm-enlace" href="/lo-mueve-mi-pc/">¿Lo mueve mi PC?</a></p>
    </section>
  </main>
{pie}"""


def html_indice(publicadas):
    cab, pie, *_ = P.COMUN
    cab = P.marcar_menu(cab, "/juegos/")
    url = WEB + "/juegos/"
    n = len(LISTA)
    titulo = "Juegos de PC por tipo de búsqueda: baratos, de terror, co-op"
    desc = f"Listas de juegos de PC por género, precio y tipo (terror, cooperativos, baratos, PC flojo), con el precio de hoy en Steam e Instant Gaming."
    grupos = [("Por género", [p for p in publicadas if p["slug"] in GENEROS]),
              ("Baratos por género", [p for p in publicadas if p["slug"].endswith("-baratos")]),
              ("Por tienda: Instant Gaming", [p for p in publicadas if p["slug"].startswith("instant-gaming")]),
              ("Por tienda: Steam", [p for p in publicadas if p["slug"].startswith("steam-") and not p["slug"].startswith("steam-deck")]),
              ("Por precio y rebaja", [p for p in publicadas if p["slug"].startswith("menos-de") or p["slug"] in ("mitad-de-precio", "rebajados-hoy", "mas-baratos-en-instant-gaming", "para-pc-flojo")])]
    bloques = ""
    for t, ps in grupos:
        if ps:
            lis = "".join(f'<li><a href="/juegos/{q["slug"]}/">{esc(q["h1"])}</a> ({len(q["sel"])} juegos)</li>' for q in ps)
            bloques += f'    <section class="ficha-bloque"><h2 class="titulo-seccion">{t}</h2><ul>{lis}</ul></section>\n'
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": titulo, "description": desc, "url": url, "inLanguage": "es-ES", "dateModified": HOY},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": WEB + "/"},
            {"@type": "ListItem", "position": 2, "name": "Juegos de PC por búsqueda", "item": url}]}]}
    return f"""{P.cabeza(titulo, desc, url, WEB + "/img/juegos/ofertas/1091500.jpg", ld)}{cab}<main class="contenedor pagina-categoria">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <span>Juegos de PC por búsqueda</span></nav>
    <h1 class="titulo-categoria">Juegos de PC por tipo de búsqueda</h1>
    <p class="intro-categoria">Listas de los {n} juegos que vigilamos, agrupadas como se buscan: por género, por lo que quieres gastar o por lo que aguanta tu PC. Se rehacen solas cada mañana con el precio más bajo entre Steam e Instant Gaming, y solo se muestran las listas que tienen juegos suficientes ese día.</p>
{bloques}  </main>
{pie}"""


# ------------------------------------------------------------------ enlaces desde otras páginas y sitemap
def enlazar(publicadas):
    marca_i, marca_f = "<!-- intenciones -->", "<!-- /intenciones -->"
    def poner(ruta, bloque):
        t = open(ruta, encoding="utf-8").read()
        t = re.sub(re.escape(marca_i) + r".*?" + re.escape(marca_f) + r"\n?", "", t, flags=re.S)
        if bloque:
            k = t.rfind("</main>")
            t = t[:k] + marca_i + bloque + marca_f + "\n  " + t[k:]
        open(ruta, "w", encoding="utf-8").write(t)
    # /precios/: lista completa de temas
    lis = "".join(f'<li><a href="/juegos/{p["slug"]}/">{esc(p["h1"])}</a></li>' for p in publicadas[:12])
    poner(os.path.join(RAIZ, "precios", "index.html"),
          f'<section class="ficha-bloque"><h2 class="titulo-seccion">Busca por tipo de juego</h2><ul>{lis}</ul><p><a href="/juegos/">Ver todas las listas</a></p></section>')
    # cada ficha de precios: hasta 4 listas donde se ve el juego (no basta con que cumpla: tiene que estar entre los mostrados)
    vistos = {p["slug"]: {y["id"] for y in visibles(p)} for p in publicadas}
    for x in LISTA:
        ruta = os.path.join(RAIZ, "precios", x["id"], "index.html")
        if not os.path.exists(ruta):
            continue
        dentro = [p for p in publicadas if x["id"] in vistos[p["slug"]]]
        dentro.sort(key=lambda p: (len(p["sel"]), p["slug"]))
        dentro = dentro[:4]
        bloque = ""
        if dentro:
            lis = "".join(f'<li><a href="/juegos/{p["slug"]}/">{esc(p["h1"])}</a></li>' for p in dentro)
            bloque = (f'<section class="ficha-bloque"><h2 class="titulo-seccion">Listas donde sale este juego</h2><ul>{lis}</ul></section>')
        poner(ruta, bloque)  # sin listas, se quita el bloque que hubiera


def contenido(t):
    """Los juegos y precios de una lista: lo que decide si ha cambiado (la hora de la comprobación no cuenta)."""
    m = re.search(r'<div class="rejilla">.*?</section>', t, re.S)
    return re.sub(r"\s+", " ", m.group(0)) if m else "".join(re.findall(r'<ul>.*?</ul>', t[t.index("<main"):], re.S))


def fechar(nuevo, viejo, vieja_fecha):
    """(página, fecha): si la lista es la misma que ayer, conserva la fecha que tenía."""
    if not viejo or not vieja_fecha or contenido(viejo) != contenido(nuevo):
        return nuevo, HOY
    return nuevo.replace(f'"dateModified": "{HOY}"', f'"dateModified": "{vieja_fecha}"').replace(f'"dateModified":"{HOY}"', f'"dateModified":"{vieja_fecha}"'), vieja_fecha


def sitemap(fechas):
    """fechas: {dirección dentro de /juegos/: fecha}."""
    f = os.path.join(RAIZ, "sitemap.xml")
    t = open(f, encoding="utf-8").read()
    t = re.sub(r"  <url><loc>" + re.escape(WEB) + r"/juegos/[^<]*</loc><lastmod>[^<]*</lastmod></url>\n", "", t)
    nuevas = "".join(f"  <url><loc>{WEB}/juegos/{s}</loc><lastmod>{d}</lastmod></url>\n" for s, d in fechas.items())
    t = t.replace("</urlset>", nuevas + "</urlset>")
    open(f, "w", encoding="utf-8").write(t)


def main():
    P.COMUN = P.trozos_comunes()
    P.datos_globales = datos
    paginas = construir()
    publicadas, descartadas = [], []
    for p in paginas:
        if len(p["sel"]) < MIN_JUEGOS:
            descartadas.append((p["slug"], len(p["sel"])))
            continue
        if len(p["titulo"]) > 65 or len(p["desc"]) > 160:
            print(f"AVISO SEO {p['slug']}: título {len(p['titulo'])} / descripción {len(p['desc'])}", file=sys.stderr)
        publicadas.append(p)
    iguales = {}
    for p in publicadas:
        iguales.setdefault(frozenset(x["id"] for x in visibles(p)), []).append(p["slug"])
    for slugs in iguales.values():
        if len(slugs) > 1:
            print(f"AVISO listas repetidas (enseñan los mismos juegos): {', '.join(slugs)}", file=sys.stderr)
    raiz = os.path.join(RAIZ, "juegos")
    mapa = dict(re.findall(re.escape(WEB) + r"/juegos/([^<]*)</loc><lastmod>([^<]*)<", open(os.path.join(RAIZ, "sitemap.xml"), encoding="utf-8").read()))
    viejas = {}
    for s in mapa:
        ruta = os.path.join(raiz, *s.split("/"), "index.html") if s else os.path.join(raiz, "index.html")
        if os.path.exists(ruta):
            viejas[s] = open(ruta, encoding="utf-8").read()
    if os.path.isdir(raiz):
        shutil.rmtree(raiz)
    os.makedirs(raiz)
    fechas = {}
    for s, t in [("", html_indice(publicadas))] + [(p["slug"] + "/", html_pagina(p, publicadas)) for p in publicadas]:
        t, fechas[s] = fechar(t, viejas.get(s), mapa.get(s))
        os.makedirs(os.path.join(raiz, s), exist_ok=True)
        open(os.path.join(raiz, s, "index.html"), "w", encoding="utf-8").write(t)
    enlazar(publicadas)
    sitemap(fechas)
    print(f"Páginas por intención publicadas: {len(publicadas)}")
    if descartadas:
        print("Sin publicar (menos de %d juegos): %s" % (MIN_JUEGOS, ", ".join(f"{s} ({n})" for s, n in descartadas)))


if __name__ == "__main__":
    main()
