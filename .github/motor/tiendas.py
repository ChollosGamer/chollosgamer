"""De dónde saca precios el motor. Solo fuentes que lo permiten; si una falla o nos frena, se deja.

- Steam: precios (appdetails) y fecha de fin de la oferta + reseñas (IStoreBrowseService/GetItems).
- Instant Gaming: la ficha del juego, despacio (3 s entre peticiones).
- Eneba: su catálogo CSV para afiliados (todas las claves, en euros y con stock). Precio sin la comisión de pago.
- Loaded: catálogo oficial de afiliados en Impact. Su web bloquea a los programas, así que solo se
  usa si están los secretos IMPACT_SID e IMPACT_TOKEN.
"""
import base64
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "precios"))
from precios import IGR, MADRID, UA, pedir, precios_steam, tienda_ig  # noqa: E402,F401

LOADED_CATALOGO = "12163"
LOADED_ENLACE = "https://go.loaded.com/c/8430825/1566025/18216?partnerpropertyid=9300925&u="


# ---------------------------------------------------------------- Steam
def detalles_steam(ids):
    """{appid: {"fin": datetime|None, "final", "desc", "resenas", "positivas"}}"""
    out = {}
    for i in range(0, len(ids), 50):
        entrada = {"ids": [{"appid": int(a)} for a in ids[i:i + 50]],
                   "context": {"country_code": "ES", "language": "spanish"},
                   "data_request": {"include_reviews": True, "include_best_purchase_option": True}}
        url = ("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json="
               + urllib.parse.quote(json.dumps(entrada)))
        try:
            _, txt = pedir(url)
            articulos = json.loads(txt)["response"].get("store_items", [])
        except Exception as e:  # sin fechas no se añaden juegos nuevos; lo demás sigue
            print("Steam (fechas y reseñas):", e, file=sys.stderr)
            continue
        for x in articulos:
            out[str(x.get("appid"))] = leer_articulo(x)
        time.sleep(2)
    return out


def leer_articulo(x):
    op = x.get("best_purchase_option") or {}
    r = (x.get("reviews") or {}).get("summary_filtered") or {}
    fechas = [d["discount_end_date"] for d in op.get("active_discounts") or [] if d.get("discount_end_date")]
    return {"fin": dt.datetime.fromtimestamp(min(fechas), MADRID) if fechas else None,
            "final": int(op["final_price_in_cents"]) if op.get("final_price_in_cents") else None,
            "desc": op.get("discount_pct") or 0,
            "resenas": r.get("review_count") or 0, "positivas": r.get("percent_positive") or 0}


# ---------------------------------------------------------------- Instant Gaming
def detalle_ig(url):
    """La nota de la 2.ª fila, sacada de la propia URL de la ficha."""
    plataforma = tienda_ig(url)
    texto = "Clave de Steam" if plataforma == "Steam" else f"Clave de <strong>{plataforma}</strong> (no de Steam)"
    if "europe-us-canada" in url:
        texto += ", Europa, EE. UU. y Canadá"
    elif re.search(r"-europe/?$", url):
        texto += ", Europa"
    return texto + "."


def leer_ig(txt):
    """(céntimos de euro, hay stock) o None.

    A GitHub (EE. UU.) la ficha le da el precio en dólares en content; el de euros va en data-price-eur.
    Solo se usa ese: si algún día falta, no hay precio.
    """
    m = re.search(r'<meta itemprop="price"[^>]*\bdata-price-eur="(\d+(?:\.\d+)?)"', txt)
    if not m:
        if "challenge-platform" in txt or "cf-chl" in txt or "Just a moment" in txt:
            raise PermissionError("control")
        return None
    s = re.search(r'<meta itemprop="availability" content="[^"]*/(\w+)"', txt)
    return int(round(float(m.group(1)) * 100)), bool(s) and s.group(1) == "InStock"


class InstantGaming:
    nombre = "Instant Gaming"

    def __init__(self, urls):
        self.urls, self.parado, self.memoria = urls, False, {}

    def oferta(self, appid):
        """Oferta de hoy o None si no se ha podido leer."""
        url = self.urls.get(appid)
        if not url or self.parado:
            return None
        if appid not in self.memoria:
            r = None
            try:
                r = leer_ig(pedir(url)[1])
            except (PermissionError, urllib.error.HTTPError) as e:
                if isinstance(e, PermissionError) or e.code in (403, 429, 503):
                    self.parado = True
                    print(f"Instant Gaming nos ha frenado ({e}): no pido más hoy.", file=sys.stderr)
            except Exception as e:
                print(f"Instant Gaming {appid}: {e}", file=sys.stderr)
            time.sleep(3)
            self.memoria[appid] = r and {"tienda": self.nombre, "precio": r[0], "stock": r[1], "url": url,
                                         "afiliado": url + IGR, "detalle": detalle_ig(url)}
        return self.memoria[appid]


