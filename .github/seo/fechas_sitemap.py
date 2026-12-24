#!/usr/bin/env python3
"""Pone en sitemap.xml la fecha en que cambió de verdad el texto de cada página (lo dice el historial de git), no la del
último retoque de menú, pie o etiquetas. /precios/, /juegos/ y las fichas de /requisitos/ no: las llevan sus generadores.
Se usa a mano, después de editar páginas y antes del commit (en GitHub Actions no sirve: allí no está el historial completo).
Uso (raíz del repo): python3 .github/seo/fechas_sitemap.py [expresión regular de direcciones que no hay que tocar]"""
import datetime as dt
import re
import subprocess
import sys

WEB = "https://chollosgamer.es"
CON_GENERADOR = re.compile(r"/(precios|juegos)/|/requisitos/(?!comparar/|$)")


def texto(t):
    """Texto del contenido, sin cabecera, pie, enlaces relacionados ni etiquetas."""
    for e in ("main", "article"):
        if f"<{e}" in t and f"</{e}>" in t:
            t = t[t.index(f"<{e}"):t.rindex(f"</{e}>")]
            break
    t = re.sub(r"<!--.*?-->|<aside.*?</aside>|<script.*?</script>", "", t, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()


def versiones(archivos):
    """{archivo: [(commit, fecha)]}, de la más nueva a la más vieja."""
    out, actual = {}, None
    log = subprocess.run(["git", "log", "--format=@%H %cs", "--name-only", "--", *archivos], capture_output=True, text=True, check=True).stdout
    for linea in log.splitlines():
        if linea.startswith("@"):
            actual = tuple(linea[1:].split())
        elif linea:
            out.setdefault(linea, []).append(actual)
    return out


def main():
    if subprocess.run(["git", "rev-parse", "--is-shallow-repository"], capture_output=True, text=True).stdout.strip() != "false":
        sys.exit("Hace falta el historial completo de git: aquí no se puede saber cuándo cambió cada página.")
    saltar = re.compile(sys.argv[1]) if len(sys.argv) > 1 else None
    with open("sitemap.xml", encoding="utf-8") as fh:
        mapa = fh.read()
    urls = [u for u in re.findall(rf"<loc>{re.escape(WEB)}([^<]*)</loc>", mapa) if not CON_GENERADOR.match(u) and not (saltar and saltar.search(u))]
    archivos = {u: (u + ("index.html" if u.endswith("/") else "")).lstrip("/") for u in urls}
    historia = versiones(archivos.values())
    git = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def leer(commit, archivo):
        git.stdin.write(f"{commit}:{archivo}\n".encode())
        git.stdin.flush()
        cab = git.stdout.readline().split()
        if cab[-1] == b"missing":
            return None
        cuerpo = git.stdout.read(int(cab[2]))
        git.stdout.read(1)
        return cuerpo.decode("utf-8", "replace")

    cambios = 0
    for u, archivo in archivos.items():
        with open(archivo, encoding="utf-8") as fh:
            ahora = texto(fh.read())
        fecha = dt.date.today().isoformat()  # texto cambiado y aún sin commit
        for commit, dia in historia.get(archivo, []):
            t = leer(commit, archivo)
            if t is None or texto(t) != ahora:
                break
            fecha = dia
        nuevo = re.sub(rf"(<loc>{re.escape(WEB + u)}</loc><lastmod>)[^<]*", rf"\g<1>{fecha}", mapa)
        cambios += nuevo != mapa
        mapa = nuevo
    git.stdin.close()
    with open("sitemap.xml", "w", encoding="utf-8") as fh:
        fh.write(mapa)
    print(f"{len(urls)} páginas miradas, {cambios} fechas corregidas")


if __name__ == "__main__":
    main()
