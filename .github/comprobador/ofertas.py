#!/usr/bin/env python3
"""Comprobador de precios de las ofertas (portada, /pc/ y mínimos históricos).

Lee cada tarjeta con data-caduca que siga viva, pide el precio de hoy a Steam (API
pública appdetails) y a Instant Gaming y Loaded (su ficha, sin el enlace de afiliado) y lo
compara con lo que pone la web. No cambia ninguna página: escribe
datos/ofertas-estado.json para que el repaso diario solo mire lo que ha cambiado.
También lee Loaded (JSON-LD de su ficha). La reventa y Eneba/Kinguin no se comprueban aquí.

Uso:
  python3 .github/comprobador/ofertas.py
  python3 .github/comprobador/ofertas.py --sin-red   # solo lista las tarjetas que encuentra
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "precios"))
import urllib.error  # noqa: E402
import urllib.parse  # noqa: E402
from precios import MADRID, RAIZ, euros, pedir, precio_ig, precios_steam  # noqa: E402

PAGINAS = ["index.html", "pc/index.html", "minimos-historicos/index.html"]
SALIDA = os.path.join(RAIZ, "datos", "ofertas-estado.json")

RE_TARJETA = re.compile(r'<div class="oferta(?: [^"]*)?"[^>]*?data-caduca="([^"]+)"[^>]*>')
RE_FILA = re.compile(r'<div class="precio-fila ([^"]*)">(.*?)</div>', re.S)


def centimos(fila):
    m = re.search(r"<strong>\s*([0-9.]+),(\d\d)\s*€", fila)
    return int(m.group(1).replace(".", "")) * 100 + int(m.group(2)) if m else None


def precio_loaded(url):
    """(céntimos, hay_stock) o None, leído del JSON-LD de la ficha de Loaded.
    Lanza PermissionError si nos bloquean."""
    try:
        _, txt = pedir(url)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429, 503):
            raise PermissionError(e.code)
        return None
    for bloque in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', txt, re.S):
        try:
            datos = json.loads(bloque)
        except ValueError:
            continue
        for d in (datos if isinstance(datos, list) else [datos]):
            if not isinstance(d, dict) or d.get("@type") != "Product":
                continue
            of = d.get("offers")
            of = of[0] if isinstance(of, list) and of else of
            if isinstance(of, dict) and of.get("price") is not None:
                stock = str(of.get("availability", "InStock")).endswith("InStock")
                return int(round(float(of["price"]) * 100)), stock
    if "challenge-platform" in txt or "cf-chl" in txt or "Just a moment" in txt:
        raise PermissionError("control")
    return None


def tarjetas(ahora):
    """Ofertas vivas, una por juego (appid de Steam), con las páginas donde salen."""
    out = {}
    for pagina in PAGINAS:
        with open(os.path.join(RAIZ, pagina), encoding="utf-8") as f:
            s = re.sub(r"<!--.*?-->", "", f.read(), flags=re.S)
        marcas = list(RE_TARJETA.finditer(s))
        for i, m in enumerate(marcas):
            fin = dt.datetime.fromisoformat(m.group(1))
            if fin <= ahora:
                continue
            tope = marcas[i + 1].start() if i + 1 < len(marcas) else len(s)
            bloque = s[m.end():tope].split("</section>")[0]
            app = re.search(r"store\.steampowered\.com/app/(\d+)", bloque)
            titulo = re.search(r"<h3[^>]*>(.*?)</h3>", bloque, re.S)
            if not app or not titulo:
                continue
            t = out.setdefault(app.group(1), {
                "juego": html.unescape(re.sub("<[^>]+>", "", titulo.group(1))).strip(),
                "steam": int(app.group(1)), "caduca": m.group(1), "paginas": [],
                "web_steam": None, "web_ig": None, "ig_url": None,
                "web_lo": None, "lo_url": None})
            t["paginas"].append(pagina)
            for clases, fila in RE_FILA.findall(bloque):
                if "precio-oficial" in clases:
                    t["web_steam"] = centimos(fila)
                elif "precio-tienda" in clases:
                    url = re.search(r'href="(https://www\.instant-gaming\.com/[^"?]+)', fila)
                    if url:
                        t["ig_url"], t["web_ig"] = url.group(1), centimos(fila)
                    lo = re.search(r'href="https://go\.loaded\.com/[^"]*?u=([^"&]+)', fila)
                    if lo:
                        t["lo_url"] = urllib.parse.unquote(html.unescape(lo.group(1)))
                        t["web_lo"] = centimos(fila)
    return list(out.values())


def comprobar(lista):
    """Añade a cada tarjeta los precios de hoy y la lista de avisos."""
    steam = precios_steam(lista)
    bloqueado = False
    bloqueado_lo = False
    for t in lista:
        avisos = []
        s = steam.get(str(t["steam"]))
        if isinstance(s, dict):
            t["hoy_steam"] = s["final"]
            if s["desc"] == 0:
                avisos.append("Steam ya no lo tiene rebajado")
            elif t["web_steam"] and s["final"] != t["web_steam"]:
                avisos.append(f"Steam: la web dice {euros(t['web_steam'])} y hoy está a {euros(s['final'])}")
        else:
            avisos.append("Steam no ha dado precio")
        if t["ig_url"] and not bloqueado:
            try:
                r = precio_ig(t["ig_url"])
                if not r:
                    avisos.append("Instant Gaming: no se ha podido leer el precio")
                else:
                    t["hoy_ig"], stock = r
                    if not stock:
                        avisos.append("Instant Gaming: agotado")
                    elif t["web_ig"] and r[0] != t["web_ig"]:
                        avisos.append(f"Instant Gaming: la web dice {euros(t['web_ig'])} y hoy está a {euros(r[0])}")
            except PermissionError as e:
                bloqueado = True
                print(f"Instant Gaming nos ha parado ({e}): no pido más hoy.")
            except Exception as e:  # una ficha caída no para el resto
                avisos.append(f"Instant Gaming: fallo al pedir la ficha ({type(e).__name__})")
            time.sleep(3)
        if t["ig_url"] and bloqueado and "hoy_ig" not in t:
            avisos.append("Instant Gaming: sin comprobar (bloqueo)")
        if t["lo_url"] and not bloqueado_lo:
            try:
                r = precio_loaded(t["lo_url"])
                if not r:
                    avisos.append("Loaded: no se ha podido leer el precio")
                else:
                    t["hoy_lo"], stock = r
                    if not stock:
                        avisos.append("Loaded: agotado")
                    elif t["web_lo"] and r[0] != t["web_lo"]:
                        avisos.append(f"Loaded: la web dice {euros(t['web_lo'])} y hoy está a {euros(r[0])}")
            except PermissionError as e:
                bloqueado_lo = True
                print(f"Loaded nos ha parado ({e}): no pido más hoy.")
            except Exception as e:
                avisos.append(f"Loaded: fallo al pedir la ficha ({type(e).__name__})")
            time.sleep(3)
        if t["lo_url"] and bloqueado_lo and "hoy_lo" not in t:
            avisos.append("Loaded: sin comprobar (bloqueo)")
        t["avisos"] = avisos
    return lista


def main():
    ahora = dt.datetime.now(MADRID)
    lista = tarjetas(ahora)
    print(f"Ofertas vivas: {len(lista)}")
    if "--sin-red" in sys.argv:
        for t in lista:
            print(t["juego"], t["web_steam"], t["web_ig"], t["paginas"])
        return
    comprobar(lista)
    cambios = [t for t in lista if t["avisos"]]
    with open(SALIDA, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"comprobado": ahora.isoformat(timespec="minutes"), "ofertas": len(lista),
                   "con_avisos": len(cambios), "detalle": lista}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    lineas = [f"## Precios de las ofertas ({ahora:%d/%m/%Y %H:%M})", "",
              f"- Ofertas vivas: {len(lista)}", f"- Con algo que mirar: {len(cambios)}", ""]
    lineas += [f"- **{t['juego']}**: {'; '.join(t['avisos'])}" for t in cambios]
    texto = "\n".join(lineas)
    print(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto + "\n")


if __name__ == "__main__":
    main()
