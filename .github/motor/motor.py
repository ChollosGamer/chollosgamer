#!/usr/bin/env python3
"""Motor de ofertas de ChollosGamer. Prepara los cambios de precios; publicar lo decide Alex con el PR.

Qué hace en la portada, /pc/ y /minimos-historicos/ (solo dentro de la sección «ofertas»):
  1. Quita las tarjetas que ya han caducado o cuya rebaja ha terminado en Steam. Ninguna antes de tiempo.
  2. Pone al día los precios de Steam y de la tienda de claves afiliada más barata con stock.
  3. Si quedan menos de MINIMO ofertas vivas en portada o /pc/, añade las mejores (rebaja + popularidad).
  4. Rehace /juegos-multijugador/ y deja un informe para el PR.

Reglas: nunca se inventa un precio. Lo que no se puede leer se queda como estaba y sale en el informe.
En reventa solo se lee Eneba; las demás (G2A, K4G…) se conservan con el día en que se vio su precio.

Uso (desde la raíz):  python3 .github/motor/motor.py [--informe informe.md]
"""
import datetime as dt
import json
import math
import os
import re
import subprocess
import sys

import tarjetas as T
from tiendas import MADRID, Eneba, InstantGaming, Loaded, detalles_steam, precios_steam

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PORTADA, PC, MINIMOS = "index.html", "pc/index.html", "minimos-historicos/index.html"
PAGINAS = [PORTADA, PC, MINIMOS]
MINIMO = 20            # ofertas vivas que queremos como mínimo en portada y /pc/
DESCUENTO = 50         # rebaja mínima en Steam para una oferta nueva
RESENAS, POSITIVAS = 2000, 70
HORAS = 48             # no se añade nada que acabe antes
DIAS_VISTO = 7         # un precio visto hace más días ya no puede llevar el sello
COMISION = (100, 0.15)  # margen de prudencia (el mayor de 1 € o 15 %) al comparar Eneba, que no dice su comisión
DIAS_FECHA = 3         # si la fecha de la página es más vieja, hay PR aunque los cambios sean de céntimos
# Fichas de Instant Gaming, comprobadas, de juegos con oferta que no están en juegos.json ({appid: URL}).
IG_SUELTAS = {"304430": "https://www.instant-gaming.com/es/1920-comprar-inside-pc-mac-juego-steam/"}  # INSIDE


def abrir(ruta):
    with open(os.path.join(RAIZ, ruta), encoding="utf-8", newline="") as f:
        return f.read()


def guardar(ruta, s):
    with open(os.path.join(RAIZ, ruta), "w", encoding="utf-8", newline="") as f:
        f.write(s)


class Informe:
    def __init__(self):
        self.precios, self.quitadas, self.nuevas, self.revisar = {}, {}, {}, {}
        self.pendientes, self.importante = {}, False

    def apuntar(self, donde, clave, texto=""):
        getattr(self, donde).setdefault(clave, texto)

    def sin_leer(self, tienda, juego):
        juegos = self.pendientes.setdefault(tienda, [])
        if juego not in juegos:
            juegos.append(juego)
        self.revisar[tienda] = "sin precio de hoy; se queda el anterior, con su día, en " + ", ".join(juegos) + "."

    def texto(self, ahora, vivas):
        t = [f"## Ofertas del {ahora:%d/%m/%Y} ({ahora:%H:%M})", "",
             "Ofertas vivas: " + ", ".join(f"{p.replace('index.html', '') or 'portada'} {n}" for p, n in vivas.items()) + ".", ""]
        for titulo, d in (("Ofertas nuevas", self.nuevas), ("Precios que cambian", self.precios),
                          ("Ofertas que se quitan", self.quitadas), ("Para mirar a mano", self.revisar)):
            if d:
                t += [f"### {titulo}", ""] + [f"- **{k}**: {v}" for k, v in d.items()] + [""]
        return "\n".join(t)


def mejor_tienda(ofertas):
    """La afiliada más barata con stock; si ninguna tiene stock, la primera leída."""
    leidas = [o for o in ofertas if o]
    con_stock = [o for o in leidas if o["stock"]]
    return min(con_stock, key=lambda o: o["precio"]) if con_stock else (leidas[0] if leidas else None)


