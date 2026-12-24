"""Pruebas sin red de los precios de las guías. Uso: python3 .github/precios/test_guias.py"""
import copy
import datetime as dt
import glob
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guias as G  # noqa: E402
import precios as P  # noqa: E402

FIN = "2027-01-04T19:00:00+01:00"
JUEGO = {"id": "x", "nombre": "X", "steam": 10, "ig": "https://www.instant-gaming.com/es/1-comprar-steam-x-pc-steam/"}
A_STEAM = '<a href="https://store.steampowered.com/app/10/" target="_blank" rel="noopener noreferrer">Ver en Steam ↗</a>'
MARCA = f'data-juego="x" data-oferta="1000|{FIN}"'


def ahora(dia="2026-12-24", hora="07:41"):
    return dt.datetime.fromisoformat(f"{dia}T{hora}:00+01:00")


def datos(fecha="2026-12-24", final=1000, inicial=4000, **otras):
    g = {"steam": {"final": final, "inicial": inicial, "desc": round(100 - final * 100 / inicial), "fecha": fecha}}
    for t, precio in otras.items():
        g[t] = {"precio": precio, "fecha": fecha, "enlace": f"https://{t}.example/x?a=1&b=2", "region": "Europa"}
    return {"juegos": {"x": g}}


def fila(*columnas, marca=MARCA):
    celdas = "".join(f'<td data-label="{c}">{A_STEAM if c in ("Steam", "Tienda oficial") else "viejo"}</td>' for c in columnas)
    return f"<tr {marca}><td data-label=\"Juego\"><strong>X</strong></td>{celdas}</tr>"


TARJETA = f'''<div class="oferta" {MARCA} data-fin="{FIN}">
        <h3>X</h3>
        <p class="oferta-objetivo">−75 % en Steam: 10,00 €, su mínimo histórico.</p>
        <div class="precio-fila precio-oficial">viejo</div>
        <div class="precio-fila precio-tienda">viejo</div>
        <a class="boton boton-principal" href="https://store.steampowered.com/app/10/">Ver en Steam ↗</a>
      </div>'''
MANUAL_TR = ('<tr data-manual="2026-12-24"><td data-label="Juego"><strong>Z</strong></td><td data-label="Tienda oficial"><strong>59,99 €</strong> '
             '<small>Nintendo eShop</small></td><td data-label="Instant Gaming"><span class="sello-barato">Más barato</span> <strong>53,49 €</strong> '
             '<small>código de eShop</small><br><a href="https://ig.example/">Instant Gaming ↗</a></td></tr>')


def hacer(html, d, cuando=None):
    return G.poner_al_dia(html, {"x": JUEGO}, d, cuando or ahora())


class Sellos(unittest.TestCase):
    def gana(self, **t):
        s = hacer(fila("Steam", "Más barato"), datos(**t))[0]
        self.assertEqual(s.count('class="sello-'), 1)
        return re.search(r'data-label="Más barato"><span class="sello-(\w+)">[^<]*</span>(.*?)(?:<br>|</td>)', s).groups()

    def test_la_clave_necesita_medio_euro_de_margen(self):
        self.assertIn("en <strong>Steam", self.gana(ig=951)[1])
        self.assertIn("en Instant Gaming", self.gana(ig=950)[1])

    def test_la_reventa_gana_solo_con_la_comision_contada(self):
        self.assertIn("en <strong>Steam", self.gana(eneba=900)[1])
        self.assertIn("en Eneba", self.gana(eneba=800)[1])
        self.assertIn("en Instant Gaming", self.gana(eneba=800, ig=850)[1])

    def test_chollazo_solo_a_mitad_de_precio(self):
        self.assertEqual(self.gana(final=2000)[0], "chollazo")
        self.assertEqual(self.gana(final=2001)[0], "barato")


