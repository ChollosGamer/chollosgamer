#!/usr/bin/env python3
"""Rehace en las fichas de /requisitos/ lo que se calcula con datos del repo (el resto de la ficha no se toca):
  - fichas de juego: entradilla, «¿Pide mucho?», con qué gráficas va, juegos parecidos, dos preguntas frecuentes y la descripción.
  - fichas de gráfica (/requisitos/grafica/): listas por nivel, recuentos, título y descripción.
  - buscar/indice.json: título y descripción de todas ellas. sitemap.xml: fecha solo de las que cambian de verdad.
Sin red. Se puede repetir: sin datos nuevos no cambia nada. Primero lo calcula todo y luego escribe, así un fallo no
deja páginas a medias. No usa precios: los de hoy van en /precios/ y aquí obligarían a tocar mil páginas cada día.
Uso: python3 .github/seo/fichas_requisitos.py"""
import datetime as dt
import html
import json
import os
import re
import sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, ".github", "precios"))
import comparar as C  # noqa: E402

WEB = "https://chollosgamer.es"
esc = C.esc
INI, FIN = "    <!-- comparar -->\n", "    <!-- /comparar -->\n"
AUTO = "<!-- auto -->"  # delante de las respuestas que escribe este programa
P1650, PINTEGRADA = "¿Va {} en una GTX 1650?", "¿Funciona en un portátil sin gráfica dedicada?"
# Respuestas de plantilla de las primeras fichas: se cambian por una con los datos del juego. Las escritas a mano se quedan.
GENERICAS = re.compile(r"Sí, de sobra(: podrás subirlo casi todo al máximo a 1080p)?\.$"
                       r"|Justito: la GTX 1650 cumple el mínimo\. Podrás jugar en bajo a 1080p, con FSR"
                       r"|No llega a los mínimos oficiales: la GTX 1650 (rinde por debajo de lo que pide el juego|se queda corta para este juego)\."
                       r"|Sí, en medio a 1080p\. Con el escalado|Sí, bien: la GTX 1650 cumple los recomendados\."
                       r"|.*Compruébalo con tu modelo exacto en la herramienta de arriba\.$")


# ---------------------------------------------------------------- piezas
def entradilla(j):
    return (f"Los requisitos <strong>oficiales</strong> de {esc(j['nombre'])}, en sencillo. "
            "Elige tus piezas y te decimos si tu PC lo mueve y con qué ajustes.")


def descripcion(j):
    n, m, r = j["nombre"], j["min"], j.get("rec")
    disco = f" y {C.gb(j['disco'])} libres" if (j.get("disco") or 0) > 1 else ""
    coma = "," if disco else " y"
    primera = f"{n} en PC pide {C.gb(m['ram'])} de RAM{disco}, pero no publica qué gráfica necesita." if not C.se_sabe(j) else None
    partes = [primera or f"{n} en PC pide como mínimo {C.minimo(j)}{coma} {C.gb(m['ram'])} de RAM{disco}."]
    if r and (r["txt"][1], r["ram"]) != (m["txt"][1], m["ram"]):
        partes.append(f" Recomendado: {C.minimo(j, 'rec')} y {C.gb(r['ram'])}.")
    partes.append(" Comprueba si tu PC lo mueve.")
    if len("".join(partes)) > 160 and len(partes) == 3:
        del partes[1]
    d = "".join(partes)
    return d if len(d) <= 160 else None


