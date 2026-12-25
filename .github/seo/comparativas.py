#!/usr/bin/env python3
"""Recalcula las cifras de las 12 comparativas de /requisitos/comparar/ con la misma cuenta que «¿Lo mueve mi PC?» y las fichas:
recuentos por nivel, tabla de juegos donde se nota la diferencia, preguntas frecuentes, descripción y fecha. El resto no se toca.
Sin red; sin datos nuevos no cambia nada. Uso, después de añadir juegos: python3 .github/seo/comparativas.py
(y después fichas_requisitos.py, que pone la descripción nueva en el buscador, y fechas_sitemap.py)"""
import datetime as dt
import glob
import html
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fichas_requisitos as F  # noqa: E402

C, esc = F.C, F.esc
CORTO = ("No llega", "Justito", "Medio", "Alto", "Ultra", "Ultra 1440p")


def paginas():
    return sorted(glob.glob(os.path.join(C.RAIZ, "requisitos", "comparar", "*", "index.html")))


def calcular(a, b):
    """[(juego, nivel con a, nivel con b)] de los juegos en los que se puede contestar con las dos gráficas."""
    pa, pb = C.puntos()[a], C.puntos()[b]
    return sorted(((j, C.nivel(j, pa, a), C.nivel(j, pb, b)) for j in C.juegos().values() if C.se_sabe(j, pa) and C.se_sabe(j, pb)),
                  key=lambda x: x[0]["nombre"].lower())


def cambiar(pat, nuevo, t):
    t, n = re.subn(pat, lambda _: nuevo, t, flags=re.S)
    assert n == 1, (n, pat)
    return t


def comparativa(t, hoy=None):
    antes = t
    a, b = re.search(r'<h1 class="titulo-categoria">(.*?) vs (.*?):', t).groups()
    claves = [urllib.parse.unquote(x) for x in re.findall(r'/lo-mueve-mi-pc/\?grafica=([^"]+)"', t)]
    filas = calcular(*claves)
    n = len(filas)
    por = [[sum(f[k] == nv for f in filas) for nv in range(6)] for k in (1, 2)]
    t = re.sub(r"requisitos oficiales de \d+ juegos", f"requisitos oficiales de {n} juegos", t)

    for nv, rotulo in enumerate(("No llega", "Justito, en bajo", "En medio", "En alto a 1080p", "En ultra a 1080p", "En ultra, incluso a 1440p")):
        t = cambiar(rf'(?<=<th scope="row">{rotulo}</th>)<td>\d+</td><td>\d+</td>', f"<td>{por[0][nv]}</td><td>{por[1][nv]}</td>", t)

    dif = [f for f in filas if f[1] != f[2]]
    if dif:
        trs = "".join(f'<tr><th scope="row"><a href="{j["ficha"]}">{esc(j["nombre"])}</a></th><td>{CORTO[x]}</td><td>{CORTO[y]}</td></tr>' for j, x, y in dif)
        bloque = (f'<section class="ficha-bloque" aria-labelledby="dif">\n      <h2 class="titulo-seccion" id="dif">Juegos donde se nota la diferencia ({len(dif)})</h2>\n'
                  "      <p>En estos juegos una de las dos llega a unos ajustes mejores. En el resto van igual.</p>\n"
                  '      <div class="tabla-scroll"><table class="tabla-comparar"><thead><tr><th scope="col">Juego</th>'
                  f'<th scope="col">{a}</th><th scope="col">{b}</th></tr></thead><tbody>{trs}</tbody></table></div>\n    </section>')
    else:
        bloque = "<p>En los juegos que tenemos analizados, las dos llegan a los mismos ajustes.</p>"
    t = cambiar(r'<section class="ficha-bloque" aria-labelledby="dif">.*?</section>|<p>En los juegos que tenemos analizados,[^<]*</p>', bloque, t)

    respuestas = {}
    for patron, nuevo in (
            (r"Con la [^<]*? de \d+ juegos van en alto o mejor; con la [^<]*?, \d+\.",
             f"Con la {a}, {sum(por[0][3:])} de {n} juegos van en alto o mejor; con la {b}, {sum(por[1][3:])}."),
            (r"La [^<]*? llega al mínimo en \d+ de \d+ juegos y la [^<]*? en \d+\.",
             f"La {a} llega al mínimo en {n - por[0][0]} de {n} juegos y la {b} en {n - por[1][0]}.")):
        t = cambiar(rf"(?<=[ >]){patron}(?=</p>)", nuevo, t)
    for p, r in re.findall(r"<h3>(.*?)</h3><p>(.*?)</p>", t):
        respuestas[html.unescape(p)] = html.unescape(re.sub("<[^>]+>", "", r))
    desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)', t).group(1))
    t = F.poner_datos(t, None, desc, respuestas=respuestas)
    return F.poner_datos(t, None, hoy=hoy) if hoy and t != antes else t


def main():
    nuevo = {}
    for ruta in paginas():
        t = F.leer(ruta)
        x = comparativa(t, dt.date.today().isoformat())
        if x != t:
            nuevo[ruta] = x
    for ruta, t in nuevo.items():
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(t)
    print(f"{len(paginas())} comparativas, {len(nuevo)} cambiadas")


if __name__ == "__main__":
    main()
