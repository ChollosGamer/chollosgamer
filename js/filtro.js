// Filtro de artículos por categoría usando el # de la dirección (index.html#guias, #gratis...)
(function () {
  var validos = ['todo', 'guias', 'gratis', 'rebajas', 'pc', 'ps5', 'switch'];
  var tarjetas = document.querySelectorAll('.rejilla .tarjeta');
  var filtros = document.querySelectorAll('.filtro');
  var vacio = document.querySelector('.vacio');
  if (!tarjetas.length || !vacio) return;
  function aplicar(desplazar) {
    var cat = location.hash.replace('#', '');
    if (validos.indexOf(cat) === -1) cat = 'todo';
    var visibles = 0;
    tarjetas.forEach(function (t) {
      var ok = cat === 'todo' || (t.dataset.cat || '').split(' ').indexOf(cat) !== -1;
      t.hidden = !ok;
      if (ok) visibles++;
    });
    filtros.forEach(function (f) {
      var activo = f.dataset.filtro === cat;
      f.classList.toggle('activo', activo);
      if (activo) f.setAttribute('aria-current', 'true'); else f.removeAttribute('aria-current');
    });
    vacio.hidden = visibles > 0;
    if (desplazar && cat !== 'todo') document.getElementById('articulos').scrollIntoView({ behavior: 'smooth' });
  }
  window.addEventListener('hashchange', function () { aplicar(true); });
  aplicar(location.hash.length > 1);
})();