def sospechosa(o, referencia):
    """Un precio que cae a menos del 40 % del que teníamos suele ser otra edición o un error de lectura."""
    return bool(o and o["stock"] and referencia and o["precio"] < referencia * 0.4)


def con_comision(precio):
    return precio + max(COMISION[0], precio * COMISION[1])


def eneba_sirve(o, d, steam, vieja):
    """¿Ponemos Eneba en la fila de reventa? Sí si ya estaba, si no hay otro precio fiable o si es claramente más barata."""
    if not o or o["precio"] >= steam or o["precio"] < d["inicial"] * 0.05:
        return False
    if d["reventa_tienda"] == "Eneba" and d["reventa"]:
        return not sospechosa(dict(o, stock=True), d["reventa"])
    return not d["reventa"] or vieja or con_comision(o["precio"]) < d["reventa"]


def antiguo(visto, hoy):
    return bool(visto) and (hoy - dt.date.fromisoformat(visto)).days > DIAS_VISTO


def sellar(tarjeta, hoy, minimos):
    """Sello en la fila más barata. Chollazo: -50 % o más sobre el precio oficial, o página de mínimos."""
    d = T.leer(tarjeta)
    filas = [("precio-oficial", d["steam"])]
    for clase in ("tienda", "reventa"):
        visto = d[clase + "_visto"]
        precio = d["tienda_precio" if clase == "tienda" else "reventa"]
        if precio and clase == "reventa" and not d["reventa_total"] and d["reventa_tienda"] == "Eneba":
            precio = con_comision(precio)
        if precio and not antiguo(visto, hoy):
            filas.append(("precio-" + clase, precio))
    clase, precio = min(filas, key=lambda f: f[1])
    chollazo = minimos or precio * 2 <= d["inicial"]
    return T.poner_sello(tarjeta, clase, "chollazo" if chollazo else "mas-barato")


def retocar(tarjeta, s, fin, tiendas, eneba, visto, hoy, minimos, inf):
    """Tarjeta con los precios de hoy."""
    d = T.leer(tarjeta)
    n, cambios = d["nombre"], []
    if (s["final"], s["inicial"]) != (d["steam"], d["inicial"]):
        cambios.append(f"Steam {T.euros(d['steam'])} → {T.euros(s['final'])} (-{s['desc']} %)")
        inf.importante = True
        if minimos and s["final"] > d["steam"]:
            inf.apuntar("revisar", n + " (mínimos)", "Steam ha subido: puede que ya no sea su mínimo histórico.")
        tarjeta = T.poner_steam(tarjeta, s["inicial"], s["final"], s["desc"])
    if fin and fin != d["caduca"]:
        cambios.append(f"la oferta acaba el {T.fecha_larga(fin)} a las {fin:%H:%M}")
        inf.importante = True
        tarjeta = T.poner_caduca(tarjeta, fin)

    ofertas = [t.oferta(d["appid"]) for t in tiendas]
    actual = next((o for o in ofertas if o and o["tienda"] == d["tienda"]), None)
    o = mejor_tienda(ofertas)
    if not actual and d["tienda_precio"]:
        # No se ha podido leer la tienda que enseñamos: solo se cambia por otra leída que sea más barata.
        if not (o and o["stock"] and o["precio"] < d["tienda_precio"]):
            inf.sin_leer(d["tienda"], n)
            o = None
    elif not o:
        inf.sin_leer(d["tienda"], n)
    if sospechosa(o, d["tienda_precio"]):
        inf.apuntar("revisar", f"{n} ({o['tienda']})", f"sale a {T.euros(o['precio'])}, demasiado barato: no lo he puesto.")
        o = None
    if o:
        nueva = T.poner_tienda(tarjeta, o, s["final"])
        a = T.leer(nueva)
        if (a["tienda"], a["tienda_precio"]) != (d["tienda"], d["tienda_precio"]):
            como = lambda x: f"{x['tienda']} {T.euros(x['tienda_precio']) if x['tienda_precio'] else 'sin oferta mejor que Steam'}"
            cambios.append(f"{como(d)} → {como(a)}")
            p, q = d["tienda_precio"], a["tienda_precio"]
            if not (p and q) or abs(p - q) > max(30, p * 0.03):
                inf.importante = True
        tarjeta = nueva
    # Fila que no se ha podido leer hoy: se dice de qué día es su precio.
    tarjeta = T.fechar_tienda(tarjeta, None if o else d["tienda_visto"] or visto)

    dia = d["reventa_visto"] or visto
    vieja, en = antiguo(dia, hoy), eneba.oferta(d["appid"]) if eneba.leida else None
    if eneba_sirve(en, d, s["final"], vieja) or (eneba.leida and d["reventa_tienda"] == "Eneba" and (
            not en or en["precio"] >= s["final"])):
        tarjeta = T.poner_eneba(tarjeta, en, s["final"])
        p, q = d["reventa"], T.leer(tarjeta)["reventa"]
        if p != q or d["reventa_tienda"] != "Eneba":
            cambios.append(f"reventa {d['reventa_tienda'] or ''} {T.euros(p) if p else 'sin precio'} → "
                           f"Eneba {T.euros(q) if q else 'sin oferta mejor'} (sin comisión)")
            if not (p and q) or abs(p - q) > max(30, p * 0.03):
                inf.importante = True
    else:
        tarjeta = T.ajustar_reventa(tarjeta, s["final"], d["steam"], dia)
        if d["reventa"] and vieja:
            inf.sin_leer("Reventa (más de una semana sin mirar)", n)
    if cambios:
        inf.apuntar("precios", n, "; ".join(cambios))
    return sellar(tarjeta, hoy, minimos)


