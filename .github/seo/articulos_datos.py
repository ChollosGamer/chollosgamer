#!/usr/bin/env python3
"""Genera 3 artículos a partir de los requisitos oficiales de js/lo-mueve-datos.js (RAM, disco).
Uso (raíz del repo): python3 .github/seo/articulos_datos.py
Los datos son los que ya publican las fichas /requisitos/; si se añaden juegos, vuelve a ejecutarlo."""
import json, html, os, re, sys, datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "precios"))
import comparar
J = list(comparar.juegos().values())
PUBLICADO = "2026-12-19"
_d = datetime.date.today()
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
HOY, FECHA = _d.isoformat(), f"{_d.day} de {MESES[_d.month - 1]} de {_d.year}"
e = lambda s: html.escape(s, quote=True)
cab = open("articulos/juegos-pc-portatil-flojo.html", encoding="utf8").read()
HEAD_NAV = cab[cab.index('<body>'):cab.index('<article')]
PIE = cab[cab.index('</article>') + len('</article>'):]
CSS_TABLA = ""

def fila(g):
    gr = g["min"]["txt"][-1] if g["min"].get("txt") else "—"
    return f'<tr><td><a href="{g["ficha"]}">{e(g["nombre"])}</a></td><td>{comparar.gb(g["disco"]) if g["disco"] else "No lo indica"}</td><td>{comparar.gb(g["min"]["ram"])}</td><td>{e(gr)}</td></tr>'

def tabla(lista):
    return ('<div class="tabla-scroll"><table class="tabla-comparar"><thead><tr><th>Juego</th><th>Disco</th><th>RAM mínima</th><th>Gráfica mínima (oficial)</th></tr></thead><tbody>'
            + "".join(fila(g) for g in lista) + '</tbody></table></div>')

def articulo(slug, titulo, desc, h1, intro, extra_antes, lista, extra_despues, faq):
    url = f"https://chollosgamer.es/articulos/{slug}.html"
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": titulo, "description": desc,
          "image": "https://chollosgamer.es/img/compartir.png", "dateModified": HOY, "datePublished": PUBLICADO, "inLanguage": "es-ES",
          "mainEntityOfPage": url, "author": {"@type": "Organization", "name": "ChollosGamer", "url": "https://chollosgamer.es/"},
          "publisher": {"@type": "Organization", "name": "ChollosGamer", "logo": {"@type": "ImageObject", "url": "https://chollosgamer.es/img/icono-180.png"}}}
    ldf = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    faqh = "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in faq)
    head = f'''<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(titulo)}</title>
  <meta name="description" content="{e(desc)}">
  <!-- meta-comun -->
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' data: https://chollosgamer.goatcounter.com; style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta name="theme-color" content="#0b1533">
  <link rel="icon" href="/favicon.ico" sizes="48x48">
  <link rel="icon" href="/favicon-192.png" type="image/png" sizes="192x192">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="../img/icono-180.png">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="ChollosGamer">
  <meta property="og:locale" content="es_ES">
  <meta property="og:title" content="{e(titulo)}">
  <meta property="og:description" content="{e(desc)}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="https://chollosgamer.es/img/compartir.png">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:site" content="@ChollosGamerES">
  <script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
  <script type="application/ld+json">{json.dumps(ldf, ensure_ascii=False)}</script>
  <script src="/js/visitas.js" defer></script>
  <script src="/js/navidad.js"></script>
  <!-- /meta-comun -->
  <link rel="stylesheet" href="../css/estilo.css">
</head>
'''
    cuerpo = f'''<article class="articulo">
    <h1>{e(h1)}</h1>
    <p class="meta">Guía · PC · Actualizado el {FECHA}</p>
    {intro}
    {extra_antes}
    {tabla(lista)}
    {extra_despues}
    <h2>Preguntas frecuentes</h2>
    {faqh}
    <p class="meta">Los datos son los requisitos que publica cada juego en su tienda oficial, comprobados en diciembre de 2026. Los requisitos pueden cambiar con los parches: pulsa en cada juego para ver su ficha completa y comprobar si tu PC lo mueve.</p>
    <aside class="relacionados">
      <h2>Sigue leyendo</h2>
      <ul>
        <li><a href="/lo-mueve-mi-pc/">¿Lo mueve mi PC? Compruébalo con tus piezas</a></li>
        <li><a href="/articulos/juegos-pc-portatil-flojo.html">8 juegos buenos y baratos para un PC o portátil flojo</a></li>
        <li><a href="/articulos/juegos-pc-menos-5-euros.html">Juegos de PC por menos de 5 €</a></li>
        <li><a href="/requisitos/">Fichas de requisitos de todos los juegos</a></li>
      </ul>
    </aside>
  </article>'''
    open(f"articulos/{slug}.html", "w", encoding="utf8").write(head + HEAD_NAV + cuerpo + PIE)
    return slug, titulo, desc

