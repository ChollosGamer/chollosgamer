"""Pruebas sin red de los precios de las guías. Uso: python3 .github/precios/test_guias.py"""
import copy
import datetime as dt
import html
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


def hacer(pagina, d, cuando=None):
    return G.poner_al_dia(pagina, {"x": JUEGO}, d, cuando or ahora())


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

    def test_una_oferta_acabada_caduca_aunque_se_mirara_hace_poco(self):
        t = MANUAL_TR.replace('data-manual="2026-12-24"', 'data-manual="2026-12-24" data-fin="2026-12-27T23:59:59+01:00"')
        self.assertIn("53,49 €", hacer(t, datos(), ahora("2026-12-27"))[0])
        self.assertNotIn("€", hacer(t, datos(), ahora("2026-12-28"))[0])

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


class PorMenosDe(unittest.TestCase):
    """Tablas data-llenar: siempre juegos que hoy cumplen, y número, ejemplos y listas a juego."""
    JUEGOS = {i: dict(JUEGO, id=i, nombre=i.upper(), steam=n, ficha=f"/requisitos/{i}/") for n, i in enumerate("abcdef", 10)}
    REC = {i: {"positivas": 90 + n, "resenas": 1000} for n, i in enumerate("cdef")}
    ETQ = {"c": ["rol", "indie"], "d": ["terror"], "a": ["rol"]}

    def pagina(self, *tablas):
        t = "".join(f'<tbody data-llenar="{r}">' + "".join(fila("Steam", "Más barato", marca=f'data-juego="{i}"') for i in ids) + "</tbody>"
                    for r, ids in tablas)
        return ('<title>2 juegos de PC por menos de 5 €</title><meta name="description" content="2 juegos por menos de 5 € (A, B…), y más.">'
                '{"headline":"2 chollos","description":"PC: A, B… con precio."}' + t + '<p>2 juegos <span data-lista="rol"></span></p>')

    def hacer(self, s, **precios):
        d = {"juegos": {i: datos(final=p, inicial=n)["juegos"]["x"] for i, (p, n) in precios.items()}}
        return G.poner_al_dia(s, self.JUEGOS, d, ahora(), self.REC, self.ETQ)

    def filas(self, s):
        return [re.findall(r'<tr data-juego="(\w)"', t) for t in re.findall(r"<tbody.*?</tbody>", s, re.S)]

    def test_el_que_ya_no_cumple_sale_y_entra_el_mejor_valorado(self):
        s, avisos = self.hacer(self.pagina(("steam:500|2", "ab")), a=(499, 1000), b=(500, 1000), c=(300, 900), d=(300, 900), e=(600, 900))
        self.assertEqual(self.filas(s), [["a", "d"]])
        self.assertIn("91&nbsp;% de reseñas positivas en Steam", s)
        self.assertIn("(A, D…)", s)
        self.assertIn("salen b; entran d", avisos[0])
        self.assertNotIn("hasta el", s)
        self.assertEqual(self.hacer(s, a=(499, 1000), b=(500, 1000), c=(300, 900), d=(300, 900), e=(600, 900))[0], s)

    def test_si_no_hay_suplentes_el_numero_baja(self):
        s = self.hacer(self.pagina(("steam:500|2", "ab")), a=(499, 1000), b=(500, 1000))[0]
        self.assertIn("<title>1 juegos", s)
        self.assertIn('"headline":"1 chollos"', s)
        self.assertIn("(A…)", s)
        self.assertIn("<p>2 juegos", s)
        self.assertIn('<a href="/requisitos/a/">A</a>', s)

    def test_los_huecos_pasan_a_la_tabla_siguiente(self):
        p = self.pagina(("siempre:500|2", "ab"), ("rebajado:500|1", "c"))
        s = self.hacer(p, a=(400, 400), b=(900, 900), c=(300, 900), d=(300, 900), e=(900, 900))[0]
        self.assertEqual(self.filas(s), [["a"], ["c", "d"]])
        s = self.hacer(s, a=(400, 400), b=(400, 400), c=(300, 900), d=(300, 900), e=(200, 400), f=(200, 400))[0]
        self.assertEqual(self.filas(s), [["a", "f"], ["c"]])

    def test_regla_clave(self):
        d = datos(final=900, inicial=900, ig=400)
        k = G.Juego("<tr>", JUEGO, d["juegos"]["x"], ahora(), "2026-12-24", ("steam", "ig"))
        self.assertEqual([G.cumple(k, r, 500) for r in ("steam", "clave", "siempre", "rebajado")], [False, True, False, True])

    def test_sin_datos_no_se_vacia(self):
        s = self.hacer(self.pagina(("steam:500|2", "ab")))[0]
        self.assertEqual(self.filas(s), [["a", "b"]])
        self.assertIn("Sin comprobar", s)
        s = self.hacer(self.pagina(("steam:500|2", "ab")), b=(900, 900))[0]
        self.assertEqual(self.filas(s), [["a"]])
        s, avisos = self.hacer(self.pagina(("steam:500|2", "ab")), a=(900, 900), b=(900, 900))
        self.assertEqual(self.filas(s), [["a", "b"]])
        self.assertIn("revísala a mano", " ".join(avisos))

    def test_numero_en_los_enlaces_de_otras_paginas(self):
        s = '<a href="/articulos/x.html"><img></a><a href="x.html">12 juegos de PC</a> <a href="y.html">12 juegos</a> 12 juegos'
        self.assertEqual(G.cuadrar_enlaces(s, {"x.html": 9}), s.replace(">12 juegos de PC", ">9 juegos de PC"))