# ---------------------------------------------------------------- Loaded (catálogo de Impact)
def limpio(t):
    t = unicodedata.normalize("NFKD", t.replace("™", "").replace("®", "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t.replace("'", "")).split())


def url_loaded(u):
    """La URL real de loaded.com, venga directa o dentro de un enlace de Impact. Sin parámetros ni idioma (/es_es/)."""
    p = urllib.parse.urlparse(u or "")
    if not p.netloc.endswith("loaded.com") or p.netloc.startswith("go."):
        dentro = urllib.parse.parse_qs(p.query).get("u")
        if not dentro:
            return None
        p = urllib.parse.urlparse(dentro[0])
        if not p.netloc.endswith("loaded.com"):
            return None
    return "https://www.loaded.com" + re.sub(r"^/[a-z]{2}_[a-z]{2}(?=/)", "", p.path.rstrip("/"))


# Cómo acaba la dirección de una clave de Steam que vale en España: sin región, Europa o todo el mundo.
LOADED_REGIONES = {"-pc-steam": "Clave de Steam.", "-pc-steam-eu": "Clave de Steam, Europa.",
                   "-pc-steam-ww": "Clave de Steam, válida en todo el mundo."}


# A veces la dirección es la del juego pero lo que se vende es un trozo (el episodio 1, un pase, monedas…).
LOADED_TROZOS = ("episode", "chapter", "season pass", "dlc", "expansion", "upgrade", "soundtrack", "artbook",
                 "coins", "points", "credits")
LOADED_OTRA_COSA = {"https://www.loaded.com/resident-evil-revelations-2-pc-steam-ww"}  # es solo el episodio 1


def es_trozo(o, juego):
    """Verdadero si el producto de Loaded no es el juego entero."""
    suyo, pedido = f" {limpio(o.get('articulo', ''))} ", f" {limpio(juego)} "
    return o["url"] in LOADED_OTRA_COSA or any(f" {t} " in suyo and f" {t} " not in pedido for t in LOADED_TROZOS)


def leer_articulo_loaded(x):
    """Un producto del catálogo, o None si no es una clave de Steam para PC, en euros y válida en España."""
    url = url_loaded(x.get("Url"))
    region = re.search(r"-pc-steam(?:-eu|-ww)?$", url or "")
    if not region or x.get("Currency") != "EUR":
        return None
    try:
        precio = int(round(float(x["CurrentPrice"]) * 100))
    except (KeyError, TypeError, ValueError):
        return None
    if precio <= 0:
        return None
    return {"tienda": "Loaded", "precio": precio, "stock": x.get("StockAvailability") == "InStock", "url": url,
            "afiliado": LOADED_ENLACE + urllib.parse.quote(url, safe=""), "detalle": LOADED_REGIONES[region.group()],
            "articulo": x.get("Name") or ""}


class Loaded:
    nombre = "Loaded"

    def __init__(self, urls, nombres):
        """urls: {appid: URL ya comprobada a mano}; nombres: {appid: nombre} para el resto."""
        self.urls, self.nombres, self.catalogo, self.trozos = urls, nombres, {}, set()
        sid, token = os.environ.get("IMPACT_SID"), os.environ.get("IMPACT_TOKEN")
        self.activa = bool(sid and token)
        if self.activa:
            try:
                self.catalogo = {o["url"]: o for o in self._bajar(sid, token)}
            except Exception as e:
                print("Loaded (Impact):", type(e).__name__, getattr(e, "code", ""), file=sys.stderr)
            suyas = [f"{nombres[a]} {o['precio'] / 100:.2f} ({o['url'].rsplit('/', 1)[-1]})"
                     for a in nombres if (o := self.oferta(a))]
            print(f"Loaded: {len(self.catalogo)} claves de Steam en el catálogo, {len(suyas)} de {len(nombres)} juegos:")
            print("; ".join(suyas))
            if self.trozos:
                print("Loaded, descartados por no ser el juego entero:", "; ".join(sorted(self.trozos)))

    @staticmethod
    def _bajar(sid, token):
        cab = {"Authorization": "Basic " + base64.b64encode(f"{sid}:{token}".encode()).decode(),
               "Accept": "application/json", "User-Agent": UA}
        ruta = f"/Mediapartners/{sid}/Catalogs/{LOADED_CATALOGO}/Items?PageSize=1000"
        for _ in range(60):
            with urllib.request.urlopen(urllib.request.Request("https://api.impact.com" + ruta, headers=cab), timeout=60) as r:
                d = json.load(r)
            for x in d.get("Items") or []:
                o = leer_articulo_loaded(x)
                if o:
                    yield o
            ruta = d.get("@nextpageuri")
            if not ruta or not ruta.startswith("/"):
                return
            time.sleep(1)

    def oferta(self, appid):
        """Solo por URL ya comprobada o por nombre idéntico: si hay duda, no hay oferta."""
        if self.urls.get(appid) in self.catalogo:
            return self.catalogo[self.urls[appid]]
        nombre = self.nombres.get(appid, "")
        # «Marvel's» es marvel-s en sus direcciones casi siempre, y marvels en alguna.
        slugs = {limpio(n).replace(" ", "-") for n in (nombre, re.sub("['’]", " ", nombre))} - {""}
        ofertas = [self.catalogo.get(f"https://www.loaded.com/{s}{r}") for s in slugs for r in LOADED_REGIONES]
        enteros = []
        for o in ofertas:
            if o and es_trozo(o, nombre):
                self.trozos.add(f"{nombre} ({o.get('articulo') or o['url'].rsplit('/', 1)[-1]})")
            elif o and o["stock"]:
                enteros.append(o)
        return min(enteros, key=lambda o: o["precio"], default=None)


# ---------------------------------------------------------------- Eneba (catálogo CSV de afiliados)
ENEBA_CSV = "https://www.eneba.com/rss/products.csv?version=3&af_id=chollosgamer"
ENEBA_REGIONES = {"global": "GLOBAL", "europe": "EUROPE", "emea": "EMEA"}  # las que se activan en España


def nombre_eneba(titulo, region):
    """«Dredge (PC) Steam Key EUROPE» -> «dredge». None si no es la clave de Steam de la edición normal."""
    cola = r"\s+(?:\(PC\)\s+)?Steam\s+(?:Key\s+(?:\(PC\)\s+)?|\(PC\)\s+Key\s+)" + ENEBA_REGIONES.get(region, "$.") + r"$"
    m = re.search(cola, titulo)
    return limpio(titulo[:m.start()]) if m else None


class Eneba:
    nombre = "Eneba"

    def __init__(self, nombres, abrir=None):
        """nombres: {appid: nombre}. Solo vale el nombre idéntico: ni DLC, ni ediciones, ni otras regiones."""
        self.ofertas, self.leida = {}, False
        buscados = {}
        for a, n in nombres.items():
            buscados.setdefault(limpio(n), []).append(a)
        try:
            with (abrir or self._abrir)() as f:
                for x in csv.DictReader(f, skipinitialspace=True):
                    self._mirar(x, buscados)
            self.leida = bool(self.ofertas)
        except Exception as e:  # un catálogo a medias no sirve para decir cuál es la más barata
            print("Eneba:", type(e).__name__, e, file=sys.stderr)
            self.ofertas = {}
        print(f"Eneba: {len(self.ofertas)} de {len(nombres)} juegos con clave de Steam para España")

    @staticmethod
    def _abrir():
        r = urllib.request.urlopen(urllib.request.Request(ENEBA_CSV, headers={"User-Agent": UA}), timeout=120)
        return io.TextIOWrapper(r, encoding="utf-8", newline="")

    def _mirar(self, x, buscados):
        n = nombre_eneba(x["title"], x["region"])
        if n not in buscados or x["availability"] != "in stock":
            return
        m = re.fullmatch(r"(\d+)\.(\d\d) EUR", x["price"])
        url = x["link"].split("?")[0]
        if not m or int(m.group(1) + m.group(2)) == 0 or not url.startswith("https://www.eneba.com/"):
            return
        o = {"tienda": self.nombre, "precio": int(m.group(1) + m.group(2)), "url": url,
             "afiliado": url + "?af_id=chollosgamer", "region": "Global" if x["region"] == "global" else "Europa"}
        for a in buscados[n]:
            if a not in self.ofertas or o["precio"] < self.ofertas[a]["precio"]:
                self.ofertas[a] = o

    def oferta(self, appid):
        return self.ofertas.get(appid)
