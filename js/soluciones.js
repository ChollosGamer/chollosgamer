/* Buscador y filtros de /soluciones/ (dos filas: «Qué te pasa» = data-cat y «Dónde» = data-plat).
   Para una guía nueva: copiar una .tarjeta y poner data-cat (uno o varios, separados por espacios),
   data-plat y data-busca (palabras clave sin tildes). Los botones sin guías se ocultan solos. */
(function () {
  var input = document.getElementById('busca-error');
  var tarjetas = Array.prototype.slice.call(document.querySelectorAll('.tarjeta[data-cat]'));
  var vacio = document.getElementById('sin-resultados');
  var resumen = document.getElementById('resultado-busqueda');
  if (!input || !tarjetas.length) return;
  var elegido = { cat: 'todo', plat: 'todo' };
  var PARAM = { cat: 'tipo', plat: 'donde' };

  function normal(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, ''); }
  function lista(t, grupo) { return (t.dataset[grupo] || '').split(' '); }
  var textos = tarjetas.map(function (t) { return normal(t.textContent + ' ' + (t.dataset.busca || '')); });
  var grupos = Array.prototype.slice.call(document.querySelectorAll('.filtros-soluciones[data-grupo]'));

  grupos.forEach(function (g) {
    var grupo = g.dataset.grupo;
    var botones = Array.prototype.slice.call(g.querySelectorAll('.filtro'));
    botones.forEach(function (b) {
      var v = b.dataset.valor;
      if (v !== 'todo' && !tarjetas.some(function (t) { return lista(t, grupo).indexOf(v) !== -1; })) b.hidden = true;
      b.setAttribute('aria-pressed', b.classList.contains('activo') ? 'true' : 'false');
      b.addEventListener('click', function () {
        elegido[grupo] = v;
        botones.forEach(function (x) { var on = x === b; x.classList.toggle('activo', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
        aplicar();
      });
    });
  });

  function aplicar() {
    var palabras = normal(input.value).split(/\s+/).filter(Boolean);
    var vistas = 0;
    tarjetas.forEach(function (t, i) {
      var ok = ['cat', 'plat'].every(function (g) { return elegido[g] === 'todo' || lista(t, g).indexOf(elegido[g]) !== -1; }) &&
        palabras.every(function (p) { return textos[i].indexOf(p) !== -1; });
      t.hidden = !ok;
      if (ok) vistas++;
    });
    vacio.hidden = vistas > 0;
    var filtrando = palabras.length || elegido.cat !== 'todo' || elegido.plat !== 'todo';
    resumen.textContent = filtrando ? (vistas === 1 ? '1 solución encontrada' : vistas + ' soluciones encontradas') : '';
    var q = new URLSearchParams(location.search);
    if (input.value.trim()) q.set('q', input.value.trim()); else q.delete('q');
    Object.keys(PARAM).forEach(function (g) { if (elegido[g] !== 'todo') q.set(PARAM[g], elegido[g]); else q.delete(PARAM[g]); });
    var s = q.toString();
    history.replaceState(null, '', location.pathname + (s ? '?' + s : ''));
  }

  input.addEventListener('input', aplicar);
  var q = new URLSearchParams(location.search);
  if (q.get('q')) input.value = q.get('q');
  grupos.forEach(function (g) {
    var v = q.get(PARAM[g.dataset.grupo]);
    if (v) g.querySelectorAll('.filtro').forEach(function (b) { if (b.dataset.valor === v && !b.hidden) b.click(); });
  });
  aplicar();
})();
