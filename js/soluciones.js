/* Buscador y filtros de /soluciones/ (dos filas: «Tipo de fallo» = data-cat y «Plataforma» = data-plat), chips de búsqueda rápida y sinónimos.
   Para una guía nueva: copiar una .tarjeta y poner data-cat (uno o varios, separados por espacios),
   data-plat y data-busca (palabras clave sin tildes). Los botones sin guías se ocultan solos. */
(function () {
  var input = document.getElementById('busca-error');
  var tarjetas = Array.prototype.slice.call(document.querySelectorAll('.tarjeta[data-cat]'));
  var vacio = document.getElementById('sin-resultados');
  var resumen = document.getElementById('resultado-busqueda');
  if (!input || !tarjetas.length) return;
  var elegido = { cat: 'todo', plat: 'todo' };
  var PARAM = { cat: 'tipo', plat: 'plataforma' };
  /* Sinónimos: si se escribe la clave, vale cualquiera de las alternativas */
  var SINONIMOS = {
    crash: ['crash', 'se cierra', 'cierra'], crashea: ['crash', 'se cierra'], pantallazo: ['pantalla negra', 'pantallazo', 'se cierra'],
    vcruntime: ['vcruntime', 'msvcp', 'visual c++'], msvcp: ['msvcp', 'vcruntime', 'visual c++'], redistributable: ['visual c++', 'redistributable'],
    antitrampas: ['anticheat', 'antitrampas'], anticheat: ['anticheat', 'antitrampas'], arranca: ['no arranca', 'no abre', 'no inicia'],
    abre: ['abre', 'arranca', 'inicia'], descarga: ['descarga', 'instalar', 'actualizar'], disco: ['disco'], lanzador: ['launcher', 'lanzador', 'steam', 'epic']
  };
  function coincide(texto, palabra) {
    var alts = Object.prototype.hasOwnProperty.call(SINONIMOS, palabra) ? SINONIMOS[palabra] : [palabra];
    return alts.some(function (a) { return texto.indexOf(normal(a)) !== -1; }) || texto.indexOf(palabra) !== -1;
  }

  function normal(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, ''); }
  function lista(t, grupo) { return (t.dataset[grupo] || '').split(' '); }
  var textos = tarjetas.map(function (t) { return normal(t.textContent + ' ' + (t.dataset.busca || '') + ' ' + (t.dataset.plat || '')); });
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
        palabras.every(function (p) { return coincide(textos[i], p); });
      t.hidden = !ok;
      if (ok) vistas++;
    });
    vacio.hidden = vistas > 0;
    var nom = (resumen.dataset.nombre || 'solución|soluciones').split('|');
    resumen.textContent = 'Mostrando ' + vistas + ' ' + (vistas === 1 ? nom[0] : nom[1]) + ' de ' + tarjetas.length;
    chips.forEach(function (c) { c.classList.toggle('activo', normal(input.value.trim()) === normal(c.dataset.busca)); });
    var q = new URLSearchParams(location.search);
    if (input.value.trim()) q.set('q', input.value.trim()); else q.delete('q');
    Object.keys(PARAM).forEach(function (g) { if (elegido[g] !== 'todo') q.set(PARAM[g], elegido[g]); else q.delete(PARAM[g]); });
    var s = q.toString();
    history.replaceState(null, '', location.pathname + (s ? '?' + s : ''));
  }

  var chips = Array.prototype.slice.call(document.querySelectorAll('.chip-rapido'));
  chips.forEach(function (c) {
    c.addEventListener('click', function () { input.value = c.dataset.busca; aplicar(); });
  });
  function limpiar() {
    input.value = '';
    grupos.forEach(function (g) { var t = g.querySelector('.filtro[data-valor="todo"]'); if (t) t.click(); });
    aplicar();
    input.focus();
  }
  var botonLimpiar = document.getElementById('limpiar-filtros');
  if (botonLimpiar) botonLimpiar.addEventListener('click', limpiar);
  input.addEventListener('input', aplicar);
  var q = new URLSearchParams(location.search);
  if (q.get('q')) input.value = q.get('q');
  grupos.forEach(function (g) {
    var v = q.get(PARAM[g.dataset.grupo]);
    if (v) g.querySelectorAll('.filtro').forEach(function (b) { if (b.dataset.valor === v && !b.hidden) b.click(); });
  });
  aplicar();
})();