def tabla_graficas(j):
    """Desde qué gráfica de las comparativas se llega a cada nivel. Solo los niveles en los que alguna se queda."""
    niveles, n = C.niveles(j), esc(j["nombre"])
    if not C.se_sabe(j):
        rec = f" Lo que sí recomienda es una {esc(C.minimo(j, 'rec'))}." if j.get("rec") else ""
        return (f'    <section class="ficha-bloque" aria-labelledby="titulo-graficas">\n      <h2 class="titulo-seccion" id="titulo-graficas">'
                f'Con qué gráfica va bien {n}</h2>\n      <p>No lo sabemos: el juego no publica qué gráfica necesita como mínimo.{rec}</p>\n    </section>\n')

    def nombres(k):  # las más modestas de ese nivel; dos si rinden igual
        con = [(g, u) for g, u, x in niveles if x == k]
        rinde = {g: C.puntos()[clave] for g, clave, _ in C.GRAFICAS}
        return " o ".join(f'<a href="{u}">{g}</a>' for g, u in con if rinde[g] == rinde[con[0][0]])
    hay = sorted({k for *_, k in niveles}, reverse=True)
    if hay[-1] >= 4:  # todas sobradas: una tabla no aporta nada
        g, u, _ = niveles[0]
        cuerpo = f'<p>No necesitas tarjeta gráfica: la <a href="{u}">{g}</a> de muchos portátiles ya lo mueve en ultra a 1080p.</p>'
    else:
        filas = ""
        for k in hay:
            if k:
                filas += f'<tr><th scope="row">{C.NIVELES[k]}</th><td>Desde {nombres(k)}</td></tr>'
            else:
                g, u, _ = [x for x in niveles if x[2] == 0][-1]
                filas += f'<tr><th scope="row">{C.NIVELES[0]}</th><td><a href="{u}">{g}</a>{" o inferior" if niveles[0][0] != g else ""}</td></tr>'
        if hay[0] < 3:
            filas = f'<tr><th scope="row">{C.NIVELES[3]}</th><td>Ninguna de las {len(niveles)} que comparamos: hace falta una más potente que la {niveles[-1][0]}</td></tr>' + filas
        cuerpo = f'<div class="tabla-scroll"><table class="tabla-comparar"><tbody>{filas}</tbody></table></div>'
    nota = ('<p class="lm-nota">Estimación nuestra a partir de los requisitos oficiales, con procesador y RAM a la altura.'
            + ("" if j.get("rec") else " El juego no publica recomendados: usamos el doble del mínimo.")
            + (" El juego no nombra ninguna gráfica, solo memoria o versión de DirectX u OpenGL: tómalo como orientativo." if j["min"].get("aprox") else "") + "</p>")
    return (f'    <section class="ficha-bloque" aria-labelledby="titulo-graficas">\n      <h2 class="titulo-seccion" id="titulo-graficas">'
            f'Con qué gráfica va bien {n}</h2>\n      {cuerpo}\n      {nota}\n    </section>\n')


def tabla_parecidos(i):
    j, todos = C.juegos()[i], C.parecidos(i)
    menos = [k for k in todos if C.frente(j, C.juegos()[k]) == "Pide menos"]
    n = esc(j["nombre"])
    if len(menos) >= 3 and j["min"]["g"] >= 25:  # a quien ya le vale cualquier PC no le hace falta uno que pida menos
        sel, titulo, col = C.elegir(menos, 5), f"Parecidos a {n} que piden menos PC", False
    else:
        sel, titulo, col = C.elegir(todos, 5), f"Juegos parecidos a {n} y qué piden", True
    if len(sel) < 3:
        return ""
    filas = ""
    for k in sel:
        o = C.juegos()[k]
        filas += (f'<tr><th scope="row"><a href="{o["ficha"]}">{esc(o["nombre"])}</a></th>'
                  f'<td>{esc(o["min"]["txt"][1])}, {C.gb(o["min"]["ram"])} de RAM</td>{f"<td>{C.frente(j, o)}</td>" if col else ""}</tr>')
    comun = C.en_comun(i, sel)
    intro = f"      <p>Tienen en común: {comun}.</p>\n" if comun else ""
    return (f'    <section class="ficha-bloque" aria-labelledby="titulo-parecidos">\n      <h2 class="titulo-seccion" id="titulo-parecidos">{titulo}</h2>\n{intro}'
            f'      <div class="tabla-scroll"><table class="tabla-comparar"><thead><tr><th scope="col">Juego</th><th scope="col">Mínimo</th>'
            + ('<th scope="col">Frente a este</th>' if col else "") + f"</tr></thead><tbody>{filas}</tbody></table></div>\n    </section>\n")


