#!/usr/bin/env python3
"""Añade a cada ficha de /requisitos/ un bloque «Juegos parecidos» con 6 enlaces distintos por ficha.
Mismo reparto circular que /precios/ (así cada ficha recibe enlaces de otras). Se puede repetir sin duplicar.
Uso (raíz del repo): python3 .github/seo/enlaces_relacionados.py"""
import os, re, html, glob
RAIZ = os.getcwd()
INI, FIN = "<!--rel-ini-->", "<!--rel-fin-->"
OFFSETS = (1, 13, 41, 97)
SIN = {"the", "tom", "super", "a", "of", "dead", "world", "star", "grand", "half"}

def franquicia(n):
    p = re.sub(r"[^a-z0-9 ]", "", n.lower().replace("’", "").replace("'", "")).split()
    return " ".join(p[:2]) if len(p) > 1 else (p[0] if p else "")

def elegir(i, ids, nombres):
    n = len(ids); res = []
    fr = franquicia(nombres[ids[i]])
    for k in range(1, n):
        s = ids[(i + k) % n]
        if len(res) < 2 and fr and franquicia(nombres[s]) == fr and fr.split()[0] not in SIN:
            res.append(s)
    for o in OFFSETS:
        for s in (ids[(i + o) % n], ids[(i - o) % n]):
            if s != ids[i] and s not in res and len(res) < 6:
                res.append(s)
    return res

def main():
    ids, nombres = [], {}
    for f in sorted(glob.glob("requisitos/*/index.html")):
        t = open(f, encoding="utf-8").read()
        m = re.search(r"<h1[^>]*>Requisitos de (.*?)(?: en PC.*)?</h1>", t)
        if not m: continue
        s = f.split("/")[1]; ids.append(s); nombres[s] = html.unescape(m.group(1))
    cambios = 0
    for i, s in enumerate(ids):
        f = f"requisitos/{s}/index.html"
        t = open(f, encoding="utf-8").read()
        lis = "".join(f'<li><a href="/requisitos/{r}/">Requisitos de {html.escape(nombres[r], quote=True).replace("&#x27;", "&#x27;")}</a></li>' for r in elegir(i, ids, nombres))
        bloque = f'{INI}<li class="rel-sep"><strong>Juegos parecidos</strong></li>{lis}{FIN}'
        if INI in t:
            nuevo = re.sub(re.escape(INI) + ".*?" + re.escape(FIN), lambda _: bloque, t, flags=re.S)
        else:
            nuevo = t.replace('<aside class="relacionados">\n      <h2>Más fichas de requisitos</h2>\n      <ul>', '<aside class="relacionados">\n      <h2>Más fichas de requisitos</h2>\n      <ul>' + bloque, 1)
        if nuevo != t:
            open(f, "w", encoding="utf-8").write(nuevo); cambios += 1
    print(len(ids), "fichas,", cambios, "cambiadas")
main()
