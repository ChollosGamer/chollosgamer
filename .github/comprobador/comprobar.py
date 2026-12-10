#!/usr/bin/env python3
"""Comprobador diario de ChollosGamer.
- Enlaces internos rotos (href/src a páginas o archivos que no existen en el repo): hace fallar el trabajo.
- Ofertas caducadas que siguen en el HTML (data-caduca pasado): aviso (se ocultan solas, pero conviene cambiarlas).
- Páginas del sitemap que no existen: hace fallar el trabajo.
Solo lee los archivos del repositorio; no visita ninguna web."""
import os, re, sys, html
from datetime import datetime, timezone
from urllib.parse import urlparse, unquote

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
IGNORAR = {'.git', '.github', 'node_modules'}
rotos, caducadas = [], []

def existe(ruta_web):
    p = unquote(ruta_web.split('#')[0].split('?')[0])
    if not p or p == '/': return True
    f = os.path.join(RAIZ, p.lstrip('/'))
    if p.endswith('/'): return os.path.isfile(os.path.join(f, 'index.html'))
    return os.path.isfile(f) or os.path.isfile(os.path.join(f, 'index.html'))

ahora = datetime.now(timezone.utc)
paginas = []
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

rotos = sorted(set(rotos)); caducadas = sorted(set(caducadas))
resumen = [f'## Comprobador de ChollosGamer ({ahora:%d/%m/%Y %H:%M} UTC)', '',
           f'- Páginas revisadas: {len(paginas)}', f'- Enlaces internos rotos: {len(rotos)}', f'- Ofertas caducadas aún en el HTML: {len(caducadas)}', '']
if rotos: resumen += ['### Enlaces rotos', ''] + [f'- {x}' for x in rotos[:200]] + ['']
if caducadas: resumen += ['### Ofertas caducadas (se ocultan solas, pero toca cambiarlas)', ''] + [f'- {x}' for x in caducadas] + ['']
texto = '\n'.join(resumen)
print(texto)
if os.environ.get('GITHUB_STEP_SUMMARY'):
    open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8').write(texto + '\n')
for x in caducadas: print(f'::warning title=Oferta caducada::{x}')
for x in rotos[:50]: print(f'::error title=Enlace roto::{x}')
sys.exit(1 if rotos else 0)
