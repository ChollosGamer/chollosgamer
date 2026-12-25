#!/usr/bin/env python3
"""Apunta en js/lo-mueve-datos.js las piezas que el mínimo publicado de cada juego nombra y que puntúan menos que la nota del juego:
citaG (gráficas) y citaC (procesadores). La herramienta y las fichas nunca contestan «No llega» a esas piezas ni a las mejores de su
misma marca: se quedan en «justito». La fuente es la tabla «Requisitos oficiales» de cada ficha. Sin red y se puede repetir.
Uso, después de añadir juegos o cambiar requisitos: python3 .github/seo/citadas.py"""
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "precios"))
import comparar as C  # noqa: E402

DATOS = os.path.join(C.RAIZ, "js", "lo-mueve-datos.js")
NO_SIGUE = r"(?![a-z0-9])(?![\s-]*(?:ti|super|xtx?|gre|max|mobile|m)\b)"  # «GTX 1050» no es «GTX 1050 Ti», ni «R9 280» «R9 280X»


def publicados(j):
    """{fila: [mínimo, recomendado]} de la tabla «Requisitos oficiales» de la ficha."""
    with open(os.path.join(C.RAIZ, j["ficha"].strip("/"), "index.html"), encoding="utf-8") as fh:
        t = fh.read()
    t = t[t.index('id="titulo-oficiales"'):]
    filas = re.findall(r"<tr><th[^>]*>([^<]+)</th><td>(.*?)</td><td>(.*?)</td>", t[:t.index("</table>")], re.S)
    return {f: [html.unescape(re.sub("<[^>]+>", "", x)) for x in (a, b)] for f, a, b in filas}


def _limpio(t):
    return re.sub(r"\s+", " ", re.sub(r"[®™\ufeff]|\((?:r|tm)\)", "", t.lower()))


def graficas(texto):
    """Gráficas de nuestra lista que nombra el texto, sin adivinar: solo el modelo exacto."""
    t, out = _limpio(texto), set()
    for n in C.puntos():
        if n == "GTX 1660 Super / Ti":
            pat = r"(?<!\d)1660[\s-]*(?:super|ti)\b"
        else:
            m = re.fullmatch(r"(RTX|GTX|GT|RX|R9|R7|HD|Arc) (Vega )?([AB]?\d+)( Ti Super| Ti| Super| XTX| XT| GRE)?( \d GB)?", n)
            if not m:
                continue  # integradas: ninguna queda por debajo de la nota de un juego que la nombre
            fam, vega, num, suf, gb = m.groups()
            pat = (r"\bvega[\s-]*" if vega else r"(?<!\d)" if len(num) == 4 and fam in ("RTX", "GTX", "RX") else rf"\b{fam.lower()}[\s-]*") + num.lower()
            pat += (r"[\s-]*" + suf.strip().lower().replace(" ", r"[\s-]*") + r"\b" if suf else NO_SIGUE)
            if gb:  # GTX 1060: sin decir cuánta memoria, cuenta como la de 6 GB
                tres = r"[^/|,;]{0,12}?\b3\s?gb"
                pat += tres if gb == " 3 GB" else f"(?!{tres})"
        if re.search(pat, t):
            out.add(n)
    return out


def procesadores(texto):
    """Procesadores de nuestra lista que nombra el texto. Un modelo sin K o sin X vale por el que sí la lleva, no al revés."""
    citados = {(re.sub(r"\s+", " ", f.replace("-", " ")).strip(), num, suf) for f, num, suf in re.findall(
        r"\b(i[3579]|ryzen ?[3579]|fx)[\s-]*(?:r[357][\s-]*)?(\d{3,5})(k|x3d|xt|x|f|t|te|s|kf)?(?![a-z0-9])", _limpio(texto))}
    citados = {(re.sub(r"ryzen ?(\d)", r"ryzen \1", f), n, s) for f, n, s in citados}
    out = set()
    for grupo in C.catalogo()["procesadores"].values():
        for nombre, _ in grupo:
            m = re.match(r"(?:Core )?(i\d|Ryzen \d|FX)[ -](.*)", nombre)
            if not m:
                continue
            for modelo in m.group(2).split(" / "):
                num, suf = re.fullmatch(r"(\d+)(\w*)", modelo.strip()).groups()
                fam, suf = m.group(1).lower(), suf.lower()
                for f, n, s in citados:
                    if (f, n) == (fam, num) and (s == suf or s in ("", "f", "t", "te", "s") and suf in ("", "f", "k", "x") or s == "kf" and suf == "k"):
                        out.add(nombre)
    return out


def citadas(j):
    """(gráficas, procesadores) del mínimo publicado que puntúan menos que la nota del juego, de menos a más potentes."""
    o = publicados(j)
    pg, pc = C.puntos(), {n: p for g in C.catalogo()["procesadores"].values() for n, p in g}
    def debajo(nombres, p, nota):
        return sorted((n for n in nombres if p[n] < nota), key=lambda n: (p[n], n))
    return (debajo(graficas(o.get("Gráfica", [""])[0]), pg, j["min"]["g"]),
            debajo(procesadores(o.get("Procesador", [""])[0]), pc, j["min"]["c"]))


def main():
    with open(DATOS, encoding="utf-8") as fh:
        t = antes = fh.read()
    n = 0
    for i, j in C.juegos().items():
        a = t.index(f'id: "{i}"')
        a = t.index("min: {", a)
        b = re.compile(r"\]\s*(?:, cita[GC]: \[[^\]]*\]\s*)*\}").search(t, a)
        extra = "".join(f", {k}: {json.dumps(v, ensure_ascii=False)}" for k, v in zip(("citaG", "citaC"), citadas(j)) if v)
        n += bool(extra)
        t = t[:b.start()] + "]" + extra + (" }" if t[b.end() - 2] == " " else "}") + t[b.end():]
    if t != antes:
        with open(DATOS, "w", encoding="utf-8") as fh:
            fh.write(t)
    print(f"{n} juegos nombran en su mínimo alguna pieza por debajo de su nota")


if __name__ == "__main__":
    main()