class Tablas(unittest.TestCase):
    def test_todas_las_formas_de_tabla(self):
        for cols in (("Steam", "Más barato"), ("Steam", "Instant Gaming"), ("Tienda oficial", "Instant Gaming"),
                     ("Steam hoy", "Instant Gaming", "Más barato")):
            s, avisos = hacer(fila(*cols), datos(ig=800))
            self.assertEqual(avisos, [])
            self.assertIn("10,00 €", s)
            self.assertIn("8,00 €", s)
            self.assertNotIn("viejo", s)
            self.assertEqual(hacer(s, datos(ig=800))[0], s)

    def test_la_fecha_de_fin_no_se_inventa(self):
        f = fila("Steam", "Más barato")
        self.assertIn("antes 40,00 €, hasta el 4 de enero", hacer(f, datos())[0])
        self.assertNotIn("hasta el", hacer(f, datos(final=1200))[0])
        self.assertNotIn("hasta el", hacer(f, datos("2027-01-05"), ahora("2027-01-05"))[0])

    def test_sin_dato_de_steam_no_hay_precio_ni_sello(self):
        for cols in (("Steam", "Más barato"), ("Steam", "Instant Gaming"), ("Tienda oficial", "Instant Gaming"),
                     ("Steam hoy", "Instant Gaming", "Más barato")):
            s, avisos = hacer(fila(*cols), datos(ig=800), ahora("2026-12-30"))
            self.assertIn("Sin comprobar", s)
            self.assertNotIn("€", s)
            self.assertNotIn("sello-", s)
            self.assertIn("x: Steam sin comprobar", avisos)

    def test_agotado_y_sin_comprobar_no_son_lo_mismo(self):
        d = datos(ig=800)
        d["juegos"]["x"]["ig"]["stock"] = False
        self.assertIn("Instant Gaming: agotado", hacer(fila("Steam", "Más barato"), d)[0])
        self.assertIn("Instant Gaming: sin comprobar", hacer(fila("Steam", "Más barato"), datos())[0])

    def test_un_precio_de_otro_dia_lo_dice(self):
        d = datos(ig=800)
        d["juegos"]["x"]["ig"]["fecha"] = "2026-12-22"
        self.assertIn("visto el 22 de diciembre", hacer(fila("Steam", "Más barato"), d)[0])

    def test_tope_de_la_guia(self):
        f = fila("Steam", "Más barato", marca=MARCA + ' data-tope="steam:500"')
        s, avisos = hacer(f, datos())
        self.assertIn("Ahora mismo no baja de 5&nbsp;€", s)
        self.assertEqual(len(avisos), 1)
        self.assertNotIn("no baja", hacer(f, datos(final=499))[0])

    def test_una_fila_rota_se_deja_como_esta(self):
        rota = fila("Steam", "Más barato", marca='data-juego="otro"')
        s, avisos = hacer(rota + fila("Steam", "Más barato"), datos())
        self.assertTrue(s.startswith(rota))
        self.assertIn("10,00 €", s)
        self.assertEqual(len(avisos), 1)


class Tarjetas(unittest.TestCase):
    def test_oferta_vigente(self):
        s = hacer(TARJETA, datos(ig=800))[0]
        self.assertIn(f'data-fin="{FIN}"', s)
        self.assertIn("su mínimo histórico", s)
        self.assertIn('precio-tienda chollazo"', s)
        self.assertIn("Te ahorras unos 2,00 €", s)
        self.assertEqual(hacer(s, datos(ig=800))[0], s)

    def test_acabada_la_oferta_ensena_el_precio_nuevo_sin_avisar_de_terminada(self):
        s = hacer(TARJETA, datos("2027-01-05", final=4000), ahora("2027-01-05"))[0]
        self.assertNotIn("data-fin", s)
        self.assertNotIn("mínimo", s)
        self.assertIn("Ahora sin rebaja en Steam: 40,00 €.", s)

    def test_sin_datos(self):
        s = hacer(TARJETA, datos(ig=800), ahora("2027-01-05"))[0]
        self.assertIn("data-fin", s)
        self.assertNotIn("€", s)
        self.assertNotIn("sello-", s)


