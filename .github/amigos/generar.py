#!/usr/bin/env python3
"""Regenera /juegos-multijugador/ a partir de las ofertas de /pc/ marcadas con data-amigos.
Uso (desde la raíz del repo): python3 .github/amigos/generar.py
Para añadir una oferta nueva: en pc/index.html pon data-amigos="1" en su <div class="oferta"> y
<span class="etiqueta-amigos">👥 Cooperativo · 1-4</span> dentro de .oferta-portada; luego ejecuta este script."""
import re, datetime, json, html
pc = open("pc/index.html", encoding="utf8").read()
# tarjetas: cada .oferta empieza en '<div class="oferta"' y la siguiente empieza igual (o acaba la rejilla)
ini = pc.index('<div class="rejilla-ofertas rejilla-alineada">')
fin = pc.index('<p class="vacio-ofertas"', ini)
bloque = pc[ini:fin]
partes = re.split(r'(?=\n\s*<div class="oferta")', bloque)
tarjetas = [t for t in partes[1:] if 'data-amigos="1"' in t.split('>', 1)[0]]
# la última parte arrastra el cierre de la rejilla: quitarlo
tarjetas = [re.sub(r'\s*</div>\s*$', '', t) + '\n' if t is tarjetas[-1] else t for t in tarjetas]
nombres = [html.unescape(re.search(r'<h3>([^<]*)</h3>', t).group(1)) for t in tarjetas]
cab = pc[pc.index('<body>'):pc.index('<main')]
pie = pc[pc.index('</main>'):]
hoy = datetime.date.today().isoformat()
titulo = "Juegos para jugar con amigos baratos en PC: ofertas de hoy"
desc = "Ofertas de juegos multijugador y cooperativos en PC para jugar con amigos, con Steam, Instant Gaming y reventa comparados y el chollazo marcado."
ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": titulo, "description": desc,
      "image": "https://chollosgamer.es/img/compartir.png", "dateModified": hoy, "inLanguage": "es-ES",
      "mainEntityOfPage": "https://chollosgamer.es/juegos-multijugador/",
      "author": {"@type": "Organization", "name": "ChollosGamer", "url": "https://chollosgamer.es/"},
      "publisher": {"@type": "Organization", "name": "ChollosGamer", "logo": {"@type": "ImageObject", "url": "https://chollosgamer.es/img/icono-180.png"}},
      "mainEntity": {"@type": "ItemList", "name": "Ofertas de juegos para jugar con amigos", "numberOfItems": len(nombres),
                     "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "url": "https://chollosgamer.es/juegos-multijugador/#ofertas"} for i, n in enumerate(nombres)]}}
bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
    {"@type": "ListItem", "position": 1, "name": "Inicio", "item": "https://chollosgamer.es/"},
    {"@type": "ListItem", "position": 2, "name": "Juegos de PC y Steam", "item": "https://chollosgamer.es/pc/"},
    {"@type": "ListItem", "position": 3, "name": "Juegos para jugar con amigos", "item": "https://chollosgamer.es/juegos-multijugador/"}]}
