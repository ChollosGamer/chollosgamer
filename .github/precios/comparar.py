"""Comparaciones entre juegos para las fichas de /precios/ y /requisitos/, con los datos que ya hay en el repo:
js/lo-mueve-datos.js (requisitos y puntuación de gráficas) y .github/intenciones/etiquetas.txt (géneros).

Regla de la casa: si un juego no tiene el dato, la frase no sale. Ninguna función inventa ni rellena.
Lo usan precios.py (cada día) y .github/seo/fichas_requisitos.py (al añadir juegos o cambiar requisitos)."""
import collections
import functools
import html
import json
import math
import os
import re
import statistics

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# Las gráficas de nuestras comparativas: (nombre que se ve, nombre en lo-mueve-datos.js, página)
GRAFICAS = [
    ("Intel Iris Xe", "Intel Iris Xe", "/requisitos/grafica/intel-iris-xe/"),
    ("GTX 1050 Ti", "GTX 1050 Ti", "/requisitos/grafica/gtx-1050-ti/"),
    ("GTX 1650", "GTX 1650", "/requisitos/grafica/gtx-1650/"),
    ("GTX 1060", "GTX 1060 6 GB", "/requisitos/grafica/gtx-1060/"),
    ("RX 580", "RX 580", "/requisitos/grafica/rx-580/"),
    ("GTX 1660 Super", "GTX 1660 Super / Ti", "/requisitos/grafica/gtx-1660-super/"),
    ("RTX 3050", "RTX 3050", "/requisitos/grafica/rtx-3050/"),
    ("RTX 2060", "RTX 2060", "/requisitos/grafica/rtx-2060/"),
    ("RX 6600", "RX 6600", "/requisitos/grafica/rx-6600/"),
    ("RTX 3060", "RTX 3060", "/requisitos/grafica/rtx-3060/"),
    ("RTX 4060", "RTX 4060", "/requisitos/grafica/rtx-4060/"),
    ("RX 7600", "RX 7600", "/requisitos/comparar/rtx-4060-vs-rx-7600/"),
    ("Arc B580", "Arc B580", "/requisitos/comparar/arc-b580-vs-rtx-4060/"),
    ("RTX 4060 Ti", "RTX 4060 Ti", "/requisitos/grafica/rtx-4060-ti/"),
    ("RTX 5060", "RTX 5060", "/requisitos/comparar/rtx-5060-vs-rtx-4060/"),
    ("RX 6700 XT", "RX 6700 XT", "/requisitos/comparar/rtx-4060-ti-vs-rx-6700-xt/"),
]
NIVELES = ["No llega al mínimo", "Justito, en bajo", "En medio a 1080p", "En alto a 1080p", "En ultra a 1080p", "En ultra, incluso a 1440p"]
VA = ["no llega al mínimo", "va justito, en bajo", "va en medio", "va en alto", "va en ultra", "va en ultra"]  # para frases, a 1080p

GENEROS = {"terror": "de terror", "mundo-abierto": "de mundo abierto", "rol": "de rol", "shooter": "de disparos",
           "estrategia": "de estrategia", "simulacion": "de simulación", "supervivencia": "de supervivencia",
           "carreras": "de coches y carreras", "lucha": "de lucha", "plataformas": "de plataformas", "roguelike": "roguelike",
           "deportes": "de deportes", "gestion": "de gestión", "soulslike": "tipo Souls",
           "aventura": "de aventuras", "indie": "indie", "accion": "de acción", "online": "multijugador online",
           "cooperativo": "cooperativos"}
GENERICOS = ("aventura", "indie", "accion", "online", "cooperativo")  # solo se usan si no hay otro género más concreto
MIN_GRUPO = 20  # con menos juegos, «el 60 % de los de su género» no dice nada


def esc(t):
    return html.escape(str(t), quote=True)


# ---------------------------------------------------------------- datos
@functools.lru_cache(None)
def catalogo():
    """js/lo-mueve-datos.js como diccionario: {"graficas", "procesadores", "ram", "juegos"}."""
    with open(os.path.join(RAIZ, "js", "lo-mueve-datos.js"), encoding="utf-8") as fh:
        t = fh.read()
    t = t[t.index("window.LO_MUEVE = ") + len("window.LO_MUEVE = "):].rstrip().rstrip(";")
    # fuera de las cadenas: comentarios fuera, claves entre comillas y sin comas colgantes
    trozos = re.split(r'("(?:[^"\\]|\\.)*")', t)
    limpio = "\0".join(trozos[0::2])
    limpio = re.sub(r"/\*.*?\*/|//[^\n]*", "", limpio, flags=re.S)
    limpio = re.sub(r"([{,]\s*)([A-Za-z_]\w*)\s*:", r'\1"\2":', limpio)
    limpio = re.sub(r",(\s*[}\]])", r"\1", limpio)
    fuera = limpio.split("\0")
    return json.loads("".join(a + b for a, b in zip(fuera, trozos[1::2] + [""])))


