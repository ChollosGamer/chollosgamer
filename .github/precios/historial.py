"""Historial de precios de ChollosGamer: almacén (datos/historial.json) y gráfica SVG sin librerías.

datos/historial.json guarda, por juego, solo los días en que el precio CAMBIA (no una línea por día):
  {"juegos": {"elden-ring": {"steam": [["2026-12-10", 5999], ["2026-12-17", 3899]], "ig": [...]}}}
Precios en céntimos. null = ese día no pudimos leer el precio o la tienda no tenía stock: la línea se corta
ahí, no se inventa. Un precio vale hasta la siguiente anotación (o hasta el último día comprobado).
"""
import datetime as dt
import html
import json
import os

MES3 = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
SERIES = (("steam", "Steam", 1), ("ig", "Instant Gaming", 2))
MAX_FILAS_TABLA = 60


def euros(cent):
    e, c = divmod(int(round(cent)), 100)
    return f"{e:,}".replace(",", ".") + f",{c:02d} €"


def dia(iso):
    return dt.date.fromisoformat(iso[:10])


def corta(iso, con_ano=False):
    d = dia(iso)
    return f"{d.day} {MES3[d.month - 1]}" + (f" {d.year}" if con_ano else "")


# ---------------------------------------------------------------- almacén
def leer(ruta):
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as fh:
            return json.load(fh)
    return {"juegos": {}}


def guardar(ruta, h):
    """Una línea por juego: así cada subida diaria solo cambia las líneas de los juegos que cambian."""
    lineas = [f"{json.dumps(k)}:{json.dumps(v, separators=(',', ':'), sort_keys=True)}"
              for k, v in sorted(h["juegos"].items())]
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write('{"juegos":{\n' + ",\n".join(lineas) + "\n}}\n")


def anotar(h, juego, tienda, fecha, precio):
    """Apunta el precio de un día. Si es igual que el último, no añade nada. Repetir el mismo día corrige ese día."""
    pts = h["juegos"].setdefault(juego, {}).setdefault(tienda, [])
    if pts and pts[-1][0] == fecha:
        pts.pop()
    anterior = pts[-1][1] if pts else None
    if precio != anterior:
        pts.append([fecha, precio])


def minimo(h, juego, tienda):
    """(precio, primer día en que lo vimos) o None."""
    pts = [(p, f) for f, p in h["juegos"].get(juego, {}).get(tienda, []) if p is not None]
    return min(pts) if pts else None


def anterior(h, juego, tienda, fecha):
    """Precio que valía justo antes de ese día, o None si no lo sabíamos."""
    antes = [p for f, p in h["juegos"].get(juego, {}).get(tienda, []) if f < fecha]
    return antes[-1] if antes else None


def desde(h, juego, tienda=None):
    """Primer día con algún precio guardado de este juego (en una tienda, o en cualquiera)."""
    fs = [f for t, pts in h["juegos"].get(juego, {}).items() if tienda in (None, t) for f, p in pts if p is not None]
    return min(fs) if fs else None


def ultimo_cambio(h, juego):
    """Último día en que cambió algún precio de este juego (Steam o Instant Gaming), o None."""
    fs = [pts[-1][0] for pts in h["juegos"].get(juego, {}).values() if pts]
    return max(fs) if fs else None


def recorrido(h, juego, tienda, hoy):
    """Lo que ha hecho el precio desde que lo medimos: {"desde", "dias", "cambios": [(día, de, a)]}, o None si no hay nada.
    Los días sin precio (sin stock o sin lectura) no cuentan como cambio."""
    pts = [(f, p) for f, p in h["juegos"].get(juego, {}).get(tienda, []) if p is not None]
    if not pts:
        return None
    cambios = [(b[0], a[1], b[1]) for a, b in zip(pts, pts[1:]) if a[1] != b[1]]
    return {"desde": pts[0][0], "dias": (dia(hoy) - dia(pts[0][0])).days, "inicio": pts[0][1], "cambios": cambios}


# ---------------------------------------------------------------- gráfica
def tramos(pts, fin):
    """[(día inicio, día fin, precio)] sin huecos inventados."""
    out = []
    for i, (f, p) in enumerate(pts):
        if p is None:
            continue
        hasta = pts[i + 1][0] if i + 1 < len(pts) else fin
        out.append((f, hasta, p))
    return out


