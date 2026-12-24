#!/usr/bin/env python3
"""Comprobador diario de ChollosGamer.
- Enlaces internos rotos (href/src a páginas o archivos que no existen en el repo): hace fallar el trabajo.
- Ofertas caducadas que siguen en el HTML (data-caduca pasado): aviso (se ocultan solas, pero conviene cambiarlas).
- Páginas del sitemap que no existen: hace fallar el trabajo.
- SEO básico (aviso): título de más de 65 caracteres, descripción de más de 160 o que falte, canonical que no es la propia URL
  y páginas indexables que no están en el sitemap.
- Páginas que solo redirigen a otra (meta refresh): no cuentan para el SEO, pero avisa si su destino y su canonical no coinciden,
  si siguen en el sitemap o si alguna página las enlaza.
Solo lee los archivos del repositorio; no visita ninguna web."""
import os, re, sys, html
from datetime import datetime, timezone
from urllib.parse import urlparse, unquote

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
IGNORAR = {'.git', '.github', 'node_modules'}
rotos, caducadas, seo = [], [], []
redirigen, enlaces = {}, []

def existe(ruta_web):
    p = unquote(ruta_web.split('#')[0].split('?')[0])
    if not p or p == '/': return True
    f = os.path.join(RAIZ, p.lstrip('/'))
    if p.endswith('/'): return os.path.isfile(os.path.join(f, 'index.html'))
    return os.path.isfile(f) or os.path.isfile(os.path.join(f, 'index.html'))

ahora = datetime.now(timezone.utc)
paginas, indexables = [], []
for d, ds, fs in os.walk(RAIZ):
    ds[:] = [x for x in ds if x not in IGNORAR]
    for f in fs:
        if f.endswith('.html'): paginas.append(os.path.join(d, f))

for pag in sorted(paginas):
    rel = '/' + os.path.relpath(pag, RAIZ).replace(os.sep, '/')
    base = rel.rsplit('/', 1)[0] + '/'
    s = open(pag, encoding='utf-8').read()
    s_sin_comentarios = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    for attr, url in re.findall(r'\b(href|src)="([^"]*)"', s_sin_comentarios):
        url = html.unescape(url)
        if not url or url.startswith(('#', 'mailto:', 'tel:', 'data:', 'javascript:')): continue
        u = urlparse(url)
        if u.scheme in ('http', 'https'):
            if u.netloc not in ('chollosgamer.es', 'www.chollosgamer.es'): continue
            ruta = u.path or '/'
        elif u.scheme: continue
        else:
            ruta = url if url.startswith('/') else os.path.normpath(base + url.split('#')[0].split('?')[0]).replace(os.sep, '/') + ('/' if url.split('#')[0].split('?')[0].endswith('/') else '')
        if not existe(ruta): rotos.append(f'{rel} → {url}')
        enlaces.append((rel, ruta))
    cabeza = s.split('</head>')[0]
    salto = re.search(r'<meta http-equiv="refresh" content="0; url=([^"]*)"', cabeza)
    if salto:
        redirigen[rel] = salto.group(1)
        if not existe(urlparse(salto.group(1)).path): rotos.append(f'{rel} → {salto.group(1)}')
        if f'<link rel="canonical" href="{salto.group(1)}"' not in cabeza: seo.append(f'{rel}: redirige a una página que no es su canonical')
    elif 'noindex' not in cabeza and rel != '/404.html':
        url_propia = 'https://chollosgamer.es' + (rel[:-10] if rel.endswith('/index.html') else rel)
        t = re.search(r'<title>(.*?)</title>', cabeza, re.S)
        d = re.search(r'<meta name="description" content="([^"]*)"', cabeza)
        c = re.search(r'<link rel="canonical" href="([^"]*)"', cabeza)
        if not t or len(html.unescape(t.group(1).strip())) > 65: seo.append(f'{rel}: título que falta o pasa de 65 caracteres')
        if not d or len(html.unescape(d.group(1))) > 160: seo.append(f'{rel}: descripción que falta o pasa de 160 caracteres')
        if not c or c.group(1) != url_propia: seo.append(f'{rel}: canonical que no es {url_propia}')
        indexables.append(url_propia)
    for m in re.finditer(r'data-caduca="([^"]+)"', s):
        try:
            fin = datetime.fromisoformat(m.group(1).replace('Z', '+00:00'))
        except ValueError:
            continue
        if fin.tzinfo is None: fin = fin.replace(tzinfo=timezone.utc)
        if fin <= ahora:
            trozo = s[m.end():m.end() + 1500]
            t = re.search(r'<h3[^>]*>(.*?)</h3>', trozo, re.S)
            caducadas.append(f'{rel}: {re.sub("<[^>]+>", "", t.group(1)).strip() if t else "?"} (acabó {m.group(1)})')

sm = os.path.join(RAIZ, 'sitemap.xml')
if os.path.isfile(sm):
    for loc in re.findall(r'<loc>(.*?)</loc>', open(sm, encoding='utf-8').read()):
        if not existe(urlparse(loc).path or '/'): rotos.append(f'sitemap.xml → {loc}')
    en_sitemap = set(re.findall(r'<loc>(.*?)</loc>', open(sm, encoding='utf-8').read()))
    for u in indexables:
        if u not in en_sitemap: seo.append(f'{u}: no está en el sitemap')
    for r in redirigen:
        if 'https://chollosgamer.es' + r in en_sitemap: seo.append(f'{r}: solo redirige y sigue en el sitemap')
for rel, ruta in enlaces:
    if ruta in redirigen and rel != ruta: seo.append(f'{rel}: enlaza a {ruta}, que redirige a {redirigen[ruta]}')
for rel, destino in redirigen.items():
    if urlparse(destino).path in redirigen: seo.append(f'{rel}: redirige a otra redirección')

rotos = sorted(set(rotos)); caducadas = sorted(set(caducadas)); seo = sorted(set(seo))
resumen = [f'## Comprobador de ChollosGamer ({ahora:%d/%m/%Y %H:%M} UTC)', '',
           f'- Páginas revisadas: {len(paginas)}', f'- Enlaces internos rotos: {len(rotos)}', f'- Ofertas caducadas aún en el HTML: {len(caducadas)}', f'- Avisos de SEO: {len(seo)}', '']
if rotos: resumen += ['### Enlaces rotos', ''] + [f'- {x}' for x in rotos[:200]] + ['']
if caducadas: resumen += ['### Ofertas caducadas (se ocultan solas, pero toca cambiarlas)', ''] + [f'- {x}' for x in caducadas] + ['']
if seo: resumen += ['### Avisos de SEO', ''] + [f'- {x}' for x in seo[:200]] + ['']
texto = '\n'.join(resumen)
print(texto)
if os.environ.get('GITHUB_STEP_SUMMARY'):
    open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8').write(texto + '\n')
for x in caducadas: print(f'::warning title=Oferta caducada::{x}')
for x in seo[:50]: print(f'::warning title=SEO::{x}')
for x in rotos[:50]: print(f'::error title=Enlace roto::{x}')
sys.exit(1 if rotos else 0)
