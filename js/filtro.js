// Si alguien entra por /index.html, mostrar la dirección limpia (chollosgamer.es/) sin recargar la página.
if (/\/index\.html$/.test(location.pathname) && window.history && history.replaceState) {
  history.replaceState(null, '', location.pathname.replace(/index\.html$/, '') + location.search + location.hash);
}
// Filtro de artículos por categoría usando el # de la dirección (/#guias, /#gratis...)
(function () {
  var validos = ['todo', 'guias', 'gratis', 'rebajas', 'pc', 'ps5', 'switch'];
  var tarjetas = document.querySelectorAll('.rejilla .tarjeta');
  var filtros = document.querySelectorAll('.filtro');
  var vacio = document.querySelector('.vacio');
  if (!tarjetas.length || !vacio) return;
  var LIMITE = 9, todasVisibles = false;
  var botonMas = document.getElementById('ver-todas-guias');
  if (botonMas) botonMas.addEventListener('click', function () { todasVisibles = true; aplicar(false); });
  function aplicar(desplazar) {
    var cat = location.hash.replace('#', '');
    if (validos.indexOf(cat) === -1) cat = 'todo';
    var visibles = 0, recortadas = 0;
    // En Navidad, con "Todo", las guías que ya salen en el bloque "Navidad gamer" no se repiten aquí
    var ocultarNavidad = cat === 'todo' && document.documentElement.classList.contains('navidad');
    tarjetas.forEach(function (t) {
      var ok = (cat === 'todo' || (t.dataset.cat || '').split(' ').indexOf(cat) !== -1) && !(ocultarNavidad && t.hasAttribute('data-navidad'));
      // Con "Todo" solo se ven las primeras 9; el botón "Ver todas" enseña el resto
      if (ok && botonMas && cat === 'todo' && !todasVisibles && visibles >= LIMITE) { ok = false; recortadas++; }
      t.hidden = !ok;
      if (ok) visibles++;
    });
    filtros.forEach(function (f) {
      var activo = f.dataset.filtro === cat;
      f.classList.toggle('activo', activo);
      if (activo) f.setAttribute('aria-current', 'true'); else f.removeAttribute('aria-current');
    });
    // El texto se pone desde aquí (no en el HTML) para que Google no lo lea.
    if (!visibles) vacio.textContent = 'Todavía no hay artículos en esta categoría. ¡Estamos preparando los primeros, vuelve pronto!';
    vacio.hidden = visibles > 0;
    if (botonMas) { botonMas.hidden = !recortadas; botonMas.textContent = 'Ver todas las guías (' + (visibles + recortadas) + ')'; }
    if (desplazar && cat !== 'todo') document.getElementById('articulos').scrollIntoView({ behavior: 'smooth' });
  }
  window.addEventListener('hashchange', function () { aplicar(true); });
  // Si se pulsa otra vez la misma categoría, el # no cambia y no hay «hashchange»: se aplica desde el clic
  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest && e.target.closest('a[href*="#"]');
    if (!a || a.host !== location.host || a.pathname !== location.pathname || a.hash !== location.hash) return;
    if (validos.indexOf(a.hash.slice(1)) !== -1) aplicar(true);
  });
  aplicar(location.hash.length > 1);
})();
