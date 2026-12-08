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
    var partes = [];
    for (var k in datos) partes.push(k + '=' + encodeURIComponent(datos[k]));
    new Image().src = 'https://' + CODIGO + '.goatcounter.com/count?' + partes.join('&');
  }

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