class Manuales(unittest.TestCase):
    def test_vale_siete_dias_y_dice_de_cuando_es(self):
        s = hacer(MANUAL_TR + fila("Steam", "Más barato"), datos("2026-12-31"), ahora("2026-12-31"))[0]
        self.assertIn("53,49 €", s)
        self.assertEqual(s.count("Precio visto el 24 de diciembre"), 1)
        self.assertEqual(hacer(s, datos("2026-12-31"), ahora("2026-12-31"))[0], s)

    def test_despues_caduca(self):
        s = hacer(MANUAL_TR, datos(), ahora("2027-01-01"))[0]
        self.assertNotIn("€", s)
        self.assertNotIn("sello-", s)
        self.assertEqual(s.count("Sin comprobar"), 2)
        self.assertIn("código de eShop", s)
        self.assertIn("ig.example", s)
        self.assertEqual(hacer(s, datos(), ahora("2027-01-02"))[0], s)

    def test_tarjeta_de_consola(self):
        t = ('<div class="oferta" data-manual="2026-12-22" data-fin="2027-01-09T00:59:00+01:00"><span class="oferta-descuento">-90%</span>'
             '<div class="precio-fila precio-oficial chollazo"><span class="precio-tipo"><span class="sello-chollazo">Chollazo</span> Tienda oficial</span>'
             '<span class="precio"><s>74,99 €</s> <strong>7,49 €</strong> <em>-90%</em></span><small>Oferta hasta el 8 de enero.</small></div>'
             '<div class="precio-fila precio-reventa sin-oferta"><span class="precio">No compensa</span></div>'
             '<a class="boton" href="https://store.playstation.com/">Ver ↗</a></div>')
        self.assertEqual(hacer(t, datos(), ahora("2027-01-08"))[0], t)
        s = hacer(t, datos(), ahora("2027-01-09"))[0]
        self.assertNotIn("€", s)
        self.assertNotIn("chollazo", s)
        self.assertNotIn("-90%", s)
        self.assertIn("No compensa", s)


class Textos(unittest.TestCase):
    def test_precio_fecha_y_frases_que_caducan(self):
        s = ('"dateModified":"2026-12-20" <span data-fecha-precios>1 de enero de 2020</span> <span data-precio="steam:x">?</span> '
             f'<span data-precio="ig:x">?</span> <span data-hasta="{FIN}">Oferta.</span>')
        n = hacer(s, datos())[0]
        self.assertIn('"dateModified":"2026-12-24"', n)
        self.assertIn(">24 de diciembre de 2026<", n)
        self.assertIn(">10,00 € (−75 %)<", n)
        self.assertIn(">sin comprobar<", n)
        self.assertIn("Oferta.", n)
        self.assertNotIn("Oferta.", hacer(s, datos(), ahora("2027-01-04", "19:00"))[0])

    def test_sin_datos_nuevos_la_fecha_no_avanza(self):
        s = '<span data-fecha-precios>x</span><span data-precio="steam:x">?</span>'
        self.assertIn(">24 de diciembre de 2026<", hacer(s, datos(), ahora("2027-01-10"))[0])

    def test_avisa_de_fechas_pasadas_en_el_texto(self):
        s = "<p>Rebajas hasta el 4 de enero.</p>"
        self.assertEqual(hacer(s, datos())[1], [])
        self.assertEqual(len(hacer(s, datos(), ahora("2027-01-05"))[1]), 1)


class GuiasReales(unittest.TestCase):
    """Las guías publicadas: marcas válidas, sin filas rotas, y repetir no cambia nada, hoy ni dentro de un mes."""

    def test_guias(self):
        with open(P.JUEGOS, encoding="utf-8") as f:
            juegos = {j["id"]: j for j in json.load(f)}
        with open(P.DATOS, encoding="utf-8") as f:
            d = json.load(f)
        dia = dt.datetime.fromisoformat(d["actualizado"]).replace(tzinfo=P.MADRID)
        marcadas = 0
        for ruta in glob.glob(os.path.join(P.RAIZ, "articulos", "*.html")):
            with open(ruta, encoding="utf-8") as f:
                s = f.read()
            n = len(re.findall(r"<(?:tr|div)[^>]* data-(?:juego|manual)=", s))
            marcadas += n
            with self.subTest(os.path.basename(ruta)):
                self.assertEqual(n, len(G.RE_TR.findall(s)) + len(G.RE_TARJETA.findall(s)))
                for i in re.findall(r'data-precio="\w+:([^"]+)"', s):
                    self.assertIn(i, juegos)
                for cuando in (dia, dia + dt.timedelta(days=30)):
                    uno, avisos = G.poner_al_dia(s, juegos, copy.deepcopy(d), cuando)
                    self.assertEqual([a for a in avisos if "no se ha tocado" in a], [])
                    self.assertEqual(G.poner_al_dia(uno, juegos, d, cuando)[0], uno)
                    for etiqueta in ("div", "tr", "td", "span", "small", "a", "strong"):
                        self.assertEqual(len(re.findall(rf"<{etiqueta}\b", uno)), uno.count(f"</{etiqueta}>"), etiqueta)
        self.assertGreater(marcadas, 200)


if __name__ == "__main__":
    unittest.main()
