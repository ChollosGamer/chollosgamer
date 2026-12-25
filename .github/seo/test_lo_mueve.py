"""Pruebas sin red de «¿Lo mueve mi PC?»: ejecuta js/lo-mueve.js de verdad (con Node) para todos los juegos y todas las gráficas y
lo compara con los requisitos publicados en las fichas y con lo que calculan ellas. Uso: python3 .github/seo/test_lo_mueve.py"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.join(AQUI, "..", "precios")]
import citadas as K  # noqa: E402
import comparar as C  # noqa: E402
import comparativas as V  # noqa: E402
import fichas_requisitos as F  # noqa: E402

CPU = "De prueba"  # lo añade lo_mueve_node.js: nunca frena, así manda la gráfica
NORMAL, POTENTE = "GTX 1650", "RTX 5090"


def publicados(j):
    """{fila: [mínimo, recomendado]} de la tabla «Requisitos oficiales» de la ficha del juego."""
    t = F.leer(j["ficha"].strip("/") + "/index.html")
    t = t[t.index('id="titulo-oficiales"'):]
    filas = re.findall(r"<tr><th[^>]*>([^<]+)</th><td>(.*?)</td><td>(.*?)</td>", t[:t.index("</table>")], re.S)
    return {f: [html.unescape(re.sub("<[^>]+>", "", x)) for x in (a, b)] for f, a, b in filas}


def preguntar(**pedido):
    r = subprocess.run(["node", os.path.join(AQUI, "lo_mueve_node.js"), C.RAIZ], input=json.dumps(pedido).encode(),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace"))
    return json.loads(r.stdout.decode("utf-8"))


def detalle(juego, grafica=NORMAL, cpu=CPU, ram=64, ficha=False):
    return preguntar(detalles=[[cpu, grafica, ram, juego, ficha]])["detalles"][0]


class Datos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.oficial = {i: publicados(j) for i, j in C.juegos().items()}

    def test_no_hay_recomendados_inventados(self):
        for i, j in C.juegos().items():
            if all("No publicados" in v[1] for v in self.oficial[i].values()):
                self.assertIsNone(j.get("rec"), i)

    def test_la_ram_no_es_menor_que_la_publicada(self):
        for i, j in C.juegos().items():
            for n, cual in enumerate(("min", "rec")):
                m = re.search(r"([\d.,]+)\s*GB", self.oficial[i]["RAM"][n])
                if m and j.get(cual):
                    self.assertGreaterEqual(j[cual]["ram"], float(m.group(1).replace(",", ".")), i)

    def test_sin_dato_publicado_queda_marcado(self):
        for i, j in C.juegos().items():
            nose = j["min"].get("nose", "")
            vacio = re.compile(r"(Por confirmar|Not specified|no lo indica|no|—|)$", re.I)
            if vacio.match(self.oficial[i]["Gráfica"][0].strip()):
                self.assertIn("g", nose, i)
            if vacio.match(self.oficial[i].get("Procesador", [""])[0].strip()):
                self.assertIn("c", nose, i)

    def test_notas_corregidas(self):
        """La nota es la de la pieza más floja de las que cita el juego: estas se habían leído mal."""
        g, c = C.puntos(), {n: p for grupo in C.catalogo()["procesadores"].values() for n, p in grupo}
        for i, cual, k, pieza in (
                ("yakuza-kiwami-3-and-dark-ties", "min", "g", "RX 6400"), ("yakuza-kiwami-3-and-dark-ties", "rec", "g", "RTX 3060"),
                ("enshrouded", "min", "g", "Arc A380"), ("enshrouded", "rec", "g", "RTX 2070 Super"),
                ("content-warning", "min", "g", "GTX 1050 Ti"), ("content-warning", "rec", "g", "RX 470"),
                ("assassins-creed-black-flag-resynced", "min", "g", "RX 5500 XT"), ("assassins-creed-black-flag-resynced", "rec", "g", "RTX 3060"),
                ("no-rest-for-the-wicked", "min", "g", "RX 5600 XT"), ("no-rest-for-the-wicked", "rec", "g", "RTX 2060"),
                ("borderlands-4", "min", "g", "Arc A580"), ("bodycam", "min", "g", "RX 5700"),
                ("kingdom-two-crowns", "rec", "g", "GTX 1050"), ("mon-bazou", "rec", "g", "GTX 950"),
                ("armored-core-vi", "min", "c", "Ryzen 5 2600 / 2600X"), ("powerwash-simulator-2", "rec", "c", "Core i5-13600K"),
                ("active-matter", "rec", "c", "Ryzen 5 3600 / 3600X"), ("nivalis-nights", "rec", "c", "Ryzen 5 7600 / 7600X"),
                ("shapez-2-factory", "rec", "c", "Core i5-12600K"), ("tempest-rising", "rec", "c", "Core i7-11700K")):
            self.assertEqual(C.juegos()[i][cual][k], (g if k == "g" else c)[pieza], (i, cual, k))


@unittest.skipUnless(shutil.which("node"), "hace falta Node")
class Herramienta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graficas = list(C.puntos())
        cls.r = preguntar(listas=[[CPU, g, 64] for g in cls.graficas],
                          webgl=["ANGLE (NVIDIA, NVIDIA GeForce GTX 1060 3GB Direct3D11)", "NVIDIA GeForce GTX 1060 6GB", "Intel(R) Iris(R) Xe Graphics",
                                 "AMD Radeon(TM) Graphics", "Intel(R) UHD Graphics 620"])
        cls.todo = dict(zip(cls.graficas, cls.r["listas"]))

    def test_misma_respuesta_que_las_fichas(self):
        for g, res in self.todo.items():
            self.assertEqual(len(res), len(C.juegos()))
            p = C.puntos()[g]
            for i, j in C.juegos().items():
                if "c" in j["min"].get("nose", ""):
                    continue  # el procesador no se puede juzgar: ver test_lo_que_no_se_publica
                self.assertEqual(res[i], str(C.nivel_ficha(j, p, g)) if C.se_sabe(j, p) else "nd", (g, i))

    def test_por_debajo_del_minimo_nunca_pasa_de_justito(self):
        for g, res in self.todo.items():
            for i, j in C.juegos().items():
                if C.puntos()[g] < j["min"]["g"] and "g" not in j["min"].get("nose", ""):
                    self.assertIn(res[i], ("0", "1", "nd"), (g, i))

    def test_mas_grafica_nunca_empeora(self):
        orden = sorted(self.graficas, key=C.puntos().get)
        for i in C.juegos():
            for marca in ("NVIDIA", "AMD", "Intel", ""):  # entre marcas no: la que nombra el mínimo pasa de «No llega» a «justito»
                niveles = [int(self.todo[g][i]) for g in orden if C.marca(g) == marca and self.todo[g][i] != "nd"]
                self.assertEqual(niveles, sorted(niveles), (i, marca))
            sin_cita = [max(1, int(self.todo[g][i])) for g in orden if self.todo[g][i] != "nd"]
            self.assertEqual(sin_cita, sorted(sin_cita), i)

    def test_lo_que_nombra_el_minimo_no_da_no_llega(self):
        """Las gráficas y los procesadores que cita la tabla oficial de la ficha dan como mucho «justito», nunca «No llega»."""
        self.assertGreater(sum("citaG" in j["min"] for j in C.juegos().values()), 30)
        casos = []
        for i, j in C.juegos().items():
            g, c = K.citadas(j)
            self.assertEqual((j["min"].get("citaG", []), j["min"].get("citaC", [])), (g, c), f"{i}: ejecuta .github/seo/citadas.py")
            casos += [(i, x, CPU) for x in g] + [(i, POTENTE, x) for x in c]
        for (i, g, c), d in zip(casos, preguntar(detalles=[[c, g, 64, i, True] for i, g, c in casos])["detalles"]):
            self.assertIn("nivel-1", d["clase"], (i, g, c))
            self.assertNotIn("Por debajo del mínimo", d["texto"], (i, g, c))

    def test_la_cita_no_beneficia_a_otras_marcas(self):
        self.assertIn("nivel-1", detalle("pragmata", "RX 5500 XT")["clase"])
        self.assertIn("nivel-0", detalle("pragmata", "GTX 1060 3 GB")["clase"])
        self.assertIn("nivel-0", detalle("pragmata", "AMD Radeon 780M")["clase"])
        self.assertIn("nivel-1", detalle("borderlands-4", POTENTE, cpu="Ryzen 7 2700X")["clase"])
        self.assertIn("nivel-0", detalle("borderlands-4", POTENTE, cpu="Ryzen 5 1600 / 1600X")["clase"])

    def test_comparativas_al_dia(self):
        self.assertEqual(len(V.paginas()), 12)
        for ruta in V.paginas():
            t = F.leer(ruta)
            self.assertEqual(V.comparativa(t), t, f"{ruta}: ejecuta .github/seo/comparativas.py")

    def test_lo_que_no_se_publica(self):
        for i in ("megabonk", "oneshot", "scrap-mechanic", "hunger"):
            d = detalle(i, "RTX 3050", cpu="Ryzen 5 1600 / 1600X", ficha=True)
            self.assertIn("nivel-nd", d["clase"], i)
            self.assertIn("No lo sabemos", d["dice"], i)
        self.assertIn("nivel-3", detalle("hunger", "RTX 3070")["clase"].replace("nivel-4", "nivel-3"))  # llega a la recomendada, que sí publica
        self.assertIn("nivel-0", detalle("hunger", ram=8)["clase"])  # la RAM sí la publica
        self.assertIn("orientativo", detalle("mewgenics", ficha=True)["texto"])

    def test_sin_recomendados_no_dice_que_los_cumples(self):
        sin = [i for i, j in C.juegos().items() if not j.get("rec")]
        self.assertGreater(len(sin), 190)
        r = preguntar(detalles=[[CPU, g, 64, i, True] for i in sin for g in (NORMAL, POTENTE)])["detalles"]
        for n, d in enumerate(r):
            self.assertNotIn("Cumple el recomendado", d["texto"], sin[n // 2])
        self.assertIn("no publica el recomendado", detalle("escape-simulator")["texto"])

    def test_justo_por_debajo_se_dice(self):
        d = detalle("devour")
        self.assertIn("nivel-1", d["clase"])
        self.assertIn("Un poco por debajo del mínimo", d["texto"])

    def test_pagina(self):
        self.assertEqual(self.r["vacio"], {"oculto": True, "sigueOculto": True, "foco": "lm-cpu-buscar",
                                           "dice": "Te falta elegir el procesador, la gráfica y la memoria RAM."})
        p = self.r["pulsar"]
        self.assertEqual((p["juego"], p["foco"]), (p["esperado"], "lm-resultado"))
        self.assertTrue(p["dice"].startswith(C.juegos()[p["esperado"]]["nombre"] + ": "))
        self.assertEqual(self.r["verTodos"]["foco"], self.r["verTodos"]["visibles"])

    def test_deteccion_de_la_grafica(self):
        self.assertEqual(self.r["webgl"], ["GTX 1060 3 GB", "GTX 1060 6 GB", "Intel Iris Xe", "", "Intel UHD 620 / 630"])


class Fichas(unittest.TestCase):
    def test_no_afirman_lo_que_no_se_publica(self):
        F.HOY = "2000-01-01"
        for i, j in C.juegos().items():
            if not j.get("rec"):
                self.assertNotRegex(C.gtx1650(j), "(cumple|supera|queda lejos de) lo recomendado", i)
        for i in ("megabonk", "hunger", "windrose", "machine-party"):
            j = C.juegos()[i]
            t = F.ficha(F.leer(j["ficha"].strip("/") + "/index.html"), i, [])
            self.assertEqual(F.ficha(t, i, []).count("<!-- comparar -->"), 1)
            self.assertNotIn("vale casi cualquier gráfica", t, i)
            self.assertNotIn("vas de sobra", t, i)
            if not C.se_sabe(j):
                self.assertIn("No lo sabemos: el juego no publica qué gráfica", t)


if __name__ == "__main__":
    unittest.main()