class Frases(unittest.TestCase):
    CAMBIOS = [{"pagina": "a.html", "desde": FIN, "cambios": [["Hay {n} ofertas", "Hubo {n} ofertas"]]}]

    def test_cambian_en_su_fecha_y_una_sola_vez(self):
        s = "Hay 7 ofertas"
        self.assertEqual(G.cambiar_frases(s, "a.html", self.CAMBIOS, ahora("2027-01-04", "18:59")), (s, []))
        self.assertEqual(G.cambiar_frases(s, "b.html", self.CAMBIOS, ahora("2027-01-05")), (s, []))
        self.assertEqual(G.cambiar_frases(s, "a.html", self.CAMBIOS, ahora("2027-01-05")), ("Hubo 7 ofertas", []))
        self.assertEqual(G.cambiar_frases("Hubo 7 ofertas", "a.html", self.CAMBIOS, ahora("2027-01-06")), ("Hubo 7 ofertas", []))

    def test_avisa_si_la_frase_no_esta(self):
        self.assertEqual(len(G.cambiar_frases("Nada", "a.html", self.CAMBIOS, ahora("2027-01-05"))[1]), 1)
        self.assertEqual(G.cambiar_frases("Nada", "a.html", self.CAMBIOS, ahora("2027-02-05"))[1], [])