def quitar(s, trozos):
    """Quita tarjetas con su sangría y su salto de línea."""
    for a, b in sorted(trozos, reverse=True):
        while a and s[a - 1] in " \t":
            a -= 1
        if s[b:b + 1] == "\n":
            b += 1
        s = s[:a] + s[b:]
    return s


def anadir(s, nuevas):
    ts = T.tarjetas(s)
    if ts:
        pos = ts[-1][1]
    else:
        a, b = T.seccion(s)
        marca = re.search(r'<div class="rejilla-ofertas[^"]*">', s[a:b])
        pos = a + marca.end()
    return s[:pos] + "".join("\n        " + n for n in nuevas) + s[pos:]


def ahorro(tarjeta):
    """Céntimos que se ahorran frente a Steam con la opción más barata de la tarjeta."""
    d = T.leer(tarjeta)
    reventa = d["reventa"]
    if reventa and not d["reventa_total"] and d["reventa_tienda"] == "Eneba":
        reventa = con_comision(reventa)
    mejor = min((p for p in (d["tienda_precio"], reventa) if p), default=None)
    return max(d["steam"] - mejor, 0) if mejor and d["steam"] else 0


def ordenar_por_ahorro(s):
    """Las mismas tarjetas, de más a menos ahorro (a igualdad, en el orden en que estaban)."""
    huecos = T.tarjetas(s)
    orden = sorted((s[a:b] for a, b in huecos), key=ahorro, reverse=True)
    partes, pos = [], 0
    for (a, b), t in zip(huecos, orden):
        partes += [s[pos:a], t]
        pos = b
    return "".join(partes) + s[pos:]


def puntos(final, inicial, resenas):
    """Rebaja (0-100) más popularidad: 10 veces más reseñas valen como 20 puntos de rebaja."""
    return 100 - final * 100 / inicial + 20 * math.log10(max(resenas, 1))


