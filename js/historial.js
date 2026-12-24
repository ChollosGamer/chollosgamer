// Gráfica de «Historial de precios»: al pasar el ratón, tocar o usar las flechas enseña los precios de ese día.
// La gráfica ya viene dibujada en la página (SVG); sin JavaScript se ve igual, solo falta este detalle.
(function () {
  var caja = document.querySelector('.hp-caja');
  if (!caja) return;
  var datos;
  try { datos = JSON.parse(caja.dataset.hist); } catch (e) { return; }
  var aviso = caja.querySelector('.hp-aviso');
  var MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  var DIA = 864e5;
  var ini = Date.parse(datos.ini), total = Math.round((Date.parse(datos.fin) - ini) / DIA);
  var actual = total;

  function iso(n) { return new Date(ini + n * DIA).toISOString().slice(0, 10); }
  function euros(c) { return (c / 100).toFixed(2).replace('.', ',') + ' €'; }
  function precio(pts, f) {
    var v = null;
    for (var i = 0; i < pts.length && pts[i][0] <= f; i++) v = pts[i][1];
    return v;
  }
  function visible() {
    return Array.prototype.filter.call(caja.querySelectorAll('.hp-svg'), function (s) { return s.getBoundingClientRect().width > 0; })[0];
  }
  function num(svg, k) { return parseFloat(svg.dataset[k]); }

  function mostrar(n) {
    var svg = visible();
    if (!svg) return;
    actual = Math.max(0, Math.min(total, n));
    var f = iso(actual), izq = num(svg, 'izq'), der = num(svg, 'der');
    var x = izq + actual * (der - izq) / total;
    svg.querySelector('.hp-cruz').setAttribute('d', 'M' + x + ' ' + num(svg, 'arr') + 'V' + num(svg, 'aba'));
    aviso.textContent = '';
    var t = document.createElement('div');
    t.className = 'hp-dia';
    t.textContent = parseInt(f.slice(8), 10) + ' ' + MESES[parseInt(f.slice(5, 7), 10) - 1] + ' ' + f.slice(0, 4);
    aviso.appendChild(t);
    datos.s.forEach(function (s) {
      var v = precio(s.p, f), fila = document.createElement('div'), clave = document.createElement('span'), b = document.createElement('strong');
      clave.className = 'hp-clave hp-b' + s.c;
      b.textContent = v === null ? 'Sin dato' : euros(v);
      fila.appendChild(clave); fila.appendChild(b); fila.appendChild(document.createTextNode(' ' + s.n));
      aviso.appendChild(fila);
    });
    aviso.hidden = false;
    var r = svg.getBoundingClientRect(), c = caja.getBoundingClientRect();
    var px = r.left - c.left + x * r.width / svg.viewBox.baseVal.width, w = aviso.offsetWidth;
    var izquierda = px + 12 + w > c.width ? px - 12 - w : px + 12;
    aviso.style.left = Math.max(0, izquierda) + 'px';   // por CSSOM: la CSP no lo bloquea
  }
  function ocultar() {
    aviso.hidden = true;
    caja.querySelectorAll('.hp-cruz').forEach(function (c) { c.setAttribute('d', ''); });
  }
  function desdeRaton(e) {
    var svg = visible();
    if (!svg) return;
    var r = svg.getBoundingClientRect();
    var x = (e.clientX - r.left) * svg.viewBox.baseVal.width / r.width, izq = num(svg, 'izq');
    mostrar(Math.round((x - izq) / (num(svg, 'der') - izq) * total));
  }

  caja.tabIndex = 0;
  caja.setAttribute('role', 'group');
  caja.setAttribute('aria-label', 'Gráfica del historial: usa las flechas izquierda y derecha para ver cada día');
  aviso.setAttribute('aria-live', 'polite');
  caja.addEventListener('pointermove', desdeRaton);
  caja.addEventListener('pointerdown', desdeRaton);
  // En pantallas táctiles «pointerleave» llega al levantar el dedo: el detalle se queda hasta tocar fuera
  caja.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') ocultar(); });
  document.addEventListener('pointerdown', function (e) { if (!caja.contains(e.target)) ocultar(); });
  caja.addEventListener('focus', function () { if (caja.matches(':focus-visible')) mostrar(total); });
  caja.addEventListener('blur', ocultar);
  caja.addEventListener('keydown', function (e) {
    var paso = { ArrowLeft: -1, ArrowRight: 1, Home: -total, End: total }[e.key];
    if (e.key === 'Escape') { ocultar(); return; }
    if (!paso) return;
    e.preventDefault();
    mostrar(actual + paso);
  });
})();
