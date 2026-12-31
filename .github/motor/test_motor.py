"""Pruebas del motor sin red. Uso: python3 .github/motor/test_motor.py"""
import datetime as dt
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor as M  # noqa: E402
import tarjetas as T  # noqa: E402
import tiendas as F  # noqa: E402

AHORA = dt.datetime(2026, 12, 22, 9, 0, tzinfo=M.MADRID)
FIN = dt.datetime(2027, 1, 4, 19, 0, tzinfo=M.MADRID)
IG = "https://www.instant-gaming.com/es/1-comprar-steam-juego-pc-juego-steam-europe/"
REVENTA = '''<div class="precio-fila precio-reventa chollazo">
            <span class="precio-tipo"><span class="sello-chollazo">Chollazo</span> Reventa · K4G</span>
            <span class="precio">desde <strong>4,00 €</strong></span>
            <span class="total-tarjeta">Total pagando con tarjeta: <strong>desde 4,50 €</strong> (K4G)</span>
            <small>Regalo. Te ahorras unos 5,49 € frente a Steam, pero es un mercado de reventa.</small>
          </div>'''


def ig(precio, stock=True):
    return {"tienda": "Instant Gaming", "precio": precio, "stock": stock, "url": IG,
            "afiliado": IG + F.IGR, "detalle": F.detalle_ig(IG)}


class Tienda:
    def __init__(self, **ofertas):
        self.ofertas = {k[1:]: v for k, v in ofertas.items()}

    def oferta(self, appid):
        return self.ofertas.get(appid)


class Rastro(Tienda):
    def __init__(self, leida=True, **o):
        super().__init__(**o)
        self.leida = leida


def en(precio):
    return {"tienda": "Eneba", "precio": precio, "url": "https://www.eneba.com/steam-x", "region": "Europa",
            "afiliado": "https://www.eneba.com/steam-x?af_id=chollosgamer"}


def tarjeta(app=10, precio=999, inicial=1999, desc=50, o=None, fin=FIN, reventa=True):
    t = T.nueva({"nombre": "Juego & Cía", "steam": app, "ficha": "/requisitos/x/"},
                {"final": precio, "inicial": inicial, "desc": desc}, o or ig(600), fin, "/x.webp")
    if reventa:
        t = T.RE_FILA.sub(lambda m: REVENTA if "precio-reventa" in m.group(1) else m.group(0), t)
    return t


def pagina(*ts, fecha="2026-12-21"):
    return ('<!-- <section id="ofertas"> <div class="oferta" data-caduca="x"> -->\n<section id="ofertas">\n'
            f'<p>Precios comprobados: <time datetime="{fecha}">21 dic 2026</time></p>\n'
            '      <div class="rejilla-ofertas rejilla-alineada">\n' + "".join(f"        {t}\n" for t in ts)
            + '      </div>\n</section>\n<section id="otra"><div class="oferta" data-caduca="2020-01-01T00:00:00+01:00"></div></section>')


def st(final=999, inicial=1999, desc=50):
    return {"final": final, "inicial": inicial, "desc": desc}


def det(final=999, desc=50, fin=FIN, resenas=50000, positivas=90):
    return {"final": final, "desc": desc, "fin": fin, "resenas": resenas, "positivas": positivas}


def correr(s, steam, detalles, tienda, juegos=(), ahora=AHORA, eneba=Rastro(False)):
    antes, M.MINIMO = M.MINIMO, (1 if not juegos else 3)
    try:
        return M.ejecutar({r: s for r in M.PAGINAS}, list(juegos), steam, detalles, [tienda], eneba, ahora)
    finally:
        M.MINIMO = antes