head = pc[:pc.index('<title>')]
meta = pc[pc.index('<!-- meta-comun -->'):pc.index('</head>')]
meta = re.sub(r'<link rel="canonical"[^>]*>', '<link rel="canonical" href="https://chollosgamer.es/juegos-multijugador/">', meta)
meta = re.sub(r'<meta property="og:url"[^>]*>', '<meta property="og:url" content="https://chollosgamer.es/juegos-multijugador/">', meta)
meta = re.sub(r'<meta property="og:title"[^>]*>', f'<meta property="og:title" content="{titulo}">', meta)
meta = re.sub(r'<meta property="og:description"[^>]*>', f'<meta property="og:description" content="{desc}">', meta)
meta = re.sub(r'<script type="application/ld\+json">.*?</script>', '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False, separators=(",", ":")) + '</script>\n  <script type="application/ld+json">' + json.dumps(bc, ensure_ascii=False, separators=(",", ":")) + '</script>', meta, count=1, flags=re.S)
head = head.replace('<!-- meta-comun -->', '')
out = f'''{head}<title>{titulo}</title>
  <meta name="description" content="{desc}">
  {meta}</head>
{cab}<main class="contenedor pagina-categoria">
    <nav class="migas" aria-label="Estás en"><a href="/">Inicio</a> › <a href="/pc/">Juegos de PC y Steam</a> › <span>Juegos para jugar con amigos</span></nav>
    <h1 class="titulo-categoria">Juegos baratos para jugar con amigos</h1>
    <p class="intro-categoria">Las ofertas de PC de esta semana que se pueden jugar en grupo: cooperativos, online y de sofá. Cada una dice de un vistazo cuántos jugadores admite, para que no tengas que mirar ficha por ficha. Recuerda que, en la mayoría, <strong>cada jugador necesita su propia copia</strong>: multiplica el precio por el número de amigos antes de decidir.</p>
    <section id="ofertas" class="ofertas-semana" aria-labelledby="titulo-ofertas">
      <h2 class="titulo-seccion" id="titulo-ofertas">Ofertas multijugador de esta semana</h2>
      <p class="ofertas-intro"><strong>Cooperativo</strong>: juegas con tus amigos contra el juego. <strong>Online</strong>: partidas con otros jugadores por internet. <strong>Sofá</strong>: varios jugadores en la misma pantalla. Precio en la tienda oficial frente al más barato en Instant Gaming y tiendas de reventa; el <span class="sello-chollazo">Chollazo</span> solo sale cuando está en su mínimo histórico o con un 50 % de descuento o más. Mira siempre el total final antes de pagar. <a href="/como-comprobamos-los-precios.html">Cómo comprobamos los precios</a>.</p>
      <p class="ofertas-nota aviso-comision"><strong>Ojo con la reventa:</strong> las tiendas de claves suelen sumar una comisión de pago al final de la compra. Debajo de cada precio de reventa verás el total pagando con tarjeta.</p>
      <small class="credito-imagen">Carátulas: Steam. Pertenecen a sus editoras.</small>
      <div class="rejilla-ofertas rejilla-alineada">
{"".join(tarjetas).strip(chr(10))}
      </div>
      <p class="vacio-ofertas" hidden></p>
      <p class="ver-mas-ofertas"><a class="boton boton-principal" href="/pc/#ofertas">Ver todas las ofertas de PC</a> <a class="boton boton-secundario" href="/lo-mueve-mi-pc/">¿Lo mueve tu PC?</a></p>
    </section>
  {pie}'''
out = out.replace('<link rel="stylesheet" href="../css/estilo.css">', '<link rel="stylesheet" href="../css/estilo.css">')
# si las ofertas son las mismas, conserva la fecha que tenía (también en el sitemap)
viejo = open("juegos-multijugador/index.html", encoding="utf8").read()
rejilla = lambda t: t[t.index('<div class="rejilla-ofertas'):t.index('<p class="vacio-ofertas"')]
fecha = re.search(r'"dateModified":"([^"]*)"', viejo)
if fecha and rejilla(viejo) == rejilla(out):
    out = out.replace(f'"dateModified":"{hoy}"', fecha.group(0))
    hoy = fecha.group(1)
open("juegos-multijugador/index.html", "w", encoding="utf8").write(out)
# sitemap
s = open("sitemap.xml", encoding="utf8").read()
url = "https://chollosgamer.es/juegos-multijugador/"
if url not in s:
    s = s.replace('  <url><loc>https://chollosgamer.es/pc/</loc>', f'  <url><loc>{url}</loc><lastmod>{hoy}</lastmod></url>\n  <url><loc>https://chollosgamer.es/pc/</loc>', 1)
else:
    s = re.sub(r'(<loc>' + re.escape(url) + r'</loc><lastmod>)[^<]*', r'\g<1>' + hoy, s)
open("sitemap.xml", "w", encoding="utf8").write(s)
print(len(nombres), "ofertas:", ", ".join(nombres))