def candidatas(juegos, steam, detalles, presentes, ahora):
    """Juegos que cumplen las reglas para entrar, de mejor a peor."""
    out = []
    for j in juegos:
        a = str(j["steam"])
        s, x = steam.get(a), detalles.get(a)
        if a in presentes or not isinstance(s, dict) or not x or not s["final"]:
            continue
        if s["desc"] < DESCUENTO or x["resenas"] < RESENAS or x["positivas"] < POSITIVAS:
            continue
        # Las dos lecturas de Steam tienen que cuadrar y la fecha de fin tiene que venir de Steam.
        if x["final"] != s["final"] or not x["fin"] or x["fin"] < ahora + dt.timedelta(hours=HORAS):
            continue
        out.append((puntos(s["final"], s["inicial"], x["resenas"]), j, s, x))
    return sorted(out, key=lambda c: -c[0])


def imagen(j):
    if os.path.exists(os.path.join(RAIZ, "img", "juegos", "ofertas", f"{j['steam']}.webp")):
        return f"/img/juegos/ofertas/{j['steam']}.webp"
    return f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{j['steam']}/header.jpg"


def urls_loaded(paginas):
    """{appid: URL de Loaded} de las tarjetas ya publicadas (comprobadas a mano)."""
    out = {}
    for s in paginas.values():
        for a, b in T.tarjetas(s):
            d = T.leer(s[a:b])
            if d["tienda"] == "Loaded" and d["tienda_url"]:
                out[d["appid"]] = d["tienda_url"]
    return out


def ejecutar(paginas, juegos, steam, detalles, tiendas, eneba, ahora):
    """Cambia las páginas en memoria. Devuelve (páginas nuevas, informe)."""
    inf, hoy, salida, sin_steam = Informe(), ahora.date(), {}, set()
    for ruta, s in paginas.items():
        minimos, visto = ruta == MINIMOS, T.fecha_pagina(s) or hoy.isoformat()
        fuera, partes, pos = [], [], 0
        for a, b in T.tarjetas(s):
            t = s[a:b]
            d = T.leer(t)
            x, sp = detalles.get(d["appid"], {}), steam.get(d["appid"])
            motivo = None
            if d["caduca"] <= ahora:
                motivo = f"caducó el {T.fecha_larga(d['caduca'])}"
            elif isinstance(sp, dict) and sp["desc"] == 0 and x.get("final") == sp["final"] and not x.get("desc"):
                motivo = "Steam ya ha terminado la rebaja"
            elif not isinstance(sp, dict) or sp["desc"] == 0:
                sin_steam.add(ruta)  # con alguna tarjeta sin mirar, la fecha de la página no avanza
                inf.apuntar("revisar", f"{d['nombre']} (Steam)", "no he podido confirmar su precio de hoy; se queda igual.")
            elif d["steam"] is None or d["inicial"] is None:
                inf.apuntar("revisar", d["nombre"], "no entiendo su tarjeta; no la he tocado.")
            else:
                t = retocar(t, sp, x.get("fin"), tiendas, eneba, visto, hoy, minimos, inf)
            if motivo:
                inf.apuntar("quitadas", d["nombre"], motivo)
                inf.importante = True
            partes += [s[pos:a], t]
            fuera.append(motivo)
            pos = b
        s = "".join(partes) + s[pos:]
        salida[ruta] = quitar(s, [c for c, m in zip(T.tarjetas(s), fuera) if m])

    # Las mismas ofertas nuevas en portada y /pc/, detrás de las que ya estaban.
    faltan = max(MINIMO - len(T.tarjetas(salida[r])) for r in (PORTADA, PC))
    if faltan > 0:
        presentes = {T.appid(salida[r][a:b]) for r in (PORTADA, PC) for a, b in T.tarjetas(salida[r])}
        # De las mejores por Steam se leen las tiendas afiliadas y se ordenan otra vez con el precio más barato.
        finalistas, nuevas = [], []
        for _, j, sp, x in candidatas(juegos, steam, detalles, presentes, ahora)[:faltan * 2 + 5]:
            o = mejor_tienda([t.oferta(str(j["steam"])) for t in tiendas])
            if not o or (o["stock"] and o["precio"] < sp["inicial"] * 0.05):
                continue  # sin tienda afiliada leída (o con un precio imposible) no hay comparación que enseñar
            mejor = min(sp["final"], o["precio"]) if o["stock"] else sp["final"]
            finalistas.append((puntos(mejor, sp["inicial"], x["resenas"]), j, sp, x, o))
        for _, j, sp, x, o in sorted(finalistas, key=lambda c: -c[0])[:faltan]:
            a = str(j["steam"])
            t, en = T.nueva(j, sp, o, x["fin"], imagen(j)), eneba.oferta(a) if eneba.leida else None
            if en and en["precio"] >= sp["inicial"] * 0.05:
                t = T.poner_eneba(t, en, sp["final"])
            nuevas.append(sellar(t, hoy, False))
            inf.apuntar("nuevas", j["nombre"], f"Steam {T.euros(sp['final'])} (-{sp['desc']} %), hasta el "
                        f"{T.fecha_larga(x['fin'])}." + ("" if en else " Falta mirar la reventa."))
            inf.importante = True
        for r in (PORTADA, PC):
            salida[r] = anadir(salida[r], nuevas)
        if len(nuevas) < faltan:
            inf.apuntar("revisar", "Pocas ofertas", f"faltan {faltan - len(nuevas)} para llegar a {MINIMO} y no hay más juegos que cumplan las reglas.")

    # La portada enseña las 10 primeras: delante, las que más ahorran frente a Steam (Alex, 23 dic).
    primeras = lambda s: {T.appid(s[a:b]) for a, b in T.tarjetas(s)[:10]}
    antes = primeras(salida[PORTADA])
    salida[PORTADA] = ordenar_por_ahorro(salida[PORTADA])
    if primeras(salida[PORTADA]) != antes:
        inf.importante = True

    for ruta, s in salida.items():
        if T.tarjetas(s):
            s = salida[ruta] = T.poner_lista(s)
        if s != paginas[ruta] and ruta not in sin_steam:
            antes = T.fecha_pagina(s)
            if antes and (hoy - dt.date.fromisoformat(antes)).days > DIAS_FECHA:
                inf.importante = True
            salida[ruta] = T.poner_fecha_pagina(s, hoy)
    return salida, inf