def bloque(i):
    j = C.juegos()[i]
    lis = "".join(f"<li>{f}</li>" for f in C.frases_requisitos(i, ANOS))
    exige = (f'    <section class="ficha-bloque lm-explica" aria-labelledby="titulo-exige">\n      <h2 class="titulo-seccion" id="titulo-exige">'
             f'¿Pide mucho {esc(j["nombre"])}?</h2>\n      <ul>{lis}</ul>\n    </section>\n')
    return INI + exige + tabla_graficas(j) + tabla_parecidos(i) + FIN


# ---------------------------------------------------------------- ficha de juego
def firma(t):
    """El texto de la página sin cifras ni enlaces a otros juegos: si solo cambia eso, la ficha no cuenta como modificada."""
    m = t[t.index("<main"):t.index("</main>")]
    m = re.sub(r'<section class="ficha-bloque" aria-labelledby="titulo-parecidos">.*?</section>|<aside.*?</aside>|<!--.*?-->', "", m, flags=re.S)
    return re.sub(r"[\d\s]+", " ", re.sub(r"<[^>]+>", " ", m)).strip()


def poner_datos(t, url, desc=None, titulo=None, respuestas=None, hoy=None):
    """Cambia descripción, título, respuestas y fecha en las metas y en el JSON-LD."""
    if desc:
        for campo in ('name="description"', 'property="og:description"'):
            t = re.sub(rf'(<meta {campo} content=")[^"]*', lambda m: m.group(1) + esc(desc), t, count=1)
    if titulo:
        t = re.sub(r"<title>.*?</title>", lambda _: f"<title>{esc(titulo)}</title>", t, count=1)
        t = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m.group(1) + esc(titulo), t, count=1)

    def ld(m):
        d = json.loads(m.group(2))
        for x in d.get("@graph", [d]):
            if x.get("@type") == "Article":
                if desc:
                    x["description"] = desc
                if titulo:
                    x["headline"] = titulo
                if hoy:
                    x["dateModified"] = hoy
            for q in x.get("mainEntity", []) if x.get("@type") == "FAQPage" else []:
                if respuestas and q["name"] in respuestas:
                    q["acceptedAnswer"]["text"] = respuestas[q["name"]]
        return m.group(1) + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + m.group(3)
    return re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)', ld, t, flags=re.S)