@functools.lru_cache(None)
def juegos():
    return {j["id"]: j for j in catalogo()["juegos"]}


@functools.lru_cache(None)
def puntos():
    return {n: p for grupo in catalogo()["graficas"].values() for n, p in grupo}


@functools.lru_cache(None)
def etiquetas():
    out = {}
    with open(os.path.join(RAIZ, ".github", "intenciones", "etiquetas.txt"), encoding="utf-8") as fh:
        lineas = fh.readlines()
    for linea in lineas:
        if ":" in linea and not linea.startswith("#"):
            k, v = linea.split(":", 1)
            out[k.strip()] = frozenset(v.split())
    return out


@functools.lru_cache(None)
def grupos():
    """{género: ids de los juegos con ese género que tienen requisitos}."""
    out = {}
    for i, ts in etiquetas().items():
        if i in juegos():
            for t in ts:
                out.setdefault(t, set()).add(i)
    return out


def genero(i):
    """El género más concreto del juego (el que comparten menos juegos), o None."""
    ts = [t for t in etiquetas().get(i, ()) if t in GENEROS and len(grupos()[t]) >= MIN_GRUPO]
    return min(ts, key=lambda t: (t in GENERICOS, len(grupos()[t]), t), default=None)


def comprobar():
    """Si los datos de requisitos o las etiquetas no se pueden leer, se sigue sin comparaciones: los precios salen igual."""
    global juegos, etiquetas
    try:
        juegos(), puntos(), grupos()
    except Exception as e:
        print("Comparaciones apagadas:", type(e).__name__, e)
        juegos = etiquetas = dict
        grupos.cache_clear()


# ---------------------------------------------------------------- gráficas
def marca(nombre):
    """NVIDIA, AMD o Intel; vacío en las integradas, que solo valen si el juego las nombra."""
    for grupo, piezas in catalogo()["graficas"].items():
        if any(n == nombre for n, _ in piezas):
            return (re.match("NVIDIA|AMD|Intel", grupo) or [""])[0]
    return ""


def citada(j, nombre):
    """¿El mínimo del juego nombra esta gráfica, o una más floja de su misma marca? La misma regla que citada() en js/lo-mueve.js."""
    return any(n == nombre or (marca(nombre) and marca(nombre) == marca(n) and puntos()[nombre] >= puntos()[n])
               for n in j["min"].get("citaG", ()))


def nivel(j, p, nombre=None):
    """0 no llega … 5 sobrada. La misma cuenta que nivelConocido() en js/lo-mueve.js. Con el nombre de la gráfica, la que el propio
    juego acepta como mínima se queda en «justito» aunque puntúe menos que la otra que cita."""
    if nombre and p < j["min"]["g"] * .9 and citada(j, nombre):
        return 1
    mn = j["min"]["g"]
    rec = j["rec"]["g"] if j.get("rec") else mn * 2
    if p < mn * .9:
        return 0
    if p < mn:  # un poco por debajo del mínimo: justito como mucho, aunque el recomendado sea igual que el mínimo
        return 1
    if rec <= mn:
        return 3 if p < rec * 1.6 else 4 if p < rec * 2.4 else 5
    if p < rec * .95:
        return 1 if (p - mn) / (rec - mn) < .5 else 2
    return 3 if p < rec * 1.5 else 4 if p < rec * 2.3 else 5


def nivel_ficha(j, p, nombre=None):
    """El nombre que usa precios.py. Ya es lo mismo que nivel(): la herramienta y las fichas cuentan igual."""
    return nivel(j, p, nombre)


def se_sabe(j, p=None):
    """Falso si el juego no dice qué gráfica pide como mínimo («nose» en los datos) y la gráfica p no llega a la recomendada.
    Lo mismo que nivelConocido() en js/lo-mueve.js: ahí no se afirma nada."""
    if "g" not in j["min"].get("nose", ""):
        return True
    return bool(p and j.get("rec") and p >= j["rec"]["g"] * .95)


