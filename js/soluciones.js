/* Buscador y filtros de /soluciones/: busca en el título, el resumen y las palabras clave (data-busca) de cada guía.
   Para una guía nueva: copiar una .tarjeta y poner data-cat (arranque, dll, lanzadores, disco…) y data-busca. */
(function () {
  var input = document.getElementById('busca-error');
  var tarjetas = Array.prototype.slice.call(document.querySelectorAll('.tarjeta[data-cat]'));
  var botones = Array.prototype.slice.call(document.querySelectorAll('.filtros-soluciones .filtro'));
  var vacio = document.getElementById('sin-resultados');
  var resumen = document.getElementById('resultado-busqueda');
  if (!input || !tarjetas.length) return;
  var cat = 'todo';

  function normal(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, ''); }
  var textos = tarjetas.map(function (t) { return normal(t.textContent + ' ' + (t.dataset.busca || '')); });

  function aplicar() {
    var palabras = normal(input.value).split(/\s+/).filter(Boolean);
    var vistas = 0;
    tarjetas.forEach(function (t, i) {
      var okCat = cat === 'todo' || t.dataset.cat.split(' ').indexOf(cat) !== -1;
      var okTxt = palabras.every(function (p) { return textos[i].indexOf(p) !== -1; });
      t.hidden = !(okCat && okTxt);
      if (!t.hidden) vistas++;
    });
    vacio.hidden = vistas > 0;
    resumen.textContent = (palabras.length || cat !== 'todo') ? (vistas === 1 ? '1 solución encontrada' : vistas + ' soluciones encontradas') : '';
    var q = new URLSearchParams(location.search);
    if (input.value.trim()) q.set('q', input.value.trim()); else q.delete('q');
    if (cat !== 'todo') q.set('tipo', cat); else q.delete('tipo');
    var s = q.toString();
    history.replaceState(null, '', location.pathname + (s ? '?' + s : ''));
  }

  botones.forEach(function (b) {
    b.setAttribute('aria-pressed', b.classList.contains('activo') ? 'true' : 'false');
    b.addEventListener('click', function () {
      cat = b.dataset.cat;
      botones.forEach(function (x) { var on = x === b; x.classList.toggle('activo', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
      aplicar();
    });
  });
  input.addEventListener('input', aplicar);

  var q = new URLSearchParams(location.search);
  if (q.get('q')) input.value = q.get('q');
  var tipo = q.get('tipo');
  if (tipo) botones.forEach(function (b) { if (b.dataset.cat === tipo) b.click(); });
  aplicar();
})();
