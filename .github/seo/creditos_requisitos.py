#!/usr/bin/env python3
"""Pone el crédito de la carátula en las fichas de /requisitos/ y en su índice. Se puede repetir sin duplicar.
Las fichas no tienen generador en el repositorio: ejecutar esto después de añadir fichas nuevas.
Usa el mismo texto que /precios/ (función credito de .github/precios/precios.py).
Uso (raíz del repo): python3 .github/seo/creditos_requisitos.py"""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "precios"))
from precios import credito  # noqa: E402

VIEJO = re.compile(r'    <small class="credito-imagen">[^\n]*</small>\n')


def ficha(t):
    m = re.search(r'<img class="ficha-portada" src="([^"]+)"', t)
    if not m:
        return t  # comparativas y páginas de gráficas: no llevan carátula
    corte = t.index("\n    </div>\n", m.end()) + len("\n    </div>\n")
    linea = f'    <small class="credito-imagen">{credito(m.group(1))}</small>\n'
    return t[:corte] + linea + VIEJO.sub("", t[corte:], count=1)


def indice(t):
    t = re.sub(r'      <small class="credito-imagen">[^\n]*</small>\n', "", t)
    linea = '      <small class="credito-imagen">Carátulas: Steam y webs oficiales de los juegos. Pertenecen a sus editoras.</small>\n'
    corte = t.index('      <div class="rejilla">')
    return t[:corte] + linea + t[corte:]


def main():
    cambios = 0
    for f in sorted(glob.glob("requisitos/**/index.html", recursive=True)):
        with open(f, encoding="utf-8") as fh:
            antes = fh.read()
        despues = indice(antes) if f.replace("\\", "/") == "requisitos/index.html" else ficha(antes)
        if despues != antes:
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(despues)
            cambios += 1
    print(cambios, "páginas cambiadas")


if __name__ == "__main__":
    main()
