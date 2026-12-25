"""Pruebas sin red de las comparaciones de las fichas (/precios/ y /requisitos/). Uso: python3 .github/precios/test_comparar.py"""
import os
import re
import sys
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.join(AQUI, "..", "seo")]
import comparar as C  # noqa: E402
import fichas_requisitos as F  # noqa: E402
import historial  # noqa: E402
import precios as P  # noqa: E402

HOY = "2026-12-24"


def juego(g, rec=None):
    return {"min": {"g": g, "c": 50, "ram": 8, "txt": ["", "GTX X"]}, "rec": rec and {"g": rec, "c": 80, "ram": 16, "txt": ["", "GTX Y"]}}


def steam(final, inicial):
    return {"final": final, "inicial": inicial, "desc": round(100 - final * 100 / inicial), "fecha": HOY}


class Datos(unittest.TestCase):
    def test_lee_el_catalogo_y_las_graficas_existen(self):
        self.assertGreater(len(C.juegos()), 1000)
        self.assertEqual(C.juegos()["cyberpunk-2077"]["rec"]["ram"], 16)
        for nombre, clave, url in C.GRAFICAS:
            self.assertIn(clave, C.puntos())
            self.assertTrue(os.path.exists(os.path.join(C.RAIZ, url.strip("/"), "index.html")), nombre)

    def test_sin_catalogo_los_precios_siguen(self):
        antes = C.juegos, C.etiquetas
        try:
            C.juegos = lambda: 1 / 0
            C.comprobar()
            self.assertEqual(C.parecidos.__wrapped__("hades"), [])
            self.assertIsNone(C.genero("hades"))
            j = {"id": "hades", "nombre": "Hades", "ficha": "/requisitos/hades/"}
            self.assertIn("mira si tu PC lo mueve", P.frase_pc(j))
        finally:
            C.juegos, C.etiquetas = antes
            C.grupos.cache_clear()


class Niveles(unittest.TestCase):
    def test_misma_cuenta_que_la_herramienta(self):
        j = juego(100, 200)
        self.assertEqual([C.nivel(j, p) for p in (89, 90, 149, 150, 190, 300, 460)], [0, 1, 1, 2, 3, 4, 5])

    def test_por_debajo_del_minimo_nunca_va_en_alto(self):
        j = juego(75, 75)
        self.assertEqual(C.nivel(j, 70), 1)
        self.assertEqual(C.nivel_ficha(j, 70), 1)
        self.assertIn("rinde un poco menos", C.gtx1650(j))


class Parecidos(unittest.TestCase):
    def test_una_etiqueta_generica_no_basta(self):
        for i in ("hades", "elden-ring", "a-little-to-the-left"):
            for k in C.parecidos(i):
                comun = C.etiquetas()[i] & C.etiquetas()[k]
                self.assertTrue(len(comun) > 1 or comun - set(C.GENERICOS) or C.misma_saga(C.juegos()[i]["nombre"], C.juegos()[k]["nombre"]))
                self.assertNotEqual(i, k)

    def test_sagas(self):
        self.assertTrue(C.misma_saga("Dark Souls III", "DARK SOULS II"))
        self.assertTrue(C.misma_saga("The Witcher 3: Wild Hunt", "The Witcher 2"))
        self.assertFalse(C.misma_saga("Dark Souls III", "Dark and Darker"))


class Recorrido(unittest.TestCase):
    H = {"juegos": {"x": {"steam": [["2026-12-10", 3999], ["2026-12-17", 6999], ["2026-12-18", 3499]],
                          "ig": [["2026-12-10", 900], ["2026-12-15", None], ["2026-12-16", 900]]}}}

    def test_cuenta_lo_que_ha_pasado(self):
        st, ig = P.frases_recorrido(self.H, "x", HOY)
        self.assertIn("bajó de 69,99 € a 34,99 € el 18 de diciembre", st)
        self.assertIn("2.º cambio desde el 10 de diciembre, cuando costaba 39,99 €", st)
        self.assertIn("no se ha movido de 9,00 € en los 14 días", ig)  # un día sin stock no es un cambio

    def test_con_pocos_dias_y_sin_cambios_no_dice_nada(self):
        self.assertEqual(P.frases_recorrido({"juegos": {"x": {"steam": [["2026-12-22", 500]]}}}, "x", HOY), [])
        self.assertEqual(P.frases_recorrido({"juegos": {}}, "x", HOY), [])

    def test_fecha_del_sitemap(self):
        self.assertEqual(historial.ultimo_cambio(self.H, "x"), "2026-12-18")
        self.assertEqual(P.modificada(self.H, "x"), P.REVISION)
        self.assertEqual(P.modificada({"juegos": {"x": {"steam": [["2027-03-01", 1]]}}}, "x"), "2027-03-01")


class Mercado(unittest.TestCase):
    def setUp(self):
        P.MERCADO.clear()
        for n, i in enumerate(sorted(C.juegos())[:300]):
            sp = steam(1000 + n, 2500)
            P.MERCADO[i] = {"nombre": i, "sp": sp, "clave": None, "mejor": sp["final"], "desc": sp["desc"]}

    def tearDown(self):
        P.MERCADO.clear()

    def test_mayor_rebaja(self):
        primero = next(iter(P.MERCADO))
        P.MERCADO[primero]["sp"] = steam(100, 2500)
        self.assertIn("ninguno de los 300 juegos rebajados", " ".join(P.frases_mercado(primero)))

    def test_clave_mas_cara_que_steam(self):
        primero = next(iter(P.MERCADO))
        P.MERCADO[primero]["clave"] = {"precio": 1500}
        self.assertIn("la clave no compensa: cuesta 5,00 € más", " ".join(P.frases_mercado(primero)))

    def test_juego_desconocido(self):
        self.assertEqual(P.frases_mercado("no-existe"), [])


class Titulos(unittest.TestCase):
    def test_nunca_corta_palabras(self):
        largo = "Grand Theft Auto: San Andreas – The Definitive Edition con un nombre larguísimo"
        for nombre in ("Hades", "Microsoft Flight Simulator (2020) 40th Anniversary Edition", largo):
            t = P.titulo_ficha(nombre)
            self.assertLessEqual(len(t), P.MAX_TITULO)
            self.assertTrue(set(re.findall(r"\w+", t)) <= set(re.findall(r"\w+", f"Precio de {nombre} en PC hoy dónde es más barato")), t)


class Fichas(unittest.TestCase):
    def test_repetir_no_cambia_nada(self):
        F.HOY = "2000-01-01"  # si algo cambiara, se vería en la fecha
        for i in ("hades", "elden-ring", "valorant", "gta-v-enhanced"):
            t = F.leer(C.juegos()[i]["ficha"].strip("/") + "/index.html")
            C._enlaces.clear()  # el reparto de enlaces depende del orden
            una = F.ficha(t, i, [])
            C._enlaces.clear()
            self.assertEqual(F.ficha(una, i, []), una)
            self.assertEqual(una.count("<!-- comparar -->"), 1)

    def test_las_respuestas_salen_igual_en_el_json(self):
        t = F.leer("requisitos/hades/index.html")
        visible = re.search(r"GTX 1650\?</h3>\s*<!-- auto --><p>(.*?)</p>", t).group(1)
        self.assertIn(f'"text":"{visible}"', t)


if __name__ == "__main__":
    unittest.main()