def niveles(j):
    """[(nombre, página, nivel)] de las gráficas de las comparativas, de la más floja a la más potente."""
    return [(n, u, nivel_ficha(j, puntos()[k], k)) for n, k, u in sorted(GRAFICAS, key=lambda g: puntos()[g[1]])]


# ---------------------------------------------------------------- parecidos
def _franquicia(nombre):
    p = re.sub(r"[^a-z0-9 ]", "", nombre.lower().replace("’", "").replace("'", "")).split()
    if p and p[0] in ("the", "a", "tom"):
        p = p[1:]
    return p


def misma_saga(a, b):
    a, b = _franquicia(a), _franquicia(b)
    if not a or not b or a[0] != b[0] or len(a[0]) < 4:
        return False
    if len(a) == 1 or len(b) == 1:
        return True
    return a[1] == b[1] or any(re.fullmatch(r"\d+|[ivx]+", x) for x in (a[1], b[1]))


def minimo(j, cual="min"):
    """La gráfica que pide el juego, para meterla en mitad de una frase."""
    t = j[cual]["txt"][1]
    return t[0].lower() + t[1:] if re.match(r"(Gráfica|Tarjeta|Cualquier|Casi|Con|Sin|Una?|Integrada)\b", t) else t


def parecido(a, b):
    """0 a 1,3: géneros en común (pesan más los raros) y un empujón si son de la misma saga. Compartir solo una etiqueta
    genérica (indie, acción, online…) no los hace parecidos."""
    A, B = etiquetas().get(a, frozenset()), etiquetas().get(b, frozenset())
    saga = misma_saga(juegos()[a]["nombre"], juegos()[b]["nombre"])
    if not saga and len(A & B) < 2 and not (A & B) - set(GENERICOS):
        return 0
    total = len(etiquetas())

    def peso(ts):
        return sum(math.log(total / max(len(grupos().get(t, ())), 1)) for t in ts)
    comun = peso(A & B) / peso(A | B) if A & B else 0
    return comun + (.3 if saga else 0)


@functools.lru_cache(None)
def parecidos(i, n=40, minimo=.4):
    """Ids de los juegos más parecidos, del más al menos parecido. En empate, el que pide un PC más similar."""
    if not etiquetas().get(i):
        return []
    g = juegos()[i]["min"]["g"]
    res = []
    for k in etiquetas():
        if k != i and k in juegos():
            s = parecido(i, k)
            if s >= minimo:
                res.append((-round(s, 3), abs(math.log(juegos()[k]["min"]["g"] / g)), k))
    return [k for _, _, k in sorted(res)[:n]]


_enlaces = collections.Counter()


def elegir(candidatos, n):
    """Los n primeros, pero los dos últimos huecos son para los menos enlazados hasta ahora de los siguientes: así llegan
    enlaces a casi todas las fichas y no siempre a las mismas."""
    sel, resto = candidatos[:n - 2], candidatos[n - 2:n + 18]
    if len(candidatos) > n:
        resto = sorted(resto, key=lambda k: (_enlaces[k], resto.index(k)))
    sel = sel + resto[:2]
    _enlaces.update(sel)
    return sel


def en_comun(i, otros):
    """«rol y mundo abierto»: los géneros del juego que comparten TODOS los de la lista (los más concretos, 2 como mucho)."""
    ts = etiquetas().get(i, frozenset())
    for o in otros:
        ts = ts & etiquetas().get(o, frozenset())
    ts = sorted((t for t in ts if t in GENEROS), key=lambda t: (t in GENERICOS, len(grupos()[t]), t))[:2]
    return " y ".join(re.sub(r"^de ", "", GENEROS[t]) for t in ts).replace(" y indie", " e indie")


def frente(j, o):
    """Lo que pide el juego «o» frente a «j», por la gráfica mínima y la recomendada."""
    def medida(x):
        return math.sqrt(x["min"]["g"] * (x["rec"]["g"] if x.get("rec") else x["min"]["g"] * 2))
    r = medida(o) / medida(j)
    return "Pide menos" if r <= .8 else "Pide más" if r >= 1.25 else "Pide parecido"


# ---------------------------------------------------------------- frases de requisitos
def gb(n):
    return f"{round(n * 1024)} MB" if n < 1 else f"{n:g} GB".replace(".", ",")


def por_encima(i, valor, ids=None):
    """(cuántos quedan por debajo, cuántos por encima, total) sin contar el propio juego."""
    v = valor(juegos()[i])
    otros = [x for x in (valor(juegos()[k]) for k in (ids or juegos()) if k != i) if x]
    return sum(x < v for x in otros), sum(x > v for x in otros), len(otros)


