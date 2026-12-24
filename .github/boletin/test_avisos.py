"""Pruebas de los avisos por correo con la API de Buttondown simulada: no usan la red. Uso: python3 .github/boletin/test_avisos.py"""
import contextlib
import io
import os
import sys
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import avisos as A  # noqa: E402

JUEGOS = {i: {"id": i, "nombre": i.upper(), "steam": n, "ficha": f"/requisitos/{i}/"} for n, i in enumerate(("uno", "dos", "tres"), 10)}
BAJADAS = [("uno", "UNO", 499, 999, "Steam"), ("dos", "DOS", 1500, 2000, "Instant Gaming")]


class Buttondown:
    """API simulada. etiquetas y correos: lo que ya hay; error: {(método, ruta): código HTTP}."""

    def __init__(self, etiquetas=(), correos=(), error=None, por_pagina=2):
        self.datos = {"tags": [{"id": "id-" + e, "name": e} for e in etiquetas], "emails": [{"subject": c} for c in correos]}
        self.error, self.por_pagina, self.llamadas, self.creados = error or {}, por_pagina, [], []

    def __call__(self, metodo, ruta, clave, datos=None):
        base, _, consulta = ruta.partition("?")
        self.llamadas.append((metodo, base))
        if (metodo, base) in self.error:
            raise urllib.error.HTTPError("https://api.buttondown.com/v1/" + base, self.error[metodo, base], "Forbidden", {}, io.BytesIO(b"{}"))
        if metodo == "POST":
            assert base == "emails", "no se crean etiquetas"
            self.creados.append(datos)
            self.datos["emails"].append(datos)
            return {"id": "nuevo"}
        n = int(consulta.removeprefix("page="))
        trozo = self.datos[base][(n - 1) * self.por_pagina:n * self.por_pagina]
        return {"results": trozo, "next": "https://otra.example/" if n * self.por_pagina < len(self.datos[base]) else None}


class Alertas(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.dict(os.environ, {"BUTTONDOWN_API_KEY": "de-mentira", "BOLETIN_ESTADO": ""}),
                  mock.patch.object(A.urllib.request, "urlopen", side_effect=AssertionError("las pruebas no usan la red"))):
            p.start()
            self.addCleanup(p.stop)

    def enviar(self, api, lista=BAJADAS):
        salida = io.StringIO()
        with mock.patch.object(A, "_api", api), contextlib.redirect_stdout(salida):
            n = A.enviar_alertas(lista, JUEGOS)
        return n, salida.getvalue()

    def test_sin_acceso_a_las_etiquetas_no_crea_nada_y_lo_dice_una_vez(self):
        api = Buttondown(error={("GET", "tags"): 403})
        n, salida = self.enviar(api, BAJADAS * 45)
        self.assertEqual((n, api.creados, api.llamadas), (0, [], [("GET", "tags")]))
        self.assertEqual(len(salida.splitlines()), 1)
        self.assertIn("403", salida)
        self.assertIn("No se ha creado ningún aviso", salida)

    def test_sin_poder_ver_los_correos_ya_creados_tampoco(self):
        api = Buttondown(["precio-uno"], error={("GET", "emails"): 403})
        self.assertEqual((self.enviar(api)[0], api.creados), (0, []))

    def test_solo_juegos_con_etiqueta_y_solo_a_su_etiqueta(self):
        api = Buttondown(["boletin", "otra", "precio-dos", "precio-tres"])   # la buena está en la segunda página
        n, salida = self.enviar(api)
        self.assertEqual(n, 1)
        self.assertEqual(api.creados[0]["subject"], "DOS ha bajado a 15,00 €")
        self.assertEqual(api.creados[0]["filters"]["filters"], [{"operator": "contains", "field": "subscriber.tags", "value": "id-precio-dos"}])
        self.assertEqual(api.creados[0]["status"], "draft")
        self.assertNotIn(("POST", "tags"), api.llamadas)
        self.assertIn("1 creados", salida)

    def test_no_repite_el_mismo_juego_y_precio(self):
        api = Buttondown(["precio-uno"], correos=["a", "b", "UNO ha bajado a 4,99 €"])
        self.assertEqual((self.enviar(api)[0], api.creados), (0, []))
        self.assertEqual(self.enviar(api, [("uno", "UNO", 399, 499, "Steam")])[0], 1)
        self.assertEqual(self.enviar(api, [("uno", "UNO", 399, 499, "Steam")])[0], 0)

    def test_un_borrador_viejo_sin_audiencia_no_cuenta_como_enviado(self):
        api = Buttondown(["precio-uno"], correos=["[ELEGIR AUDIENCIA: etiqueta precio-uno] UNO ha bajado a 4,99 €"])
        self.assertEqual(self.enviar(api)[0], 1)

    def test_si_crear_falla_no_insiste(self):
        api = Buttondown(["precio-uno"], error={("POST", "emails"): 403})
        n, _ = self.enviar(api, [("uno", "UNO", p, 999, "Steam") for p in range(100, 120)])
        self.assertEqual((n, api.llamadas.count(("POST", "emails"))), (0, 3))

    def test_sin_clave_no_llama_a_nadie(self):
        api = Buttondown(["precio-uno"])
        with mock.patch.dict(os.environ, {"BUTTONDOWN_API_KEY": ""}):
            self.assertEqual(self.enviar(api)[0], 0)
        self.assertEqual(api.llamadas, [])

    def test_orden_completa(self):
        api = Buttondown(error={("GET", "tags"): 403})
        salida = io.StringIO()
        with mock.patch.object(A, "_api", api), mock.patch.object(sys, "argv", ["avisos.py", "alertas", "--enviar"]), \
                mock.patch.object(A, "bajadas", return_value=BAJADAS), contextlib.redirect_stdout(salida):
            self.assertEqual(A.main(), 0)
        self.assertEqual(api.creados, [])
        self.assertEqual(salida.getvalue().count("Buttondown no deja leer"), 1)


class Bajadas(unittest.TestCase):
    def buscar(self, g, hist):
        with mock.patch.object(A.historial, "leer", return_value={"juegos": {"uno": hist}}):
            return A.bajadas({"actualizado": "2026-12-24T07:41", "juegos": {"uno": g}}, JUEGOS)

    def test_loaded_barato_todos_los_dias_no_es_una_bajada(self):
        g = {"steam": {"fecha": "2026-12-24", "final": 1000, "inicial": 1000, "desc": 0}, "loaded": {"fecha": "2026-12-24", "precio": 300}}
        self.assertEqual(self.buscar(g, {"steam": [["2026-12-10", 1000]]}), [])

    def test_bajada_de_verdad(self):
        g = {"steam": {"fecha": "2026-12-24", "final": 500, "inicial": 1000, "desc": 50}}
        self.assertEqual(self.buscar(g, {"steam": [["2026-12-10", 1000], ["2026-12-24", 500]]}), [("uno", "UNO", 500, 1000, "Steam")])
        self.assertEqual(self.buscar(g, {"steam": [["2026-12-10", 500]]}), [])


if __name__ == "__main__":
    unittest.main()
