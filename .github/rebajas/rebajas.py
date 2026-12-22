#!/usr/bin/env python3
"""Candidatos de rebajas: qué juegos están hoy rebajados, ordenados por popularidad.

Junta los juegos de .github/rebajas/candidatos.json y de .github/precios/juegos.json y, para los
que tienen al menos un -50 % en Steam, añade: número de reseñas y % de positivas (popularidad y
calidad), precio de Instant Gaming y si baja de lo más barato que hemos apuntado nosotros
(datos/historial.json; solo cubre desde que empezamos a guardarlo, no es el mínimo histórico real).

Uso: python3 .github/rebajas/rebajas.py [--min 50]
No publica nada: solo deja datos/rebajas-candidatos.json para elegir los chollos.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.parse

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "precios"))
import historial  # noqa: E402
from precios import MADRID, RAIZ, euros, pedir, precio_ig, precios_steam  # noqa: E402


def leer(ruta):
    with open(os.path.join(RAIZ, ruta), encoding="utf-8") as f:
        return json.load(f)


def lista_juegos():
    """[{steam, nombre, id, ig}] sin repetidos."""
    juegos = {str(j["steam"]): dict(j) for j in leer(".github/precios/juegos.json")}
    for appid, nombre in leer(".github/rebajas/candidatos.json")["juegos"].items():
        juegos.setdefault(appid, {"steam": int(appid), "nombre": nombre})
    return list(juegos.values())


def resenas(ids):
    """{appid: (total, % positivas)} con la API pública de la tienda, en lotes de 50."""
    out = {}
    for i in range(0, len(ids), 50):
        entrada = {"ids": [{"appid": int(a)} for a in ids[i:i + 50]],
                   "context": {"country_code": "ES", "language": "spanish"},
                   "data_request": {"include_reviews": True}}
        url = ("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json="
               + urllib.parse.quote(json.dumps(entrada)))
        try:
            _, txt = pedir(url)
            for item in json.loads(txt)["response"]["store_items"]:
                r = item.get("reviews", {}).get("summary_filtered")
                if r:
                    out[str(item["appid"])] = (r["review_count"], r["percent_positive"])
        except Exception as e:  # sin reseñas los juegos salen igual, al final de la lista
            print("Reseñas:", e, file=sys.stderr)
        time.sleep(2)
    return out


def minimo_apuntado(hist, tienda, hoy):
    """Precio más bajo (céntimos) guardado antes de hoy. tienda: «steam» o «ig»."""
    precios = [p for f, p in hist.get(tienda, []) if f < hoy and p]
    return min(precios) if precios else None


def main():
    minimo = 50
    if "--min" in sys.argv:
        minimo = int(sys.argv[sys.argv.index("--min") + 1])
    hoy = dt.datetime.now(MADRID).date().isoformat()
    juegos = lista_juegos()
    historico = historial.leer(os.path.join(RAIZ, "datos/historial.json"))
    steam = precios_steam(juegos)

    candidatos, menor, sin_rebaja, sin_precio = [], [], [], []
    for j in juegos:
        appid = str(j["steam"])
        s = steam.get(appid)
        if not isinstance(s, dict):
            sin_precio.append(appid)
            continue
        x = {"appid": appid, "nombre": j["nombre"], "descuento": s["desc"],
             "precio_inicial": s["inicial"] / 100, "precio_final": s["final"] / 100,
             "steam": f"https://store.steampowered.com/app/{appid}/"}
        if s["desc"] >= minimo:
            candidatos.append((x, j, s["final"]))
        elif s["desc"]:
            menor.append(x)
        else:
            sin_rebaja.append(appid)

    bloqueado = False
    notas = resenas([x["appid"] for x, _, _ in candidatos])
    for x, j, final in candidatos:
        x["resenas"], x["positivas"] = notas.get(x["appid"], (0, None))
        hist = historico["juegos"].get(j.get("id"), {})
        antes = minimo_apuntado(hist, "steam", hoy)
        if antes:
            x["minimo_apuntado_antes"] = antes / 100
            x["iguala_o_baja_el_minimo_apuntado"] = final <= antes
        if j.get("ig") and not bloqueado:
            x["ig_url"] = j["ig"]
            try:
                r = precio_ig(j["ig"])
                if r:
                    x["ig_precio"], x["ig_en_stock"] = r[0] / 100, r[1]
            except PermissionError as e:
                bloqueado = True
                print(f"Instant Gaming nos ha parado ({e}): no pido más.", file=sys.stderr)
            except Exception as e:
                print("Instant Gaming", x["nombre"], e, file=sys.stderr)
            time.sleep(3)

    buenos = sorted((c[0] for c in candidatos), key=lambda x: (-x["resenas"], -x["descuento"]))
    menor.sort(key=lambda x: (-x["descuento"], x["precio_final"]))
    informe = {
        "actualizado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "minimo_descuento": minimo,
        "orden": "popularidad (número de reseñas en Steam)",
        "candidatos": buenos,
        "con_rebaja_menor": menor,
        "sin_rebaja": sin_rebaja,
        "sin_precio_o_error": sin_precio,
    }
    os.makedirs(os.path.join(RAIZ, "datos"), exist_ok=True)
    with open(os.path.join(RAIZ, "datos/rebajas-candidatos.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(informe, f, ensure_ascii=False, indent=1)

    lineas = [f"## Candidatos de rebajas: {len(buenos)} juegos con -{minimo} % o más", "",
              "| Juego | Steam | Instant Gaming | Reseñas | Positivas |", "|---|---|---|---|---|"]
    for x in buenos[:30]:
        ig = "-"
        if "ig_precio" in x:
            ig = euros(x["ig_precio"] * 100) if x["ig_en_stock"] else "agotado"
        lineas.append(f"| {x['nombre']} | {euros(x['precio_final'] * 100)} (-{x['descuento']} %) | {ig} "
                      f"| {x['resenas']} | {'-' if x['positivas'] is None else str(x['positivas']) + ' %'} |")
    texto = "\n".join(lineas)
    print(texto)
    print(f"\n{len(menor)} con rebaja menor, {len(sin_rebaja)} sin rebaja, {len(sin_precio)} sin precio/error.")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto + "\n")


if __name__ == "__main__":
    main()