def frases_requisitos(i, anos=None):
    """Lo que tiene de particular lo que pide este juego. Solo las frases que digan algo. anos: {id: año de salida en PC}."""
    j, out, total = juegos()[i], [], len(juegos())
    if not se_sabe(j):
        out.append("<strong>No publica qué gráfica necesita</strong> como mínimo, así que no lo comparamos con los demás juegos.")
        if j["min"]["ram"] >= 12:
            out.append(f"Ojo a la memoria: pide {gb(j['min']['ram'])} de RAM como mínimo.")
        return out
    menos, mas, n = por_encima(i, lambda x: x["min"]["g"])
    pct = round(menos * 100 / n)
    if mas == 0:
        out.append(f"<strong>Es el que más gráfica pide</strong> de los {total} juegos de nuestras fichas, contando solo el mínimo.")
    elif pct >= 90:
        out.append(f"<strong>Es de los más exigentes:</strong> solo {mas} de los {total} juegos de nuestras fichas piden una gráfica mínima más potente.")
    elif pct >= 60:
        out.append(f"<strong>Pide más que la mayoría:</strong> su gráfica mínima supera a la del {pct} % de los {total} juegos de nuestras fichas.")
    elif pct >= 35:
        out.append(f"<strong>Está en la media:</strong> {menos} de los {total} juegos de nuestras fichas se conforman con una gráfica más floja y {mas} la piden mejor.")
    else:
        out.append(f"<strong>Es de los ligeros:</strong> {mas} de los {total} juegos de nuestras fichas piden una gráfica mínima más potente.")

    t = genero(i)
    if t:
        me, ma, m = por_encima(i, lambda x: x["min"]["g"], grupos()[t])
        de, p = GENEROS[t], me * 100 / m
        if ma == 0 and me:
            out.append(f"Entre los {m + 1} juegos {de}, ninguno pide más gráfica.")
        elif ma <= 10 and p >= 60:
            out.append(f"Entre los {m + 1} juegos {de}, solo {ma} {'pide' if ma == 1 else 'piden'} más gráfica.")
        elif abs(p - pct) >= 15:  # en su género destaca de otra manera que en el conjunto
            out.append(f"Para ser {'un juego ' + de if de.startswith('de ') or de.startswith('tipo') else 'un ' + de.rstrip('s')}, pide "
                       + (f"bastante: supera al {round(p)} % de los de su género." if p > pct else f"poco: solo supera al {round(p)} % de los de su género."))

    ano = (anos or {}).get(i)
    quinta = {k for k, a in (anos or {}).items() if a == ano} if ano else ()
    if len(quinta) >= MIN_GRUPO:
        me, ma, m = por_encima(i, lambda x: x["min"]["g"], quinta)
        p = me * 100 / m
        if ma <= 10 and p >= 60:
            out.append(f"De los {m + 1} juegos de {ano} que tenemos, {f'solo {ma} ' + ('pide' if ma == 1 else 'piden') if ma else 'ninguno pide'} más gráfica.")
        elif p - pct >= 15:
            out.append(f"Para ser de {ano}, pide bastante: supera a {me} de los otros {m} juegos de ese año que tenemos.")
        elif pct - p >= 15 and ma > me:
            out.append(f"Para ser de {ano}, pide poco: {ma} de los otros {m} juegos de ese año que tenemos necesitan más gráfica.")

    ratio = j["rec"]["g"] / j["min"]["g"] if j.get("rec") else None
    if ratio and j["rec"]["g"] >= 45:  # entre gráficas muy flojas el salto no se nota
        if ratio >= 2.5:
            veces = "más de 5" if ratio > 5 else "unas " + f"{ratio:.1f}".rstrip("0").rstrip(".").replace(".", ",")
            out.append(f"Del mínimo al recomendado hay un salto grande: la gráfica recomendada rinde {veces} veces lo que la mínima.")
        elif ratio <= 1.25:
            out.append("El mínimo y el recomendado piden casi la misma gráfica: si llegas a uno, casi llegas al otro.")

    mc, _, nc = por_encima(i, lambda x: x["min"]["c"])
    pc = round(mc * 100 / nc)
    if "c" in j["min"].get("nose", ""):
        pass  # sin procesador publicado no hay nada que comparar
    elif pc - pct >= 25:
        out.append(f"Aprieta más al procesador que a la gráfica: pide más procesador que el {pc} % de los juegos, pero más gráfica que solo el {pct} %.")
    elif pct - pc >= 25:
        out.append(f"Aprieta más a la gráfica que al procesador: pide más gráfica que el {pct} % de los juegos, pero más procesador que solo el {pc} %.")

    ram = j["min"]["ram"]
    if ram >= 12:
        k = sum(x["min"]["ram"] >= ram for x in juegos().values()) - 1
        out.append(f"Ojo a la memoria: pide {gb(ram)} de RAM como mínimo, y solo otros {k} juegos piden eso o más.")
    elif j.get("rec") and j["rec"]["ram"] >= max(16, ram * 2):
        out.append(f"Arranca con {gb(ram)} de RAM, pero recomienda {gb(j['rec']['ram'])}.")

    if t and j.get("disco"):
        tipico = statistics.median(juegos()[k]["disco"] for k in grupos()[t] if k != i and juegos()[k].get("disco"))
        if j["disco"] >= max(tipico * 1.8, 20):
            out.append(f"Ocupa {gb(j['disco'])}; lo normal en los juegos {GENEROS[t]} son {gb(round(tipico))}.")
        elif j["disco"] <= tipico * .5 and tipico >= 8:
            cuanto = "solo " + gb(j["disco"]) if j["disco"] > 1 else "1 GB o menos"  # en los datos, 1 GB puede ser menos
            out.append(f"Ocupa {cuanto}, cuando lo normal en los juegos {GENEROS[t]} son {gb(round(tipico))}.")
    return out


