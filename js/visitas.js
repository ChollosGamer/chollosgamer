// Contador de visitas sin cookies (GoatCounter).
// No guarda nada en el navegador del visitante: solo avisa a GoatCounter de qué página se ha visto,
// de dónde venía (referente) y el tamaño de pantalla. No cuenta visitas en pruebas locales.
(function () {
  var CODIGO = 'chollosgamer'; // código de la cuenta: https://chollosgamer.goatcounter.com
  var host = location.hostname;
  if (host !== 'chollosgamer.es' && host !== 'www.chollosgamer.es') return;
  if (navigator.webdriver) return; // navegadores automáticos (robots)

  function contar() {
    var datos = {
      p: location.pathname,
      t: document.title,
      r: document.referrer,
      s: [screen.width, screen.height, window.devicePixelRatio || 1].join(','),
      rnd: Math.random().toString(36).slice(2)
    };
    // Enlaces marcados (?ref=x en un post): solo se manda esa marca, no el resto de la dirección.
    var marca = /[?&](?:ref|utm_source)=([\w-]{1,30})/.exec(location.search);
    if (marca) datos.q = '?ref=' + marca[1];
    var partes = [];
    for (var k in datos) partes.push(k + '=' + encodeURIComponent(datos[k]));
    new Image().src = 'https://' + CODIGO + '.goatcounter.com/count?' + partes.join('&');
  }

  // Clics en enlaces externos (tiendas, Telegram…): se apuntan como "eventos" en GoatCounter,
  // con la tienda y el juego, para saber qué ofertas y tiendas funcionan. Sin cookies.
  var TIENDAS = { 'instant-gaming.com': 'Instant Gaming', 'eneba.com': 'Eneba', 'loaded.com': 'Loaded', 'kinguin.net': 'Kinguin',
    'g2a.com': 'G2A', 'steampowered.com': 'Steam', 'epicgames.com': 'Epic Games', 'gog.com': 'GOG',
    'playstation.com': 'PlayStation Store', 'nintendo.com': 'Nintendo eShop', 'nintendo.es': 'Nintendo eShop',
    'xbox.com': 'Xbox', 'humblebundle.com': 'Humble', 'fanatical.com': 'Fanatical', 'amazon.es': 'Amazon', 't.me': 'Telegram' };
  function tienda(host) {
    host = host.replace(/^www\./, '');
    for (var d in TIENDAS) if (host === d || host.slice(-d.length - 1) === '.' + d) return TIENDAS[d];
    return host;
  }
  function juego(a) {
    var caja = a.closest('.oferta, tr, li, .tarjeta, .juego');
    var t = caja && (caja.querySelector('h3, h2') || caja.querySelector('td:first-child strong') || caja.querySelector('td:first-child') || caja.querySelector('strong'));
    var texto = (t ? t.textContent : document.title.split(' · ')[0]) || '';
    return texto.replace(/\s+/g, ' ').trim().slice(0, 80);
  }
  function limpio(x) {
    return x.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  }
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest && ev.target.closest('a[href]');
    if (!a || a.protocol.indexOf('http') !== 0) return;
    var propio = a.hostname === host;
    if (propio && !a.closest('.recomendado')) return; // de los internos solo se cuentan los del recuadro de las guías
    var t = propio ? 'Recuadro de la guía' : tienda(a.hostname), j = juego(a);
    var datos = {
      p: 'clic-' + limpio(t) + '-' + limpio(j),
      t: t + ' ← ' + j + (/sponsored/.test(a.rel) ? ' (afiliado)' : ''),
      r: location.pathname,
      e: 'true',
      rnd: Math.random().toString(36).slice(2)
    };
    var partes = [];
    for (var k in datos) partes.push(k + '=' + encodeURIComponent(datos[k]));
    new Image().src = 'https://' + CODIGO + '.goatcounter.com/count?' + partes.join('&');
  });

  // Si la página se abre en segundo plano (precarga), espera a que se vea de verdad.
  if (document.visibilityState === 'prerender' || document.visibilityState === 'hidden') {
    document.addEventListener('visibilitychange', function cuandoSeVea() {
      if (document.visibilityState !== 'visible') return;
      document.removeEventListener('visibilitychange', cuandoSeVea);
      contar();
    });
  } else {
    contar();
  }
})();