def main():
    ahora = dt.datetime.now(MADRID)
    juegos = json.loads(abrir(".github/precios/juegos.json"))
    paginas = {r: abrir(r) for r in PAGINAS}
    puestas = [T.leer(s[a:b]) for s in paginas.values() for a, b in T.tarjetas(s)]
    puestas = [d for d in puestas if d["appid"]]

    todos = {str(j["steam"]): j["nombre"] for j in juegos}
    todos.update({d["appid"]: d["nombre"] for d in puestas if d["appid"] not in todos})
    steam = precios_steam([{"steam": a} for a in todos])
    if len(steam) < len(todos) * 0.8:
        sys.exit(f"Steam solo ha contestado por {len(steam)} de {len(todos)} juegos: hoy no se toca nada.")
    detalles = detalles_steam(list(todos))
    print(f"Steam: {len(steam)} precios, {sum(1 for x in detalles.values() if x['fin'])} con fecha de fin")

    ig = dict(IG_SUELTAS)
    ig.update({str(j["steam"]): j["ig"] for j in juegos if j.get("ig")})
    ig.update({d["appid"]: d["tienda_url"] for d in puestas if d["tienda"] == "Instant Gaming" and d["tienda_url"]})
    tiendas = [InstantGaming(ig), Loaded(urls_loaded(paginas), todos)]

    salida, inf = ejecutar(paginas, juegos, steam, detalles, tiendas, Eneba(todos), ahora)
    cambia = [r for r in PAGINAS if salida[r] != paginas[r]]
    for r in cambia:
        guardar(r, salida[r])
    if PC in cambia:
        subprocess.run([sys.executable, ".github/amigos/generar.py"], cwd=RAIZ, check=True)
    texto = inf.texto(ahora, {r: len(T.tarjetas(salida[r])) for r in PAGINAS})
    print(texto)
    if "--informe" in sys.argv:
        with open(sys.argv[sys.argv.index("--informe") + 1], "w", encoding="utf-8") as f:
            f.write(texto + "\n")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"hay_cambios={'true' if cambia and inf.importante else 'false'}\n")


if __name__ == "__main__":
    main()