def lista_y(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def integradas(j):
    """Respuesta a «¿funciona en un portátil sin gráfica dedicada?» con las integradas de la herramienta."""
    if not se_sabe(j):
        return "No lo sabemos: el juego no publica qué gráfica necesita como mínimo."
    uhd, iris, amd = (nivel_ficha(j, puntos()[k], k) for k in ("Intel UHD 620 / 630", "Intel Iris Xe", "AMD Radeon 780M"))
    if uhd >= 3:
        return f"Sí: hasta con una Intel UHD 620, de las más flojas, {VA[uhd]} a 1080p."
    if uhd:
        return f"Sí, aunque depende de cuál: con una Intel UHD 620 {VA[uhd]}, y con una Intel Iris Xe {VA[iris]} a 1080p."
    if iris:
        return f"Con una Intel Iris Xe {VA[iris]}, y con una Radeon 780M {VA[amd]}. Una Intel UHD 620 no llega al mínimo."
    if amd:
        return f"Solo con las integradas más potentes: con una Radeon 780M {VA[amd]}. Una Intel Iris Xe no llega al mínimo."
    return "No: ni siquiera la Radeon 780M, de las integradas más potentes, llega al mínimo de gráfica."


def gtx1650(j):
    """Respuesta a «¿va en una GTX 1650?», con lo que pide el juego."""
    if not se_sabe(j, puntos()["GTX 1650"]):
        return "No lo sabemos: el juego no publica qué gráfica necesita como mínimo."
    n, mn = nivel_ficha(j, puntos()["GTX 1650"], "GTX 1650"), minimo(j)
    if not j.get("rec") and n and puntos()["GTX 1650"] >= j["min"]["g"]:
        return (f"Llega al mínimo ({mn}). El juego no publica recomendados; según nuestra estimación, {VA[n]} a 1080p.")
    rec = minimo(j, "rec") if j.get("rec") else None
    if n == 0:
        return f"No llega al mínimo oficial ({mn}). Puede que arranque, pero irá a tirones."
    if puntos()["GTX 1650"] < j["min"]["g"] and citada(j, "GTX 1650"):
        return "Justita: el juego nombra en su mínimo una gráfica igual o más floja de la misma marca. Cuenta con jugar en bajo a 1080p."
    if puntos()["GTX 1650"] < j["min"]["g"]:
        return f"Muy justa: rinde un poco menos que el mínimo oficial ({mn}). Cuenta con jugar en bajo a 1080p."
    if n == 1:
        return f"Justita: llega al mínimo ({mn}), pero queda lejos de lo recomendado{f' ({rec})' if rec else ''}. Podrás jugar en bajo a 1080p."
    if n == 2:
        return f"Sí, en medio a 1080p: supera el mínimo ({mn}) y se acerca a lo recomendado{f' ({rec})' if rec else ''}."
    if n == 3:
        return "Sí, en alto a 1080p: cumple lo recomendado" + (f" ({rec})." if rec else ".")
    return "Sí, de sobra: supera lo recomendado" + (f" ({rec})" if rec else "") + " y aguanta los ajustes en ultra a 1080p."