n = len(J)
ram4 = sorted([g for g in J if g["min"]["ram"] <= 4], key=lambda g: g["nombre"].lower())
disco10 = sorted([g for g in J if 0 < (g["disco"] or 0) <= 10], key=lambda g: g["nombre"].lower())
pesados = sorted([g for g in J if g["disco"] is not None and g["disco"] >= 100], key=lambda g: -g["disco"])
res = []
res.append(articulo("juegos-que-piden-poca-ram",
    f"{len(ram4)} juegos de PC que funcionan con solo 4 GB de RAM",
    f"Lista de {len(ram4)} juegos de PC cuyos requisitos oficiales piden 4 GB de RAM o menos, con disco y gráfica mínima de cada uno.",
    f"{len(ram4)} juegos de PC que funcionan con solo 4 GB de RAM",
    f'<p>Si tu portátil o tu PC es antiguo y solo tiene <strong>4 GB de RAM</strong>, todavía puedes jugar a mucho. De los {n} juegos que tenemos en nuestras fichas, <strong>{len(ram4)}</strong> piden 4 GB o menos como mínimo oficial. Aquí tienes la lista completa con el espacio que ocupan y la gráfica mínima que piden.</p>',
    '<h2>Antes de instalar nada</h2><ul><li><strong>La RAM no es lo único.</strong> Mira también la gráfica mínima de la última columna: con gráficos integrados solo irán los juegos más ligeros.</li><li><strong>Cierra el navegador</strong> mientras juegas: con 4 GB, Chrome con varias pestañas se come buena parte de la memoria.</li><li><strong>Si el disco es un HDD,</strong> los juegos tardarán más en cargar, pero funcionan igual.</li></ul><h2>La lista</h2>',
    ram4,
    '<p>¿Te sobra algo de RAM? Hay <strong>más juegos</strong> que piden 8 GB: compruébalo en la ficha de cada uno o con la herramienta <a href="/lo-mueve-mi-pc/">¿Lo mueve mi PC?</a>.</p>',
    [("¿Se puede ampliar la RAM?", "En la mayoría de PCs de sobremesa sí, y suele ser barato. En portátiles depende del modelo: algunos la llevan soldada. Mira el modelo exacto antes de comprar."),
     ("¿Cuánta RAM hace falta hoy para jugar?", f"Para los juegos más exigentes, 16 GB es lo recomendable. Pero {len(ram4)} de los {n} juegos de nuestras fichas piden solo 4 GB o menos como mínimo oficial.")]))
res.append(articulo("juegos-que-ocupan-poco-disco",
    f"{len(disco10)} juegos de PC que ocupan 10 GB o menos",
    f"{len(disco10)} juegos de PC que ocupan 10 GB o menos según sus requisitos oficiales. Ideal si tienes poco espacio en el disco duro o en el SSD.",
    f"{len(disco10)} juegos de PC que ocupan 10 GB o menos",
    f'<p>Un solo juego grande puede llenarte el SSD. Si tienes poco espacio, estos son los <strong>{len(disco10)} juegos</strong> (de los {n} de nuestras fichas) que piden <strong>10 GB o menos</strong> de espacio según sus requisitos oficiales. Muchos son de los mejores indies y funcionan en PCs modestos.</p>',
    '<h2>Consejos para ahorrar espacio</h2><ul><li><strong>Mueve juegos entre discos:</strong> en Steam, en Propiedades del juego, Archivos instalados, puedes moverlo a otra unidad sin reinstalarlo.</li><li><strong>Desinstala sin miedo:</strong> tus partidas guardadas van a la nube de Steam en la mayoría de juegos y tu biblioteca no se pierde.</li><li><strong>Un SSD de 1 TB</strong> aguanta unos 100 juegos de esta lista; con juegos grandes, solo 10 o 15.</li></ul><h2>La lista</h2>',
    disco10,
    '<p>¿Buscas lo contrario? Mira <a href="/articulos/juegos-que-mas-pesan-en-pc.html">los juegos que más ocupan</a>.</p>',
    [("¿Qué hago si no me cabe un juego?", "Libera espacio desinstalando lo que no uses, mueve juegos a otro disco o compra un SSD adicional. En Steam puedes mover un juego sin reinstalarlo."),
     ("¿El espacio que pide el juego es el real?", "Es el que indica la tienda oficial. Con parches y contenido adicional puede crecer, así que deja un margen libre.")]))
