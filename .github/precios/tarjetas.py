#!/usr/bin/env python3
"""Precios de las tarjetas de saldo que salen en las guías de errores (/soluciones/).

Lee el catálogo de afiliados de Eneba y escribe datos/tarjetas.json con el precio de hoy de cada tarjeta
en stock. Si el catálogo no se puede leer, deja el archivo como estaba (la web deja de enseñar precios
a los 3 días). Los enlaces de las guías los monta .github/soluciones/recomendado.py con la misma lista.
"""
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.request
from zoneinfo import ZoneInfo

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CATALOGO = "https://www.eneba.com/rss/products.csv?version=3&af_id=chollosgamer"
TIENDA = "https://www.eneba.com/"

# tipo de guía -> [(clave, nombre que se ve, dirección del producto en Eneba)]. Todas valen para España.
TARJETAS = {
    "riot": [
        ("valorant-10", "Valorant: tarjeta de 10 €", "riot-games-valorant-gift-card-10-eur-europe"),
        ("valorant-20", "Valorant: tarjeta de 20 €", "riot-games-valorant-gift-card-20-eur-europe"),
        ("lol-10", "LoL (EU West): tarjeta de 10 €",
         "riot-games-league-of-legends-gift-card-10eur-riot-key-eu-west-server-only"),
        ("lol-20", "LoL (EU West): tarjeta de 20 €",
         "riot-games-league-of-legends-gift-card-20eur-riot-key-eu-west-server-only"),
    ],
    "psn": [
        ("psn-10", "Saldo PSN de 10 €", "psn-playstation-network-card-10-eur-es-psn-key-spain"),
        ("psn-20", "Saldo PSN de 20 €", "psn-playstation-network-card-20-eur-es-psn-key-spain"),
        ("psn-50", "Saldo PSN de 50 €", "psn-playstation-network-card-50-eur-es-psn-key-spain"),
    ],
    "eshop": [
        ("eshop-15", "Saldo eShop de 15 €", "nintendo-nintendo-eshop-card-15-eur-key-spain"),
        ("eshop-25", "Saldo eShop de 25 €", "nintendo-nintendo-eshop-card-25-eur-key-spain"),
        ("eshop-50", "Saldo eShop de 50 €", "nintendo-nintendo-eshop-card-50-eur-key-spain"),
    ],
    "xbox": [
        ("xbox-10", "Saldo Xbox de 10 €", "xbox-xbox-live-gift-card-10-eur-xbox-live-key-spain"),
        ("xbox-25", "Saldo Xbox de 25 €", "xbox-xbox-live-gift-card-25-eur-xbox-live-key-spain"),
        ("xbox-50", "Saldo Xbox de 50 €", "xbox-xbox-live-gift-card-50-eur-xbox-live-key-spain"),
    ],
    "roblox": [
        ("roblox-10", "Tarjeta Roblox de 10 €", "roblox-roblox-card-10-eur-roblox-key-spain"),
        ("roblox-20", "Tarjeta Roblox de 20 €", "roblox-roblox-card-20-eur-robux-key-europe"),
        ("robux-800", "800 Robux", "roblox-roblox-800-robux-key-europe"),
    ],
    "bnet": [
        ("bnet-20", "Saldo Battle.net de 20 €", "blizzard-battle-net-gift-card-20-eur-battle-net-key-europe"),
        ("bnet-50", "Saldo Battle.net de 50 €", "blizzard-battle-net-gift-card-50-eur-battle-net-key-europe"),
    ],
}


def enlace(producto):
    return f"{TIENDA}{producto}?af_id=chollosgamer"


def leer(lineas, claves):
    """{clave: céntimos} de las tarjetas que el catálogo da en stock. claves: {producto: clave}."""
    precios = {}
    for x in csv.DictReader(lineas, skipinitialspace=True):
        url = x["link"].split("?")[0]
        clave = claves.get(url[len(TIENDA):]) if url.startswith(TIENDA) else None
        m = re.fullmatch(r"(\d+)\.(\d\d) EUR", x["price"])
        if clave and m and x["availability"] == "in stock":
            precio = int(m.group(1) + m.group(2))
            if precio:
                precios[clave] = min(precio, precios.get(clave, precio))
    return precios


def main():
    claves = {p: c for lista in TARJETAS.values() for c, _, p in lista}
    pedido = urllib.request.Request(CATALOGO, headers={"User-Agent": "Mozilla/5.0 (ChollosGamer)"})
    try:
        with urllib.request.urlopen(pedido, timeout=120) as r:
            precios = leer(io.TextIOWrapper(r, encoding="utf-8", newline=""), claves)
    except Exception as e:  # sin catálogo no se toca nada
        print("Tarjetas: no se ha podido leer el catálogo de Eneba:", type(e).__name__, e, file=sys.stderr)
        return
    faltan = sorted(set(claves.values()) - set(precios))
    print(f"Tarjetas: {len(precios)} de {len(claves)} con precio" + (f"; sin precio: {', '.join(faltan)}" if faltan else ""))
    if not precios:
        return
    datos = {"actualizado": dt.datetime.now(ZoneInfo("Europe/Madrid")).strftime("%Y-%m-%dT%H:%M"),
             "precios": dict(sorted(precios.items()))}
    with open(os.path.join(RAIZ, "datos", "tarjetas.json"), "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    main()
