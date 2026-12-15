#!/usr/bin/env python3
"""Mira en Steam (API pública appdetails, cc=es) el precio de hoy de los juegos de candidatos.json
y guarda datos/rebajas-candidatos.json con los que tienen rebaja, de mayor a menor descuento.
Uso: python3 .github/rebajas/rebajas.py [--min 50]
No publica nada: solo deja el informe para que Claude elija los mejores chollos (-50 % o mínimo histórico)."""
import datetime as dt, json, os, sys, time, urllib.request

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

def pedir(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; ChollosGamer)'})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)

def main():
    minimo = 50
    if '--min' in sys.argv:
        minimo = int(sys.argv[sys.argv.index('--min') + 1])
    juegos = json.load(open(os.path.join(RAIZ, '.github/rebajas/candidatos.json'), encoding='utf-8'))['juegos']
    ids = list(juegos)
    salida, sin_precio = [], []
    for i in range(0, len(ids), 1):  # appdetails con filters=price_overview solo acepta de uno en uno de forma fiable
        appid = ids[i]
        try:
            d = pedir(f'https://store.steampowered.com/api/appdetails?appids={appid}&cc=es&l=spanish&filters=price_overview')
            po = (d.get(appid) or {}).get('data', {})
            po = po.get('price_overview') if isinstance(po, dict) else None
        except Exception as e:
            print('Error', appid, e, file=sys.stderr)
            po = None
        if not po:
            sin_precio.append(appid)
        else:
            salida.append({
                'appid': appid, 'nombre': juegos[appid],
                'descuento': po.get('discount_percent', 0),
                'precio_inicial': po.get('initial', 0) / 100, 'precio_final': po.get('final', 0) / 100,
                'steam': f'https://store.steampowered.com/app/{appid}/',
            })
        time.sleep(1.2)
    salida.sort(key=lambda x: (-x['descuento'], x['precio_final']))
    informe = {
        'actualizado': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
        'minimo_descuento': minimo,
        'candidatos': [x for x in salida if x['descuento'] >= minimo],
        'con_rebaja_menor': [x for x in salida if 0 < x['descuento'] < minimo],
        'sin_rebaja': [x['appid'] for x in salida if x['descuento'] == 0],
        'sin_precio_o_error': sin_precio,
    }
    os.makedirs(os.path.join(RAIZ, 'datos'), exist_ok=True)
    json.dump(informe, open(os.path.join(RAIZ, 'datos/rebajas-candidatos.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"{len(informe['candidatos'])} con -{minimo} % o más, {len(informe['con_rebaja_menor'])} con rebaja menor, "
          f"{len(informe['sin_rebaja'])} sin rebaja, {len(sin_precio)} sin precio/error.")
    for x in informe['candidatos']:
        print(f"  -{x['descuento']}%  {x['precio_final']:.2f} €  {x['nombre']}")

if __name__ == '__main__':
    main()