def ficha(t, i, gratis):
    j, antes = C.juegos()[i], t
    n = esc(j["nombre"])
    t = re.sub(r'<p class="intro-categoria">.*?</p>', lambda _: f'<p class="intro-categoria">{entradilla(j)}</p>', t, count=1, flags=re.S)
    # frases que estaban iguales en todas las fichas
    t = re.sub(r"        <li><strong>En portátil:</strong> si tu portátil tiene más de 5 o 6 años, [^\n]*</li>\n", "", t)
    t = re.sub(r"      <p>Es una estimación nuestra a partir de los requisitos oficiales\.[^\n]*</p>\n", "", t)
    t = re.sub(r'        <p class="lm-oferta-texto">Ahora mismo [^\n]* no está en nuestras ofertas de la semana\.[^\n]*</p>\n', "", t)
    t = re.sub(r"      <p>Estos son los fallos más típicos con juegos como [^\n]*</p>\n", "", t)
    # «En sencillo»: frases de plantilla que daban por publicados unos recomendados que no existen, o por buena cualquier
    # gráfica cuando el juego no dice cuál pide
    if not j.get("rec"):
        t = re.sub(r"        <li><strong>Para ir fluido:</strong> con una <strong>[^<]*</strong> y [^<]* de RAM vas de sobra\.</li>\r?\n", "", t)
        t = re.sub(r"        <li><strong>Para ir bien en alto a 1080p:</strong> (?:lo recomendado es|<strong>vale casi cualquier gráfica)[^\n]*</li>\r?\n", "", t)
    if not C.se_sabe(j):
        t = re.sub(r"(<li><strong>Para jugar en bajo:</strong> )<strong>vale casi cualquier gráfica</strong>, también muchas integradas, con",
                   r"\1el juego no dice qué gráfica necesita; de memoria,", t)
    # preguntas frecuentes
    respuestas = {}
    for pregunta, texto in ((P1650.format(j["nombre"]), C.gtx1650(j)), (PINTEGRADA, C.integradas(j))):
        pat = re.compile(r"(<h3>" + re.escape(esc(pregunta)) + r"</h3>\s*)(" + re.escape(AUTO) + r")?<p>(.*?)</p>")
        m = pat.search(t)
        if m and (m.group(2) or GENERICAS.match(m.group(3))):
            t = t[:m.start()] + f"{m.group(1)}{AUTO}<p>{esc(texto)}</p>" + t[m.end():]
            respuestas[pregunta] = texto
    # bloque nuevo, detrás de «En sencillo»
    t = re.sub(re.escape(INI) + ".*?" + re.escape(FIN) + r"\n?", "", t, flags=re.S)
    k = t.index('    <section class="ficha-bloque" aria-labelledby="titulo-errores">')
    t = t[:k] + bloque(i) + "\n" + t[k:]
    # final: los parecidos ya van en su tabla; a los gratis, que no tienen géneros puestos, se les enlazan otros gratis
    lis = ""
    if i in gratis and not C.parecidos(i):
        p = gratis.index(i)
        lis = '<li class="rel-sep"><strong>Más juegos gratis</strong></li>' + "".join(
            f'<li><a href="{o["ficha"]}">Requisitos de {esc(o["nombre"])}</a></li>'
            for o in (C.juegos()[gratis[(p + d) % len(gratis)]] for d in range(1, 7)))
    generales = '<li><a href="/requisitos/">Ver las fichas de todos los juegos</a></li><li><a href="/lo-mueve-mi-pc/">Comprobar cualquier otro juego</a></li>'
    t = re.sub(r'(<aside class="relacionados">\s*<h2>[^<]*</h2>\s*<ul>).*?(</ul>)', lambda m: m.group(1) + lis + generales + m.group(2), t, count=1, flags=re.S)
    t = poner_datos(t, j["ficha"], descripcion(j), respuestas=respuestas)
    if firma(t) != firma(antes):
        t = poner_datos(t, j["ficha"], hoy=HOY)
    assert n in t
    return t


# ---------------------------------------------------------------- fichas de gráfica
def grafica(t, nombre, clave, url):
    antes, p = t, C.puntos()[clave]
    por = {k: [] for k in range(6)}
    for j in C.juegos().values():
        if C.se_sabe(j, p):
            por[C.nivel(j, p, clave)].append(j)
    total = sum(map(len, por.values()))  # los que no publican qué gráfica piden no cuentan
    for k, js in por.items():
        js.sort(key=lambda j: j["nombre"].lower())
        lis = "".join(f'<li><a href="{j["ficha"]}">{esc(j["nombre"])}</a></li>' for j in js)
        t = re.sub(rf'(id="n{k}">[^<]*<span class="cuenta-nivel">)\(\d+\)(</span>.*?<ul class="lista-juegos-grafica">).*?(</ul>)',
                   lambda m: f"{m.group(1)}({len(js)}){m.group(2)}{lis}{m.group(3)}", t, count=1, flags=re.S)
    llegan, ultra = total - len(por[0]), len(por[4]) + len(por[5])
    t = re.sub(r"requisitos oficiales de \d+ juegos de PC\. Con ella, <strong>\d+ juegos</strong>",
               f"requisitos oficiales de {total} juegos de PC. Con ella, <strong>{llegan} juegos</strong>", t)
    largo = re.search(r"<h1[^>]*>Juegos que mueve una (.*?)</h1>", t).group(1)
    # si llegan casi todos, el dato que distingue a una gráfica de otra es cuántos van en ultra
    titulo = f"Juegos que mueve una {largo}: {ultra} en ultra" if llegan >= total * .98 else f"Juegos que mueve una {largo}: {llegan} de {total} juegos"
    bajos = len(por[1]) + len(por[2])
    desc = (f"De {total} juegos de PC, con una {largo} van {ultra} en ultra, {len(por[3])} en alto y {bajos} en medio o bajo"
            + (f"; {len(por[0])} no llegan" if por[0] else "") + ". Lista según sus requisitos oficiales.")
    t = poner_datos(t, url, desc, titulo)
    return poner_datos(t, url, hoy=HOY) if t != antes else t


