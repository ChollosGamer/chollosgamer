#!/usr/bin/env python3
"""Pone en cada guía de errores (/soluciones/) el recuadro de ofertas y los enlaces a los códigos más buscados.

Según la guía enseña saldo de la plataforma (LoL y Valorant, PS5, Switch, Xbox, Battle.net, Roblox) o, en las de PC,
rebajas del día (las pone js/recomendado.js). Se puede ejecutar todas las veces que haga falta: rehace el
recuadro que ya haya. Ejecutarlo después de añadir guías nuevas. Las páginas que solo redirigen a otra guía
(códigos unidos el 24 dic 2026) se dejan como están.
"""
import collections
import glob
import html
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RAIZ, ".github", "precios"))
from tarjetas import TARJETAS, enlace  # noqa: E402

INICIO, FIN = "<!-- recomendado -->", "<!-- /recomendado -->"
CAJA_FINAL = '<aside class="caja-lomueve"'

# (principio del nombre del archivo, tipo). Lo que no case es una guía de PC.
TIPOS = (("vanguard-", "riot"), ("ps5-", "psn"), ("switch-", "eshop"), ("app-xbox-", "xbox"), ("battle-net-", "bnet"),
         ("roblox-", "roblox"))

TEXTOS = {
    "riot": ("Recarga para Valorant y LoL", "Tarjetas de Riot para cargar puntos VP o RP:"),
    "psn": ("Saldo para la PS Store", "Con saldo puedes comprar juegos o pagar PS Plus. Para cuentas de España:"),
    "eshop": ("Saldo para la Nintendo eShop", "Con saldo compras juegos y contenido en la eShop. Para cuentas de España:"),
    "xbox": ("Saldo para Xbox y Microsoft Store", "Con saldo compras juegos y contenido. Para cuentas de España:"),
    "roblox": ("Saldo para Roblox", "Con una tarjeta cargas saldo o compras Robux:"),
    "bnet": ("Saldo para Battle.net", "Con saldo compras juegos y contenido en la tienda de Blizzard:"),
}

NOTA = ('<p class="recomendado-nota">Enlaces de afiliado: si compras, ChollosGamer cobra una comisión de la tienda, '
        'sin coste extra para ti. Eneba es un mercado de reventa: al pagar suma un cargo que no está incluido en el '
        'precio que ves aquí. Revisa la valoración del vendedor.</p>')


def tipo(nombre):
    return next((t for principio, t in TIPOS if nombre.startswith(principio)), "pc")


def recuadro(t):
    if t == "pc":
        lineas = [
            '<aside class="recomendado" data-tipo="pc">',
            '  <p class="recomendado-titulo">Juegos de PC más baratos</p>',
            '  <p>Comparamos precios cada día en Steam y tiendas de claves.</p>',
            '  <ul class="recomendado-rebajas"></ul>',
            '  <p><a href="/#ofertas">Ver las ofertas de la portada</a></p>',
            '</aside>',
        ]
    else:
        titulo, texto = TEXTOS[t]
        lineas = [f'<aside class="recomendado" data-tipo="{t}">',
                  f'  <p class="recomendado-titulo">{titulo}</p>', f'  <p>{texto}</p>', '  <ul>']
        for clave, nombre, producto in TARJETAS[t]:
            lineas.append(f'    <li data-tarjeta="{clave}"><strong>{html.escape(nombre)}</strong> '
                          f'<span class="recomendado-precio"></span> <a class="enlace-afiliado" href="{enlace(producto)}" '
                          f'target="_blank" rel="sponsored nofollow noopener">Ver en Eneba ↗</a> <span class="marca-afiliado">Afiliado</span></li>')
        lineas += ['  </ul>', f'  {NOTA}', '</aside>']
    lineas.append('<script src="/js/recomendado.js" defer></script>')
    return "".join(f"    {l}\n" for l in [INICIO, *lineas, FIN])


# Códigos que más se buscan en Google (Search Console, 24 dic 2026): se enlazan desde las demás guías de su grupo.
CODIGOS = {
    "vanguard-error-van-": ("57", "193", "59", "menos-83", "9101"),
    "ps5-error-": ("ce-100022-5", "ce-108262-9", "su-101193-5", "ce-100096-6", "ce-100095-5", "ce-112987-8"),
    "switch-error-": ("2811-1006", "2002-0001", "2016-0641", "2110-1118", "2160-8006"),
    "roblox-error-": ("279", "277", "267", "403", "280", "524"),
}


def codigos(pagina, nombre):
    """Línea «otros códigos muy buscados» al final de las guías relacionadas (Vanguard, PS5 y Switch)."""
    pagina = re.sub(r"[ \t]*<!-- codigos -->.*?<!-- /codigos -->\n", "", pagina, flags=re.S)
    for principio, lista in CODIGOS.items():
        if nombre.startswith(principio):
            break
    else:
        return pagina
    prefijo = "VAN " if principio.startswith("vanguard") else ""
    enlaces = []
    for c in lista:
        archivo = f"{principio}{c}.html"
        if archivo != nombre:
            if not os.path.exists(os.path.join(RAIZ, "soluciones", archivo)):
                raise ValueError(f"no existe {archivo}")
            texto = prefijo + (c.replace("menos-", "-") if prefijo else c.upper())
            enlaces.append(f'<a href="{archivo}">{texto}</a>')
    bloque = f'      <!-- codigos -->\n      <p class="codigos">Otros códigos muy buscados: {" · ".join(enlaces)}</p>\n      <!-- /codigos -->\n'
    ini = pagina.index('<aside class="relacionados">')
    corte = pagina.rindex("\n", 0, pagina.index("</aside>", ini)) + 1
    return pagina[:corte] + bloque + pagina[corte:]


def poner(pagina, t):
    pagina = re.sub(rf"[ \t]*{INICIO}.*?{FIN}\n", "", pagina, flags=re.S)
    if pagina.count(CAJA_FINAL) != 1:
        raise ValueError("no encuentro la caja final")
    corte = pagina.rindex("\n", 0, pagina.index(CAJA_FINAL)) + 1
    return pagina[:corte] + recuadro(t) + pagina[corte:]


def main():
    cuantas, cambiadas = collections.Counter(), 0
    for ruta in sorted(glob.glob(os.path.join(RAIZ, "soluciones", "*.html"))):
        nombre = os.path.basename(ruta)
        if nombre == "index.html":
            continue
        with open(ruta, encoding="utf-8") as f:
            antes = f.read()
        if 'http-equiv="refresh"' in antes:  # guía unida a otra: solo redirige
            continue
        t = tipo(nombre)
        despues = codigos(poner(antes, t), nombre)
        cuantas[t] += 1
        if despues != antes:
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(despues)
            cambiadas += 1
    print(f"{cambiadas} guías cambiadas de {sum(cuantas.values())}: {dict(cuantas)}")


if __name__ == "__main__":
    main()