def escala(lo, hi):
    """Marcas limpias del eje (céntimos)."""
    margen = max((hi - lo) * 0.12, hi * 0.04, 50)
    lo, hi = max(0, lo - margen), hi + margen
    for paso in (50, 100, 200, 500, 1000, 2000, 5000, 10000):
        a, b = int(lo // paso * paso), int(-(-hi // paso) * paso)
        if (b - a) / paso <= 5:
            break
    return list(range(a, b + 1, paso))


def _svg(series, ini, fin, marcas, ancho, alto, clase, aria):
    izq, der, arr, aba = 52, 14, 12, 28
    d0, total = dia(ini), max((dia(fin) - dia(ini)).days, 1)
    a, b = marcas[0], marcas[-1]

    def x(f):
        return round(izq + (dia(f) - d0).days * (ancho - izq - der) / total, 1)

    def y(p):
        return round(arr + (b - p) * (alto - arr - aba) / (b - a), 1)

    p = [f'<svg class="hp-svg {clase}" viewBox="0 0 {ancho} {alto}" role="img" aria-label="{html.escape(aria)}" '
         f'data-izq="{izq}" data-der="{ancho - der}" data-arr="{arr}" data-aba="{alto - aba}" data-min="{a}" data-max="{b}">']
    for m in marcas:
        et = f"{m // 100} €" if all(v % 100 == 0 for v in marcas) else euros(m)
        p.append(f'<path class="hp-reja" d="M{izq} {y(m)}H{ancho - der}"/><text class="hp-eje" x="{izq - 8}" y="{y(m) + 4}" text-anchor="end">{et}</text>')
    n = min(total, 5 if ancho > 500 else 3)
    con_ano = dia(ini).year != dia(fin).year and total > 330
    for i in range(n + 1):
        f = (d0 + dt.timedelta(days=round(total * i / n))).isoformat()
        ancla = "start" if i == 0 else "end" if i == n else "middle"
        p.append(f'<text class="hp-eje" x="{x(f)}" y="{alto - 8}" text-anchor="{ancla}">{corta(f, con_ano)}</text>')
    for clave, _, num, tr in series:
        camino, previo = "", None
        for f, hasta, precio in tr:
            # tramo pegado al anterior: escalón; si no, empieza línea nueva
            camino += f"V{y(precio)}" if previo == f else f"M{x(f)} {y(precio)}"
            camino += f"H{x(hasta)}"
            previo = hasta
        p.append(f'<path class="hp-linea hp-s{num}" d="{camino}"/>')
    for clave, _, num, tr in series:
        if tr[-1][1] == fin:
            p.append(f'<circle class="hp-punto hp-f{num}" cx="{x(fin)}" cy="{y(tr[-1][2])}" r="5"/>')
    p.append('<path class="hp-cruz" d=""/></svg>')
    return "".join(p)


def seccion(h, juego, nombre, fin, nota_minimo=""):
    """Bloque HTML «Historial de precios». Con menos de 2 días guardados explica que acaba de empezar."""
    g = h["juegos"].get(juego, {})
    ini = desde(h, juego)
    if not ini:
        return ""
    cab = '<section class="ficha-bloque hp" aria-labelledby="titulo-historial">\n      <h2 class="titulo-seccion" id="titulo-historial">Historial de precios</h2>\n      '
    if dia(ini) >= dia(fin):
        return (cab + f'<p>Hemos empezado a guardar el precio de {html.escape(nombre)} el {corta(ini, True)}. '
                'La gráfica aparecerá aquí mañana, en cuanto haya dos días que comparar.</p>\n    </section>')
    series = []
    for clave, rotulo, num in SERIES:
        tr = tramos(g.get(clave, []), fin)
        if tr:
            series.append((clave, rotulo, num, tr))
    precios = [t[2] for s in series for t in s[3]]
    marcas = escala(min(precios), max(precios))
    aria = f"Gráfica del precio de {nombre} desde el {corta(ini, True)}. " + " ".join(
        f"{r}: mínimo {euros(min(t[2] for t in tr))}, máximo {euros(max(t[2] for t in tr))}." for _, r, _, tr in series)
    leyenda = "".join(f'<li><span class="hp-clave hp-b{n}"></span>{r}</li>' for _, r, n, _ in series)
    datos = {"ini": ini, "fin": fin, "s": [{"n": r, "c": n, "p": g[k]} for k, r, n, _ in series]}

    cambios = sorted({f for k, _, _, _ in series for f, _ in g[k]}, reverse=True)
    filas = []
    for f in cambios[:MAX_FILAS_TABLA]:
        celdas = ""
        for k, _, _, _ in series:
            v = [p for ff, p in g[k] if ff <= f]
            celdas += f"<td>{euros(v[-1]) if v and v[-1] is not None else '—'}</td>"
        filas.append(f"<tr><th scope=\"row\">{corta(f, True)}</th>{celdas}</tr>")
    corte = " Si la línea se corta, ese día no había stock o no pudimos comprobarlo." if any(p is None for k, _, _, _ in series for _, p in g[k]) else ""
    cols = "".join(f'<th scope="col">{r}</th>' for _, r, _, _ in series)
    return f"""{cab}<ul class="hp-leyenda">{leyenda}</ul>
      <div class="hp-caja" data-hist="{html.escape(json.dumps(datos, ensure_ascii=False, separators=(',', ':')))}">
        {_svg(series, ini, fin, marcas, 720, 270, "hp-ancha", aria)}
        {_svg(series, ini, fin, marcas, 350, 240, "hp-estrecha", aria)}
        <div class="hp-aviso" hidden></div>
      </div>
      <p class="lm-nota">{nota_minimo}Guardamos el precio cada mañana desde el {corta(ini, True)}.{corte}</p>
      <details class="hp-tabla"><summary>Ver los cambios de precio en una tabla</summary>
        <div class="tabla-scroll"><table class="pr-tabla"><thead><tr><th scope="col">Desde el</th>{cols}</tr></thead><tbody>{"".join(filas)}</tbody></table></div>
      </details>
    </section>"""
