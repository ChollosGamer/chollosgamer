#!/usr/bin/env python3
"""Publica en X UN chollo al día de la portada, SIN enlace (con enlace X cobra 0,20 $; sin él, 0,015 $).

Lee index.html del repositorio (ofertas vigentes de «Ofertas de la semana»), elige la de mayor
descuento que no se haya publicado todavía y la envía. Con --prueba solo la enseña.
Claves (secretos de GitHub): X_API_KEY, X_API_SECRET, X_ACCESS_TOKEN, X_ACCESS_SECRET.
"""
import base64, datetime, hashlib, hmac, html, json, os, re, secrets, sys, time
import urllib.error, urllib.parse, urllib.request

API = "https://api.x.com/2/tweets"
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def texto(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split())


def ofertas(pagina, ahora):
    for b in re.split(r'(?=<div class="oferta[ "])', pagina):
        m = re.match(r'<div class="oferta" data-caduca="([^"]+)"', b)
        if not m:
            continue
        caduca = datetime.datetime.fromisoformat(m.group(1))
        # Con menos de 12 horas de margen no merece la pena anunciarla
        if caduca - ahora < datetime.timedelta(hours=12):
            continue
        nombre = re.search(r"<h3>(.*?)</h3>", b, re.S)
        oficial = re.search(r'<div class="precio-fila precio-oficial[^"]*">(.*?)</div>', b, re.S)
        if not (nombre and oficial):
            continue
        precio = re.search(r"<strong>(.*?)</strong>\s*<em>-(\d+)\s*%</em>", oficial.group(1), re.S)
        tienda = re.search(r'<span class="precio-tipo">(.*?)</span>', oficial.group(1), re.S)
        if not (precio and tienda):
            continue
        yield {
            "nombre": texto(nombre.group(1)),
            "precio": texto(precio.group(1)),
            "desc": int(precio.group(2)),
            "tienda": texto(tienda.group(1)).split("·")[-1].strip(),
            "caduca": caduca,
        }


def mensaje(o):
    c = o["caduca"]
    return (f"🔥 {o['nombre']} por {o['precio']} (-{o['desc']} %) en {o['tienda']}, "
            f"hasta el {c.day} de {MESES[c.month - 1]}.\n\n"
            "Más chollos en el enlace del perfil.\n#ofertas #videojuegos")


def cabecera_oauth(claves):
    def q(s):
        return urllib.parse.quote(s, safe="~")
    p = {"oauth_consumer_key": claves[0], "oauth_nonce": secrets.token_hex(16),
         "oauth_signature_method": "HMAC-SHA1", "oauth_timestamp": str(int(time.time())),
         "oauth_token": claves[2], "oauth_version": "1.0"}
    base = "&".join(["POST", q(API), q("&".join(f"{q(k)}={q(v)}" for k, v in sorted(p.items())))])
    firma = hmac.new(f"{q(claves[1])}&{q(claves[3])}".encode(), base.encode(), hashlib.sha1).digest()
    p["oauth_signature"] = base64.b64encode(firma).decode()
    return "OAuth " + ", ".join(f'{q(k)}="{q(v)}"' for k, v in sorted(p.items()))


def main():
    prueba = "--prueba" in sys.argv
    estado = os.environ.get("X_ESTADO", "x-estado.json")
    try:
        with open(estado, encoding="utf-8") as f:
            publicado = json.load(f)["publicado"]
    except FileNotFoundError:
        publicado = []
    with open("index.html", encoding="utf-8") as f:
        pagina = f.read()
    ahora = datetime.datetime.now(datetime.timezone.utc)
    nuevas = [o for o in ofertas(pagina, ahora)
              if f"{o['nombre']}|{o['caduca'].isoformat()}" not in publicado]
    if not nuevas:
        print("No hay ofertas nuevas que publicar.")
        return
    o = max(nuevas, key=lambda x: x["desc"])
    t = mensaje(o)
    print(t)
    if prueba:
        print("\n(PRUEBA: no se ha publicado nada)")
        return
    claves = [os.environ.get(k, "").strip() for k in
              ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET")]
    if not all(claves):
        print("\nFaltan las claves de X en los secretos del repositorio: no se publica.")
        return
    peticion = urllib.request.Request(API, data=json.dumps({"text": t}).encode(), method="POST",
                                      headers={"Authorization": cabecera_oauth(claves),
                                               "Content-Type": "application/json",
                                               "User-Agent": "ChollosGamerBot"})
    try:
        with urllib.request.urlopen(peticion, timeout=30) as r:
            print("Publicado:", r.status)
    except urllib.error.HTTPError as e:
        sys.exit(f"X ha rechazado la publicación: {e.code} {e.read().decode(errors='replace')[:500]}")
    publicado.append(f"{o['nombre']}|{o['caduca'].isoformat()}")
    with open(estado, "w", encoding="utf-8") as f:
        json.dump({"publicado": publicado[-500:]}, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
