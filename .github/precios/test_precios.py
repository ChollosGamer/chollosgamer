"""Pruebas sin red de Loaded y Eneba en las páginas de precios. Uso: python3 .github/precios/test_precios.py"""
import os
import re
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precios as P  # noqa: E402

HOY = "2026-12-24"
JUEGO = {"id": "juego-de-prueba", "nombre": "Juego de prueba", "steam": 10, "ficha": "/requisitos/juego-de-prueba/",
         "ig": "https://www.instant-gaming.com/es/1-comprar-steam-juego-pc-juego-steam/"}


def steam(final=2000, inicial=4000):
    return {"final": final, "inicial": inicial, "desc": round(100 - final * 100 / inicial), "fecha": HOY}


def ig(precio=1500):
    return {"precio": precio, "stock": True, "fecha": HOY}


def loaded(precio, fecha=HOY):
    return {"precio": precio, "enlace": "https://go.loaded.com/c/1?u=juego", "fecha": fecha}


def eneba(precio, fecha=HOY):
    return {"precio": precio, "enlace": "https://www.eneba.com/juego?af_id=chollosgamer", "fecha": fecha, "region": "Europa"}


def pagina(**tiendas):
    P.COMUN = P.trozos_comunes()
    P.datos_globales = {"actualizado": HOY + "T07:41"}
    return P.pagina_juego(JUEGO, dict({"steam": steam()}, **tiendas), {"juegos": {}}, HOY)


def bloque_gana(t):
    return t[t.index('id="titulo-gana"'):t.index('id="titulo-tabla"')]


class Vigencia(unittest.TestCase):
    def test_un_precio_viejo_no_se_ensena(self):
        g = {"steam": steam(), "loaded": loaded(900, "2026-12-22"), "eneba": eneba(900, "2026-12-23")}
        lo, en = P.vigente_claves(g, HOY)
        self.assertIsNone(lo)
        self.assertEqual(en["precio"], 900)

    def test_la_reventa_solo_si_es_mas_barata_que_steam(self):
        self.assertIsNone(P.vigente_claves({"steam": steam(), "eneba": eneba(2500)}, HOY)[1])
        self.assertIsNone(P.vigente_claves({"eneba": eneba(500)}, HOY)[1])

    def test_un_precio_absurdo_por_bajo_no_es_el_juego(self):
        self.assertFalse(P.creible(100, steam(inicial=4000)))
        self.assertTrue(P.creible(200, steam(inicial=4000)))
        self.assertTrue(P.creible(100, None))


class Pagina(unittest.TestCase):
    def test_gana_loaded_si_es_la_clave_mas_barata(self):
        t = pagina(ig=ig(1500), loaded=loaded(1200))
        self.assertIn("<strong>12,00 €</strong> en Loaded", bloque_gana(t))
        self.assertIn('data-precio="1200"', t)
        self.assertIn('"lowPrice":"12.00"', t)
        self.assertIn('rel="sponsored nofollow noopener">Ir a Loaded', t)
        self.assertIn("en Steam, Instant Gaming y Loaded,", t)

    def test_en_empate_con_steam_gana_steam(self):
        self.assertIn("en Steam, la tienda oficial", bloque_gana(pagina(loaded=loaded(2000))))

    def test_la_reventa_gana_solo_con_margen(self):
        casi = bloque_gana(pagina(ig=ig(1500), eneba=eneba(1400)))
        self.assertIn("en Instant Gaming", casi)
        self.assertNotIn("en Eneba", casi)
        claro = pagina(ig=ig(1500), eneba=eneba(1000))
        self.assertIn("<strong>desde 10,00 €</strong> en Eneba", bloque_gana(claro))
        self.assertIn("15,00 € en Instant Gaming</a>", bloque_gana(claro))
        self.assertIn("comisión", bloque_gana(claro))

    def test_la_reventa_no_cuenta_como_precio_final(self):
        t = pagina(ig=ig(1500), eneba=eneba(1000))
        self.assertIn('data-precio="1500"', t)
        self.assertIn('"lowPrice":"15.00"', t)
        self.assertIn("desde 10,00 € <span class=\"pr-tipo\">+ comisión al pagar</span>", t)

    def test_sin_catalogos_la_pagina_no_los_nombra(self):
        t = pagina(ig=ig())
        principal = t[t.index("<main"):t.index("</main>")]
        self.assertNotIn("Loaded", principal)
        self.assertNotIn("Eneba", principal)
        self.assertIn("en Steam y en Instant Gaming,", principal)
        tabla = principal[principal.index("<tbody>"):principal.index("</tbody>")]
        self.assertEqual(len(re.findall(r"<tr><th>", tabla)), 2)


class Menu(unittest.TestCase):
    """El menú de las páginas generadas sale de requisitos/index.html: que no se pierdan las secciones ni la marca de la actual."""
    def test_enlaza_las_secciones_y_marca_precios(self):
        t = pagina()
        menu = t[t.index('<nav aria-label="Menú principal">'):t.index("</nav>")]
        for ruta in ("/precios/", "/juegos/", "/requisitos/", "/articulos/", "/soluciones/"):
            self.assertIn(f'<a href="{ruta}"', menu)
        self.assertEqual(re.findall(r'<a href="([^"]*)" aria-current="page"', menu), ["/precios/"])


class Catalogos(unittest.TestCase):
    def leer(self, datos, ofertas_loaded, ofertas_eneba, leida=True):
        class Tienda:
            def __init__(self, ofertas):
                self.ofertas = ofertas
                self.leida, self.catalogo = leida, ({1: 1} if leida else {})

            def oferta(self, appid):
                return self.ofertas.get(appid)

        falso = types.SimpleNamespace(Loaded=lambda urls, nombres: Tienda(ofertas_loaded),
                                      Eneba=lambda nombres: Tienda(ofertas_eneba))
        antes, P.tiendas_motor = P.tiendas_motor, lambda: falso
        try:
            P.actualizar_claves([JUEGO], datos, HOY)
        finally:
            P.tiendas_motor = antes
        return datos["juegos"][JUEGO["id"]] if JUEGO["id"] in datos["juegos"] else {}

    def test_apunta_lo_que_hay_y_quita_lo_que_ya_no(self):
        datos = {"juegos": {JUEGO["id"]: {"steam": steam(), "eneba": eneba(900, "2026-12-23")}}}
        g = self.leer(datos, {"10": {"precio": 1200, "stock": True, "afiliado": "https://go.loaded.com/x"}}, {})
        self.assertEqual(g["loaded"], {"precio": 1200, "enlace": "https://go.loaded.com/x", "fecha": HOY})
        self.assertNotIn("eneba", g)

    def test_sin_catalogo_no_toca_lo_guardado(self):
        datos = {"juegos": {JUEGO["id"]: {"steam": steam(), "eneba": eneba(900, "2026-12-23")}}}
        g = self.leer(datos, {}, {}, leida=False)
        self.assertEqual(g["eneba"]["precio"], 900)
        self.assertNotIn("loaded", g)


if __name__ == "__main__":
    unittest.main()
