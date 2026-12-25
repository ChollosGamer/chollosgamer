"""Pruebas sin red de las listas de /juegos/ y de etiquetas.txt. Uso: python3 .github/intenciones/test_listas.py
Escriben en una carpeta temporal: no tocan las páginas del repo."""
import contextlib
import copy
import io
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generar as G  # noqa: E402

REPO = G.RAIZ
SIN_REBAJAS = ("rebajados-hoy", "steam-ofertas-del-75", "steam-mas-baratos-que-instant-gaming")


def leer(*ruta):
    with open(os.path.join(*ruta), encoding="utf-8") as fh:
        return fh.read()


def precios(rebajados=20, n=60, ig=True):
    """Precios inventados para los n primeros juegos: los «rebajados» primeros, al 80 % en Steam y más baratos que la clave."""
    out = {}
    for k, j in enumerate(G.juegos[:n]):
        inicial = 2000 + 10 * k
        final = inicial // 5 if k < rebajados else inicial
        out[j["id"]] = {"steam": {"final": final, "inicial": inicial, "desc": 80 if k < rebajados else 0, "fecha": G.HOY}}
        if ig:
            out[j["id"]]["ig"] = {"precio": inicial // 2, "stock": True, "fecha": G.HOY}
    return out


class Listas(unittest.TestCase):
    def setUp(self):
        self.antes = G.RAIZ, G.LISTA, G.datos, G.P.proximas_rebajas
        self.tmp = tempfile.TemporaryDirectory()
        G.RAIZ = self.tmp.name
        G.P.proximas_rebajas = lambda hoy: ("Rebajas de Primavera de Steam", "2027-03-18", False, "2027-03-25")
        self.ids = [j["id"] for j in G.juegos[:60]]
        for i in [""] + self.ids:
            os.makedirs(os.path.join(G.RAIZ, "precios", i), exist_ok=True)
            with open(os.path.join(G.RAIZ, "precios", i, "index.html"), "w", encoding="utf-8") as fh:
                fh.write("<main></main>")
        with open(os.path.join(G.RAIZ, "sitemap.xml"), "w", encoding="utf-8") as fh:
            fh.write("<urlset>\n</urlset>")

    def tearDown(self):
        G.RAIZ, G.LISTA, G.datos, G.P.proximas_rebajas = self.antes
        self.tmp.cleanup()

    def generar(self, juegos):
        G.datos = dict(copy.copy(self.antes[2]), juegos=juegos)
        G.LISTA = G.con_precio(G.datos)
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(io.StringIO()):
            G.main()
        return salida.getvalue()

    def lista(self, slug):
        return leer(G.RAIZ, "juegos", slug, "index.html")

    def carpetas(self):
        return {d for d in os.listdir(os.path.join(G.RAIZ, "juegos")) if d != "index.html"}

    def coherente(self):
        """Ningún enlace a una lista que no existe, y el sitemap tiene exactamente las listas que hay."""
        hay = self.carpetas()
        for d, _, fs in os.walk(G.RAIZ):
            for f in fs:
                if f.endswith(".html"):
                    for s in re.findall(r'href="/juegos/([^/"]+)/"', leer(d, f)):
                        self.assertIn(s, hay, os.path.join(d, f))
        mapa = re.findall(r"/juegos/([^<]*)</loc>", leer(G.RAIZ, "sitemap.xml"))
        self.assertEqual(sorted(mapa), sorted([""] + [s + "/" for s in hay]))

    def test_sin_ninguna_rebaja_conservan_su_direccion(self):
        self.generar(precios())
        antes = self.carpetas()
        for s in SIN_REBAJAS:
            self.assertIn('<div class="rejilla">', self.lista(s))
            self.assertNotIn("sin-juegos", self.lista(s))
        self.generar(precios(rebajados=0))
        self.assertLessEqual(antes, self.carpetas())
        self.coherente()
        for s in SIN_REBAJAS:
            t = self.lista(s)
            self.assertIn("Ahora mismo no hay ningún juego en esta lista", t)
            self.assertIn("empiezan el 18 de marzo", t)
            self.assertIn("ahora mismo no hay ninguno", re.search(r'name="description" content="([^"]*)', t).group(1))
            self.assertIn(f'<link rel="canonical" href="https://chollosgamer.es/juegos/{s}/">', t)
            self.assertNotIn("noindex", t)
            cuerpo = t[t.index("<main"):t.index("</main>")]
            self.assertNotIn('class="tarjeta', cuerpo)   # ni ofertas…
            self.assertNotIn("/precios/" + self.ids[0], cuerpo)
            self.assertNotIn("ItemList\"", t)
            # …ni enlaces a otras listas vacías
            destinos = set(re.findall(r'href="/juegos/([^/"]+)/"', cuerpo))
            self.assertGreaterEqual(len(destinos), 3)
            self.assertFalse(destinos & set(SIN_REBAJAS))
            self.assertIn(f'<a href="/juegos/{s}/">', leer(G.RAIZ, "juegos", "index.html"))
        self.assertEqual(leer(G.RAIZ, "juegos", "index.html").count("(ahora mismo, ninguno)"),
                         sum("sin-juegos" in self.lista(s) for s in self.carpetas()))

    def test_varios_dias_vacias_y_vuelven_solas(self):
        self.generar(precios())
        primero = {s: self.lista(s) for s in self.carpetas()}
        for _ in range(3):
            self.generar(precios(rebajados=0))
        self.assertIn("sin-juegos", self.lista("rebajados-hoy"))
        self.generar(precios())
        self.assertEqual({s: self.lista(s) for s in primero}, primero)
        self.coherente()

    def test_con_pocos_juegos_salen_esos_y_se_dice(self):
        self.generar(precios())
        for n, texto in ((1, "Hoy solo hay <strong>1 juego</strong>"), (3, "Hoy hay <strong>3 juegos</strong>")):
            self.generar(precios(rebajados=n))
            t = self.lista("rebajados-hoy")
            self.assertIn(texto, t)
            self.assertIn("Hoy hay pocos juegos en esta lista", t)
            self.assertEqual(t.count('class="tarjeta tarjeta-ficha"'), n)
            self.coherente()

    def test_una_lista_nueva_espera_a_tener_juegos(self):
        self.generar(precios(rebajados=0))
        self.assertFalse(self.carpetas() & set(SIN_REBAJAS))
        self.coherente()

    def test_sin_precios_de_instant_gaming_no_se_dice_que_no_haya(self):
        self.generar(precios())
        self.generar(precios(ig=False))
        for s in ("mas-baratos-en-instant-gaming", "instant-gaming-mayores-descuentos", "steam-mas-baratos-que-instant-gaming"):
            self.assertIn("no tenemos precios recientes de Instant Gaming", self.lista(s))
            self.assertNotIn("no hay ningún juego", self.lista(s))
        self.coherente()

    def test_sin_ningun_precio_no_se_toca_nada(self):
        self.generar(precios())
        antes = {s: self.lista(s) for s in self.carpetas()}, leer(G.RAIZ, "sitemap.xml")
        self.assertIn("se queda como estaba", self.generar({}))
        self.assertEqual(({s: self.lista(s) for s in self.carpetas()}, leer(G.RAIZ, "sitemap.xml")), antes)

    def test_avisa_si_se_quita_una_lista_del_programa(self):
        self.generar(precios())
        os.makedirs(os.path.join(G.RAIZ, "juegos", "lista-antigua"))
        with open(os.path.join(G.RAIZ, "juegos", "lista-antigua", "index.html"), "w", encoding="utf-8") as fh:
            fh.write("")
        self.assertIn("lista-antigua", self.generar(precios()))


class Etiquetas(unittest.TestCase):
    lineas = leer(REPO, ".github", "intenciones", "etiquetas.txt").splitlines()

    def test_formato_y_vocabulario(self):
        vocabulario = set(self.lineas[0].split("Etiquetas:")[1].split())
        vistos = set()
        for linea in self.lineas:
            if linea and not linea.startswith("#"):
                self.assertRegex(linea, r"^[a-z0-9-]+:( [a-z-]+)+$")
                i, v = linea.split(":")
                self.assertNotIn(i, vistos, "repetido")
                self.assertLessEqual(set(v.split()), vocabulario, i)
                self.assertEqual(len(v.split()), len(set(v.split())), i)
                vistos.add(i)

    def test_todos_los_juegos_tienen_etiquetas(self):
        con = {x.split(":")[0] for x in self.lineas if x and not x.startswith("#")}
        a_proposito = set(re.findall(r"([a-z0-9-]+) \(", "".join(x for x in self.lineas if x.startswith("# Sin etiquetar a propósito:"))))
        self.assertEqual({j["id"] for j in G.juegos} - con, set())
        fichas = set(re.findall(r'\{\s*id: "([^"]+)"', leer(REPO, "js", "lo-mueve-datos.js")))
        self.assertEqual(fichas - con - a_proposito, set())
        self.assertEqual(con - fichas - {j["id"] for j in G.juegos}, set())  # ids mal escritos


if __name__ == "__main__":
    unittest.main()