# ---------------------------------------------------------------- todo junto
def leer(ruta):
    with open(os.path.join(RAIZ, ruta), encoding="utf-8") as fh:
        return fh.read()


def main():
    global HOY, ANOS
    HOY = dt.date.today().isoformat()
    antes, nuevo = {}, {}
    for i, j in C.juegos().items():
        ruta = j["ficha"].strip("/") + "/index.html"
        if os.path.exists(os.path.join(RAIZ, ruta)):
            antes[ruta] = (j["ficha"], leer(ruta), i)
    for _, t, i in antes.values():
        m = re.search(r"Salida en PC: (?:[^.<]*? de )?((?:19|20)\d\d)\b", t)
        if m:
            ANOS[i] = int(m.group(1))
    gratis = sorted(i for _, t, i in antes.values() if "<span>Precio</span><strong>Gratis</strong>" in t)
    for ruta, (url, t, i) in antes.items():
        nuevo[ruta] = ficha(t, i, gratis)
    for nombre, clave, url in C.GRAFICAS:
        if "/grafica/" in url:
            ruta = url.strip("/") + "/index.html"
            antes[ruta] = (url, leer(ruta), None)
            nuevo[ruta] = grafica(antes[ruta][1], nombre, clave, url)

    mapa, cambios, fechas = leer("sitemap.xml"), 0, {}
    for ruta, t in nuevo.items():
        m = re.search(r'"dateModified":"([^"]*)"', t)
        if m:
            fechas[WEB + antes[ruta][0]] = m.group(1)[:10]
    mapa_nuevo = re.sub(r"(<loc>([^<]*)</loc><lastmod>)[^<]*", lambda m: m.group(1) + fechas.get(m.group(2), m.group(0)[len(m.group(1)):]), mapa)

    indice = json.loads(leer("buscar/indice.json"))
    for x in indice:
        if x["u"].startswith("/requisitos/"):
            ruta = x["u"].strip("/") + "/index.html"
            t = nuevo.get(ruta) or leer(ruta)
            x["d"] = html.unescape(re.search(r'<meta name="description" content="([^"]*)', t).group(1))
            if "/grafica/" in x["u"]:
                x["t"] = html.unescape(re.search(r"<title>(.*?)</title>", t).group(1))
    indice_nuevo = json.dumps(indice, ensure_ascii=False, separators=(",", ":"))

    for ruta, t in nuevo.items():
        if t != antes[ruta][1]:
            with open(os.path.join(RAIZ, ruta), "w", encoding="utf-8") as fh:
                fh.write(t)
            cambios += 1
    for ruta, viejo, t in (("sitemap.xml", mapa, mapa_nuevo), ("buscar/indice.json", leer("buscar/indice.json"), indice_nuevo)):
        if t.strip() != viejo.strip():
            with open(os.path.join(RAIZ, ruta), "w", encoding="utf-8") as fh:
                fh.write(t)
    print(f"{len(nuevo)} fichas de requisitos, {cambios} cambiadas")


HOY, ANOS = None, {}

if __name__ == "__main__":
    main()