class GuiasReales(unittest.TestCase):
    """La web publicada: marcas válidas, sin filas rotas, y repetir no cambia nada, hoy ni después de las rebajas."""
    maxDiff = None

    def setUp(self):
        self.juegos = {j["id"]: j for j in G.leer_json(P.JUEGOS)}
        self.datos, self.cambios = G.leer_json(P.DATOS), G.leer_json(G.CAMBIOS)["cambios"]
        self.rec, self.etq = G.leer_json(G.RECOMENDADOS)["juegos"], G.leer_etiquetas()
        self.textos = G.paginas_de_la_web()[0]
        self.dia = dt.datetime.fromisoformat(self.datos["actualizado"]).replace(tzinfo=P.MADRID)

    def rehacer(self, textos, d, cuando):
        return G.rehacer(textos, self.juegos, d, cuando, self.cambios, self.rec, self.etq)

    def sin_rebajas(self, dia):
        """Los mismos datos ese día, con todo a su precio normal en Steam."""
        d = copy.deepcopy(self.datos)
        for g in d["juegos"].values():
            for x in g.values():
                x["fecha"] = dia
            if "inicial" in g.get("steam", {}):
                g["steam"].update(final=g["steam"]["inicial"], desc=0)
        return d

    def test_marcas_validas(self):
        self.assertEqual([i for i in self.rec if i not in self.juegos], [])
        marcadas = 0
        for pagina, s in self.textos.items():
            n = len(re.findall(r"<(?:tr|div)[^>]* data-(?:juego|manual)=", s))
            marcadas += n
            with self.subTest(pagina):
                self.assertEqual(n, len(G.RE_TR.findall(s)) + len(G.RE_TARJETA.findall(s)))
                for i in re.findall(r'data-precio="\w+:([^"]+)"', s):
                    self.assertIn(i, self.juegos)
        self.assertGreater(marcadas, 200)

    def test_hoy_y_despues_de_las_rebajas(self):
        casos = [(self.datos, self.dia), (self.datos, self.dia + dt.timedelta(days=30)),
                 (self.sin_rebajas("2027-01-05"), ahora("2027-01-05")), (self.sin_rebajas("2027-01-10"), ahora("2027-01-10"))]
        for d, cuando in casos:
            uno, notas = self.rehacer(self.textos, d, cuando)
            dos = self.rehacer(uno, d, cuando)[0]
            for pagina, s in uno.items():
                with self.subTest(pagina, cuando=cuando):
                    self.assertEqual([a for a in notas[pagina] if "no se ha tocado" in a or "a mano" in a], [])
                    self.assertEqual(dos[pagina], s)
                    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
                    for etiqueta in ("div", "tr", "td", "span", "small", "a", "strong", "p", "li"):
                        self.assertEqual(len(re.findall(rf"<{etiqueta}\b", s)), s.count(f"</{etiqueta}>"), etiqueta)
                    for ld in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
                        json.loads(ld)
                    self.assertLessEqual(len(re.search(r"<title>(.*?)</title>", s).group(1)), 65)
                    self.assertLessEqual(len(html.unescape(re.search(r'name="description" content="([^"]*)"', s).group(1))), 160)

    def test_por_menos_de_x_sin_rebajas_sigue_llena(self):
        uno = self.rehacer(self.textos, self.sin_rebajas("2027-01-05"), ahora("2027-01-05"))[0]
        for pagina, tope in (("articulos/juegos-pc-menos-5-euros.html", 500), ("articulos/juegos-pc-menos-10-euros.html", 1000)):
            s = uno[pagina]
            tablas = "".join(m.group(3) for m in G.RE_LLENAR.finditer(s))
            filas = G.RE_TR.findall(tablas)
            self.assertGreaterEqual(len(filas), 8)
            self.assertEqual(set(G.RE_NUMERO.findall("".join(G.RE_CABEZA.findall(s)))), {str(len(filas))})
            self.assertNotIn("Sin comprobar</small><br><a", tablas)
            for f in filas:
                precios = [int(x.replace(",", "")) for x in re.findall(r"<strong>(\d+,\d\d) €", f)]
                self.assertLess(min(precios), tope, f)

    def test_frases_con_fecha(self):
        """Cada frase de cambios-guias.json está hoy en su página (la vieja o ya la nueva) y la nueva no contiene la vieja."""
        notas = self.rehacer(self.textos, self.datos, ahora("2027-01-09", "08:00"))[1]
        for c in self.cambios:
            self.assertIn(c["pagina"], [*self.textos, "*"])
            for viejo, nuevo in c["cambios"]:
                self.assertNotIn(viejo, nuevo)
        self.assertEqual({p: a for p, n in notas.items() if (a := [x for x in n if "no encuentro" in x])}, {})

    def test_no_quedan_frases_de_las_rebajas(self):
        uno = self.rehacer(self.textos, self.sin_rebajas("2027-01-10"), ahora("2027-01-10"))[0]
        for pagina, s in uno.items():
            visible = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->|<[^>]+>", " ", re.sub(r'<div class="oferta"[^>]* data-caduca=.*', "", s, flags=re.S), flags=re.S)
            with self.subTest(pagina):
                self.assertEqual(re.findall(r"[^.]*(?:hasta el 4 de enero|ya están en marcha|terminan el 4 de enero|amigo invisible)[^.]*", visible), [])


    def test_pasado_reyes_nada_se_presenta_como_navideno(self):
        """Ni las guías ni las tarjetas que las enlazan conservan etiquetas o títulos de Navidad después del 6 de enero."""
        for cuando in (ahora("2027-01-07"), ahora("2027-02-01")):
            uno = self.rehacer(self.textos, self.sin_rebajas(cuando.date().isoformat()), cuando)[0]
            for pagina, s in uno.items():
                with self.subTest(pagina, cuando=cuando):
                    cabeza = " ".join(re.findall(r'<title>.*?</title>|<h1.*?</h1>|<p class="meta">.*?</p>', s, re.S))
                    tarjetas = " ".join(re.findall(r'<div class="tarjeta".*?</h2>', s, re.S))
                    visible = re.sub(r"<[^>]+>", " ", cabeza + tarjetas)
                    self.assertEqual(re.findall(r"[^\n]*(?:Navidad|Rebajas · Terror)[^\n]*", visible), [])
                    self.assertNotIn("portadas/juegos-pc-menos-10-euros", s)  # esa portada lleva escrito «Regalos de Navidad»
                    for img in re.findall(r"img/portadas/juegos-pc-10-euros[^\"?]*", s):
                        self.assertTrue(os.path.exists(os.path.join(P.RAIZ, img)), img)


if __name__ == "__main__":
    unittest.main()