res.append(articulo("juegos-que-mas-pesan-en-pc",
    f"Los {len(pesados)} juegos de PC que más ocupan (de {pesados[-1]['disco']} a {pesados[0]['disco']} GB)",
    f"Los {len(pesados)} juegos de PC que piden 100 GB o más de espacio según sus requisitos oficiales, ordenados de mayor a menor.",
    f"Los {len(pesados)} juegos de PC que más ocupan",
    f'<p>Algunos juegos necesitan más de <strong>100 GB</strong> libres. De los {n} juegos de nuestras fichas, <strong>{len(pesados)}</strong> llegan a esa cifra según sus requisitos oficiales; el que más pide es <a href="{pesados[0]["ficha"]}">{e(pesados[0]["nombre"])}</a> con <strong>{pesados[0]["disco"]} GB</strong>. Aquí los tienes ordenados de mayor a menor.</p>',
    '<h2>Qué tener en cuenta</h2><ul><li><strong>Descarga grande, tiempo grande:</strong> con 100 Mbps, 100 GB tardan más de 2 horas. Empieza la descarga antes de irte a dormir.</li><li><strong>Mejor en SSD:</strong> estos juegos cargan mucho más rápido en un SSD, y varios lo recomiendan en sus requisitos.</li><li><strong>Comprueba antes de comprar:</strong> mira si tu PC tiene espacio y si lo mueve en la ficha de cada juego.</li></ul><h2>La lista</h2>',
    pesados,
    '<p>¿Poco espacio? Mira <a href="/articulos/juegos-que-ocupan-poco-disco.html">los juegos que ocupan 10 GB o menos</a>.</p>',
    [("¿Por qué ocupan tanto?", "Texturas en alta resolución, audio sin comprimir y mucho contenido. Algunos juegos incluyen además varios idiomas que ocupan espacio aunque no los uses."),
     ("¿Puedo instalar solo parte del juego?", "Depende del juego. Algunos permiten descargar solo ciertos idiomas o paquetes de texturas; en Steam se gestiona en las propiedades del juego.")]))
# sitemap
s = open("sitemap.xml", encoding="utf8").read()
for slug, t, d in res:
    u = f"https://chollosgamer.es/articulos/{slug}.html"
    if u not in s:
        s = s.replace("</urlset>", f"  <url><loc>{u}</loc><lastmod>{HOY}</lastmod></url>\n</urlset>")
open("sitemap.xml", "w", encoding="utf8").write(s)
# buscador
b = json.load(open("buscar/indice.json", encoding="utf8"))
have = {x["u"]: x for x in b}
for slug, t, d in res:
    u = f"/articulos/{slug}.html"
    if u in have:
        have[u].update(t=t, d=d)
    if u not in have:
        b.append({"t": t, "u": u, "d": d, "k": "Guía", "b": "juegos pc requisitos ram disco espacio gb"})
json.dump(b, open("buscar/indice.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
# títulos en el índice de guías y en los enlaces de otras guías (llevan el número de juegos)
for f in ("articulos/index.html", "articulos/como-saber-que-pc-tengo.html"):
    a = open(f, encoding="utf8").read()
    for slug, t, d in res:
        a = re.sub(rf'(<a href="{slug}\.html">)[^<]+(</a>)', lambda m: m.group(1) + e(t) + m.group(2), a)
        a = re.sub(rf'(/articulos/{slug}\.html","name":")[^"]*', lambda m: m.group(1) + t, a)
    open(f, "w", encoding="utf8").write(a)
print([r[0] for r in res], len(ram4), len(disco10), len(pesados))
