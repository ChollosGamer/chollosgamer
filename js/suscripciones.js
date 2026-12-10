// Calculadora «¿Me sale a cuenta Game Pass o PS Plus?». Todo en el navegador.
// Precios oficiales en España (comprobados el 9 dic 2026). m = mensual, t = 3 meses, a = 12 meses.
(function () {
  var PLANES = {
    'gp-essential': { n: 'Game Pass Essential', m: 8.99, base: 'gp-essential' },
    'gp-premium': { n: 'Game Pass Premium', m: 12.99, base: 'gp-essential' },
    'gp-pc': { n: 'PC Game Pass', m: 12.99, base: null },
    'gp-ultimate': { n: 'Game Pass Ultimate', m: 20.99, base: 'gp-essential' },
    'ps-essential': { n: 'PS Plus Essential', m: 9.99, t: 27.99, a: 71.99, base: 'ps-essential' },
    'ps-extra': { n: 'PS Plus Extra', m: 15.99, t: 43.99, a: 125.99, base: 'ps-essential' },
    'ps-premium': { n: 'PS Plus Premium', m: 18.99, t: 54.99, a: 151.99, base: 'ps-essential' }
  };
  var form = document.getElementById('sc-form');
  if (!form) return;
  var plan = document.getElementById('sc-plan'), meses = document.getElementById('sc-meses');
  var online = document.getElementById('sc-online'), onlineCampo = document.getElementById('sc-online-campo');
  var lista = document.getElementById('sc-lista'), res = document.getElementById('sc-resultado');

  function euros(x) { return x.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' €'; }

  // Lo más barato para cubrir n meses combinando pagos de 1, 3 y 12 meses (se puede pasar de meses).
  function coste(p, n) {
    var c = [0];
    for (var i = 1; i <= n; i++) {
      var mejor = c[i - 1] + p.m;
      if (p.t) mejor = Math.min(mejor, c[Math.max(0, i - 3)] + p.t);
      if (p.a) mejor = Math.min(mejor, c[Math.max(0, i - 12)] + p.a);
      c.push(mejor);
    }
    return c[n];
  }

  function fila(nombre, precio) {
    var d = document.createElement('div');
    d.className = 'sc-fila';
    d.innerHTML = '<input type="text" class="sc-nombre" aria-label="Juego" placeholder="Nombre del juego" maxlength="60">' +
      '<input type="number" class="sc-precio" aria-label="Precio si lo compras (€)" placeholder="Precio €" min="0" step="0.01" inputmode="decimal">' +
      '<button type="button" class="sc-quitar" aria-label="Quitar este juego">✕</button>';
    d.querySelector('.sc-nombre').value = nombre || '';
    d.querySelector('.sc-precio').value = precio || '';
    d.querySelector('.sc-quitar').addEventListener('click', function () { d.remove(); if (!lista.children.length) fila(); calcular(); });
    lista.appendChild(d);
    return d;
  }

  function calcular() {
    var p = PLANES[plan.value];
    var n = Math.min(24, Math.max(1, parseInt(meses.value, 10) || 1));
    onlineCampo.hidden = !p.base;
    var sus = coste(p, n);
    var resta = 0;
    if (p.base && online.checked) resta = coste(PLANES[p.base], n);
    var extra = Math.max(0, sus - resta);
    var compra = 0, juegos = 0;
    lista.querySelectorAll('.sc-precio').forEach(function (i) {
      var v = parseFloat(String(i.value).replace(',', '.'));
      if (v > 0) { compra += v; juegos++; }
    });
    var h = '<h2>Resultado</h2><ul class="sc-cifras">' +
      '<li><span>' + p.n + ' durante ' + n + (n === 1 ? ' mes' : ' meses') + '</span><strong>' + euros(sus) + '</strong></li>';
    if (resta) h += '<li><span>Menos lo que pagarías igualmente por Essential</span><strong>−' + euros(resta) + '</strong></li>' +
      '<li><span>Lo que pagas de más por la suscripción</span><strong>' + euros(extra) + '</strong></li>';
    h += '<li><span>Comprar ' + juegos + (juegos === 1 ? ' juego' : ' juegos') + '</span><strong>' + euros(compra) + '</strong></li></ul>';
    if (!juegos) {
      h += '<p class="sc-veredicto">Apunta arriba los juegos del catálogo que quieres jugar y su precio, y te decimos qué te sale mejor.</p>';
      res.className = 'sc-resultado';
    } else if (extra < compra) {
      h += '<p class="sc-veredicto">✅ <strong>Te sale a cuenta suscribirte:</strong> te ahorras ' + euros(compra - extra) + '.</p>';
      res.className = 'sc-resultado sc-si';
    } else if (extra > compra) {
      h += '<p class="sc-veredicto">🛒 <strong>Te sale mejor comprar los juegos:</strong> pagarías ' + euros(extra - compra) + ' menos, y además son tuyos para siempre.</p>';
      res.className = 'sc-resultado sc-no';
    } else {
      h += '<p class="sc-veredicto">Os sale igual. Comprar tiene la ventaja de que los juegos son tuyos.</p>';
      res.className = 'sc-resultado';
    }
    res.innerHTML = h;
  }

  document.getElementById('sc-anadir').addEventListener('click', function () { fila().querySelector('.sc-nombre').focus(); });
  form.addEventListener('input', calcular);
  form.addEventListener('change', calcular);
  form.addEventListener('submit', function (e) { e.preventDefault(); });
  // Si viene ?plan=ps-extra en la URL, se elige solo.
  var q = new URLSearchParams(location.search).get('plan');
  if (q && PLANES[q]) plan.value = q;
  fila(); fila();
  calcular();
})();
