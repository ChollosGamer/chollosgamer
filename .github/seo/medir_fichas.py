#!/usr/bin/env python3
"""Mide cuánto texto propio tienen las fichas de /precios/ y /requisitos/. Solo lee; tarda unos segundos.
Trocea el <main> de cada ficha en secuencias de 5 palabras, con el nombre del juego cambiado por «JUEGO» (así una frase
idéntica con otro nombre cuenta como repetida). «Propio»: la secuencia no sale en ninguna otra ficha de su sección.
Uso: python3 .github/seo/medir_fichas.py [carpeta del repo]"""
import collections
import glob
import html
import os
import re
import statistics
import sys

RAIZ = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def palabras(pagina):
    m = pagina[pagina.index("<main"):pagina.index("</main>")]
    nombre = re.search(r'<img class="ficha-portada"[^>]* alt="([^"]*)"', m)
    m = re.sub(r"<!--.*?-->|<svg.*?</svg>|<script.*?</script>", " ", m, flags=re.S)
    m = re.sub(r'<a href="/(?:precios|requisitos)/[a-z0-9-]+/">.*?</a>', " ", m, flags=re.S)  # nombres de otros juegos: no son texto propio
    texto = html.unescape(re.sub(r"<[^>]+>", " ", m))
    if nombre:
        texto = texto.replace(html.unescape(nombre.group(1)), "JUEGO")
    return re.findall(r"[\w€%+-]+", texto.lower())


def medir(seccion):
    fichas = {}
    for f in glob.glob(os.path.join(RAIZ, seccion, "*", "index.html")):
        slug = os.path.basename(os.path.dirname(f))
        if slug in ("grafica", "comparar"):
            continue
        fichas[slug] = palabras(open(f, encoding="utf-8").read())
    trozos = {s: {tuple(p[i:i + 5]) for i in range(len(p) - 4)} for s, p in fichas.items()}
    veces = collections.Counter(t for ts in trozos.values() for t in ts)
    muchas = len(fichas) / 2
    propio = {s: sum(veces[t] == 1 for t in ts) for s, ts in trozos.items()}
    casi = {s: sum(veces[t] <= 10 for t in ts) / max(len(ts), 1) for s, ts in trozos.items()}
    comun = {s: sum(veces[t] > muchas for t in ts) / max(len(ts), 1) for s, ts in trozos.items()}
    parte = {s: propio[s] / max(len(trozos[s]), 1) for s in trozos}
    return {"fichas": len(fichas), "palabras": statistics.median(map(len, fichas.values())),
            "propio": statistics.median(parte.values()), "propias": statistics.median(propio.values()),
            "casi": statistics.median(casi.values()), "comun": statistics.median(comun.values()), "por_ficha": {s: (len(fichas[s]), propio[s], parte[s]) for s in fichas}}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for seccion in ("precios", "requisitos"):
        r = medir(seccion)
        print(f"/{seccion}/: {r['fichas']} fichas · mediana de {r['palabras']:.0f} palabras · texto propio {r['propio']:.0%} "
              f"({r['propias']:.0f} secuencias) · en 10 fichas o menos {r['casi']:.0%} · en más de la mitad de las fichas {r['comun']:.0%}")
        peores = sorted(r["por_ficha"].items(), key=lambda x: x[1][2])[:5]
        print("   con menos texto propio: " + ", ".join(f"{s} ({p:.0%})" for s, (_, _, p) in peores))