class Pruebas(unittest.TestCase):
    def una(self, s):
        (a, b), = T.tarjetas(s)
        return s[a:b]

    def test_cambia_precio_y_mueve_el_sello(self):
        r, inf = correr(pagina(tarjeta()), {"10": st(799, 1999, 60)}, {"10": det(799, 60)}, Tienda(_10=ig(400)))
        t = self.una(r[M.PC])
        d = T.leer(t)
        self.assertEqual((d["steam"], d["tienda_precio"], d["reventa"]), (799, 400, 450))
        self.assertEqual(t.count("sello-chollazo"), 1)
        self.assertIn('precio-fila precio-tienda chollazo"', t)
        self.assertIn("-60%</span>", t)
        self.assertIn("Te ahorras unos 3,49 €", t)
        self.assertIn('data-visto="2026-12-21"', t)
        self.assertIn('<time datetime="2026-12-22">22 dic 2026</time>', r[M.PC])
        self.assertTrue(inf.importante)

    def test_repetir_no_cambia_nada(self):
        args = {"10": st()}, {"10": det()}, Tienda(_10=ig(450))
        r, _ = correr(pagina(tarjeta()), *args)
        otra, inf = correr(r[M.PC], *args)
        self.assertEqual(otra[M.PC], r[M.PC])
        self.assertFalse(inf.importante)

    def test_centimos_no_abren_pr(self):
        _, inf = correr(pagina(tarjeta()), {"10": st()}, {"10": det()}, Tienda(_10=ig(610)))
        self.assertIn("Juego & Cía", inf.precios)
        self.assertFalse(inf.importante)

    def test_no_se_quita_antes_de_caducar(self):
        justo = FIN - dt.timedelta(minutes=1)
        r, _ = correr(pagina(tarjeta()), {"10": st()}, {"10": det()}, Tienda(_10=ig(600)), ahora=justo)
        self.assertEqual(len(T.tarjetas(r[M.PC])), 1)
        r, _ = correr(pagina(tarjeta()), {"10": st()}, {"10": det()}, Tienda(_10=ig(600)), ahora=FIN)
        self.assertEqual(len(T.tarjetas(r[M.PC])), 0)
        self.assertIn('id="otra"><div class="oferta"', r[M.PC])

    def test_rebaja_terminada_exige_dos_lecturas(self):
        sin = {"10": st(1999, 1999, 0)}
        r, _ = correr(pagina(tarjeta()), sin, {}, Tienda())
        self.assertEqual(r[M.PC], pagina(tarjeta()))
        r, inf = correr(pagina(tarjeta()), sin, {"10": det(1999, 0, None)}, Tienda())
        self.assertEqual(len(T.tarjetas(r[M.PC])), 0)
        self.assertIn("Juego & Cía", inf.quitadas)

    def test_steam_no_contesta(self):
        r, inf = correr(pagina(tarjeta()), {}, {}, Tienda(_10=ig(1)))
        self.assertEqual(r[M.PC], pagina(tarjeta()))
        self.assertTrue(inf.revisar)

    def test_tienda_agotada_ilegible_o_imposible(self):
        args = {"10": st()}, {"10": det()}
        t = self.una(correr(pagina(tarjeta()), *args, Tienda(_10=ig(600, False)))[0][M.PC])
        self.assertIn("agotado en Instant Gaming", t)
        self.assertNotIn("igr=", t)
        for tienda in (Tienda(), Tienda(_10=ig(100))):
            r, inf = correr(pagina(tarjeta()), *args, tienda)
            self.assertEqual(T.leer(self.una(r[M.PC]))["tienda_precio"], 600)
            self.assertIn('precio-tienda" data-visto="2026-12-21"', self.una(r[M.PC]))
            self.assertTrue(inf.revisar)
        r, _ = correr(r[M.PC], *args, Tienda(_10=ig(610)))
        self.assertNotIn('precio-tienda" data-visto', r[M.PC])

    def test_fecha_no_avanza_si_falta_steam(self):
        r, _ = correr(pagina(tarjeta(), tarjeta(app=20)), {"10": st()}, {"10": det()}, Tienda(_10=ig(600)))
        self.assertIn('<time datetime="2026-12-21">', r[M.PC])

    def test_reventa_vieja_pierde_el_sello(self):
        r, inf = correr(pagina(tarjeta(), fecha="2026-12-10"), {"10": st()}, {"10": det()}, Tienda(_10=ig(600)))
        t = self.una(r[M.PC])
        self.assertIn("Precio visto el 10 dic.", t)
        self.assertIn('precio-tienda chollazo"', t)
        self.assertTrue(any("Reventa" in k for k in inf.revisar))

    def test_mas_barato_si_no_llega_al_50(self):
        t = tarjeta(precio=1799, desc=10, o=ig(1500), reventa=False)
        r, _ = correr(pagina(t), {"10": st(1799, 1999, 10)}, {"10": det(1799, 10)}, Tienda(_10=ig(1500)))
        t = self.una(r[M.PC])
        self.assertIn("sello-barato", t)
        self.assertNotIn("sello-chollazo", t)
        self.assertIn("sello-chollazo", self.una(r[M.MINIMOS]))

    def test_eneba(self):
        args = {"10": st()}, {"10": det()}, Tienda(_10=ig(600))
        # Reventa reciente a 4,50 €: Eneba a 4,00 € no compensa contando su comisión; a 3,00 € sí.
        self.assertIn("K4G", self.una(correr(pagina(tarjeta()), *args, eneba=Rastro(_10=en(400)))[0][M.PC]))
        r, inf = correr(pagina(tarjeta()), *args, eneba=Rastro(_10=en(300)))
        t = self.una(r[M.PC])
        d = T.leer(t)
        self.assertEqual((d["reventa_tienda"], d["reventa"], d["reventa_visto"]), ("Eneba", 300, None))
        self.assertIn("eneba.com/steam-x?af_id=chollosgamer", t)
        self.assertIn('precio-reventa chollazo"', t)
        self.assertEqual(correr(r[M.PC], *args, eneba=Rastro(_10=en(300)))[0][M.PC], r[M.PC])
        # Si otro día el catálogo no se puede leer, el precio se fecha; si se agota, se dice.
        self.assertIn('data-visto="2026-12-22"', correr(r[M.PC], *args, eneba=Rastro(False))[0][M.PC])
        t = self.una(correr(r[M.PC], *args, eneba=Rastro(_99=en(1)))[0][M.PC])
        self.assertIn("Eneba no tiene clave de Steam para España", t)
        self.assertNotIn("af_id", t)
        # Con la reventa vieja entra Eneba, pero el sello es de quien gana con la comisión contada.
        t = self.una(correr(pagina(tarjeta(), fecha="2026-12-10"), *args, eneba=Rastro(_10=en(550)))[0][M.PC])
        self.assertIn("Reventa · Eneba", t)
        self.assertIn('precio-tienda chollazo"', t)

    def test_catalogo_de_eneba(self):
        filas = [("Dredge (PC) Steam Key EUROPE", "europe", "in stock", "5.37 EUR"),
                 ("Dredge Steam Key (PC) GLOBAL", "global", "in stock", "5.36 EUR"),
                 ("Dredge (PC) Steam Key ROW", "row", "in stock", "1.00 EUR"),
                 ("Dredge (PC) Steam Key LATAM", "latam", "in stock", "1.00 EUR"),
                 ("Dredge - The Pale Reach (DLC) (PC) Steam Key EUROPE", "europe", "in stock", "1.00 EUR"),
                 ("Dredge Deluxe Edition (PC) Steam Key EUROPE", "europe", "in stock", "1.00 EUR"),
                 ("Dredge XBOX LIVE Key EUROPE", "europe", "in stock", "1.00 EUR"),
                 ("Dredge Steam Key EUROPE", "europe", "out of stock", "0.00 EUR"),
                 ("Dredge Steam Key EUROPE", "europe", "in stock", "1.00 USD")]
        csv = "id, title, link, availability, price, region\n" + "".join(
            f'x,"{t}",https://www.eneba.com/x?af_id=a&currency=EUR,"{s}","{p}",{r}\n' for t, r, s, p in filas)
        e = F.Eneba({"1": "DREDGE", "2": "Otro"}, lambda: io.StringIO(csv))
        self.assertTrue(e.leida)
        self.assertEqual((e.oferta("1")["precio"], e.oferta("1")["region"], e.oferta("2")), (536, "Global", None))

    def test_instant_gaming_solo_euros(self):
        pie = '<meta itemprop="availability" content="https://schema.org/InStock" />'
        self.assertEqual(F.leer_ig('<meta itemprop="price" content="35.34" data-price-eur="32.99" />' + pie), (3299, True))
        self.assertIsNone(F.leer_ig('<meta itemprop="price" content="35.34" />' + pie))

    def test_nuevas(self):
        juegos = [{"id": str(a), "nombre": f"J{a}", "steam": a} for a in (10, 20, 30, 40, 50, 60, 70)]
        steam = {str(j["steam"]): st() for j in juegos}
        d = {a: det() for a in steam}
        d["20"] = det(resenas=9000)
        d["30"] = det(resenas=900000)
        d["40"] = det(fin=None)
        d["50"] = det(fin=AHORA + dt.timedelta(hours=5))
        d["60"] = det(final=123)
        r, inf = correr(pagina(tarjeta()), steam, d, Tienda(_10=ig(600), _20=ig(700), _30=ig(1200), _40=ig(1), _50=ig(1), _60=ig(1)), juegos)
        # /pc/ deja el orden de entrada; la portada va de más a menos ahorro frente a Steam.
        for p, orden in ((M.PC, ["10", "30", "20"]), (M.PORTADA, ["10", "20", "30"])):
            self.assertEqual([T.appid(r[p][a:b]) for a, b in T.tarjetas(r[p])], orden)
        self.assertEqual(len(T.tarjetas(r[M.MINIMOS])), 1)
        a, b = T.tarjetas(r[M.PC])[1]
        t = r[M.PC][a:b]
        self.assertIn("aquí gana Steam", t)
        self.assertIn("Sin comprobar", t)
        self.assertEqual(len(T.RE_FILA.findall(t)), 3)

    def test_lista_de_datos_estructurados(self):
        ld = ('<script type="application/ld+json">{"mainEntity":{"@type":"ItemList","numberOfItems":1,"itemListElement":'
              '[{"@type":"ListItem","position":1,"name":"Viejo","url":"https://x/#ofertas"}]}}</script>')
        otro = '<script type="application/ld+json">{"@type": "WebSite"}</script>'
        s = T.poner_lista(ld + otro + pagina(tarjeta(), tarjeta(app=20)))
        self.assertIn('"numberOfItems":2', s)
        self.assertIn('"name":"Juego & Cía","url":"https://x/#ofertas"', s)
        self.assertNotIn("Viejo", s)
        self.assertIn(otro, s)

    def test_steam_fecha_y_resenas(self):
        x = F.leer_articulo({"appid": 1, "best_purchase_option": {"final_price_in_cents": "499", "discount_pct": 75,
                             "active_discounts": [{"discount_end_date": 1799085600}]},
                             "reviews": {"summary_filtered": {"review_count": 10, "percent_positive": 90}}})
        self.assertEqual((x["fin"].isoformat(), x["final"], x["desc"]), ("2027-01-04T19:00:00+01:00", 499, 75))
        self.assertIsNone(F.leer_articulo({"appid": 1})["fin"])

    def test_loaded(self):
        x = {"Url": "https://go.loaded.com/c/1/2/3?u=https%3A%2F%2Fwww.loaded.com%2Fgod-of-war-pc-steam%3Fa%3D1",
             "Currency": "EUR", "CurrentPrice": "14.39", "StockAvailability": "InStock"}
        o = F.leer_articulo_loaded(x)
        self.assertEqual((o["precio"], o["stock"], o["url"]), (1439, True, "https://www.loaded.com/god-of-war-pc-steam"))
        self.assertIsNone(F.leer_articulo_loaded(dict(x, Currency="USD")))
        self.assertIsNone(F.leer_articulo_loaded(dict(x, Url="https://www.loaded.com/god-of-war-ps5")))
        lo = F.Loaded({}, {"1": "God of War™", "2": "God of War Ragnarök"})
        lo.catalogo = {o["url"]: o}
        self.assertEqual(lo.oferta("1"), o)
        self.assertIsNone(lo.oferta("2"))

    def test_loaded_catalogo_real(self):
        """El catálogo mete el idioma en la dirección, y la región al final."""
        def leer(ruta, precio):
            return F.leer_articulo_loaded({"Url": "https://www.loaded.com/es_es/" + ruta, "Currency": "EUR",
                                           "CurrentPrice": precio, "StockAvailability": "InStock"})
        spider, eu = leer("marvel-s-spider-man-2-pc-steam-ww", "29.79"), leer("marvel-s-spider-man-2-pc-steam-eu", "28.79")
        self.assertEqual(spider["url"], "https://www.loaded.com/marvel-s-spider-man-2-pc-steam-ww")
        self.assertEqual(eu["detalle"], "Clave de Steam, Europa.")
        for otra in ("spider-man-2-pc-steam-us", "spider-man-2-pc-dlc-steam", "spider-man-2-pc-steam-cd-key", "spider-man-2-pc"):
            self.assertIsNone(leer(otra, "9.99"))
        lo = F.Loaded({"2": spider["url"]}, {"1": "Marvel’s Spider-Man 2", "3": "Marvel's Spider-Man"})
        lo.catalogo = {o["url"]: o for o in (spider, eu)}
        self.assertEqual(lo.oferta("1"), eu)       # la más barata de las dos
        self.assertEqual(lo.oferta("2"), spider)   # la que ya está publicada manda
        self.assertIsNone(lo.oferta("3"))

    def test_loaded_un_trozo_no_es_el_juego(self):
        def poner(ruta, articulo):
            return F.leer_articulo_loaded({"Url": "https://www.loaded.com/" + ruta, "Currency": "EUR", "Name": articulo,
                                           "CurrentPrice": "1.29", "StockAvailability": "InStock"})
        piezas = [poner("juego-pc-steam", "Juego - Episode One PC"), poner("otro-pc-steam", "Otro PC (Europe)"),
                  poner("season-pass-pc-steam", "Season Pass PC"),
                  poner("resident-evil-revelations-2-pc-steam-ww", "")]
        lo = F.Loaded({}, {"1": "Juego", "2": "Otro", "3": "Season Pass", "4": "Resident Evil Revelations 2"})
        lo.catalogo = {o["url"]: o for o in piezas}
        self.assertIsNone(lo.oferta("1"))            # es solo un episodio
        self.assertEqual(lo.oferta("2"), piezas[1])
        self.assertEqual(lo.oferta("3"), piezas[2])  # la palabra está en el nombre del juego
        self.assertIsNone(lo.oferta("4"))            # apuntado a mano: es el episodio 1


class PruebasDesglose(unittest.TestCase):
    def test_cuadrito_calcula_y_no_rompe_la_lectura(self):
        h = T.total_con_desglose("K4G", 1622, "DEALSGG", 18, 177)
        self.assertIn("<b>16,22 €</b>", h)
        self.assertIn("<b>13,30 €</b>", h)
        self.assertIn("<b>+1,77 €</b>", h)
        self.assertIn("<strong>desde 15,07 €</strong>", h)
        fila = f'<span class="precio">desde <strong>13,00 €</strong></span>\n{h}\n<small>x</small>'
        self.assertEqual(T._total(fila), 1507)


if __name__ == "__main__":
    unittest.main()
