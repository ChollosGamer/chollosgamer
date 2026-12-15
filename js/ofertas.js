// Ofertas de la semana: oculta las que ya han caducado (data-caduca) y avisa si no queda ninguna.
(function () {
  var seccion = document.getElementById('ofertas');
  if (!seccion) return;
  var ahora = Date.now();
  var quedan = 0;
  seccion.querySelectorAll('.oferta').forEach(function (o) {
    var fin = Date.parse(o.dataset.caduca || '');
    if (!isNaN(fin) && fin <= ahora) o.hidden = true;
    else if (Date.parse(o.dataset.desde || '') > ahora) o.hidden = true;
    else if (seccion.classList.contains('ofertas-compactas') && quedan >= 10) o.hidden = true;
    else quedan++;
  });
  if (quedan === 0) {
    seccion.querySelector('.rejilla-ofertas').hidden = true;
    var aviso = seccion.querySelector('.vacio-ofertas');
    // El texto se pone desde aquí (no en el HTML) para que Google y los lectores no lo vean cuando hay ofertas.
    if (aviso) { aviso.textContent = 'Estas ofertas ya han terminado. ¡Estamos preparando las siguientes!'; aviso.hidden = false; }
  }
})();
// Chollos de consola en la portada: misma regla de caducidad; si no queda ninguno, se oculta la sección.
(function () {
  var seccion = document.getElementById('ofertas-consola');
  if (!seccion) return;
  var ahora = Date.now(), quedan = 0;
  seccion.querySelectorAll('.oferta').forEach(function (o) {
    var fin = Date.parse(o.dataset.caduca || '');
    if (!isNaN(fin) && fin <= ahora) o.hidden = true; else quedan++;
  });
  if (!quedan) seccion.hidden = true;
})();
// Filtro «Para jugar con amigos» en /pc/ (#amigos): enseña solo las ofertas con data-amigos.
(function () {
  var botones = document.querySelectorAll('[data-amigos-filtro]');
  var seccion = document.getElementById('ofertas');
  if (!botones.length || !seccion) return;
  function aplicar(modo) {
    seccion.querySelectorAll('.oferta').forEach(function (o) {
      o.classList.toggle('fuera-amigos', modo === 'amigos' && !o.hasAttribute('data-amigos'));
    });
    botones.forEach(function (b) {
      var on = b.dataset.amigosFiltro === modo;
      b.classList.toggle('activo', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }
  botones.forEach(function (b) {
    b.addEventListener('click', function () {
      aplicar(b.dataset.amigosFiltro);
      if (history.replaceState) history.replaceState(null, '', b.dataset.amigosFiltro === 'amigos' ? '#amigos' : '#ofertas');
    });
  });
  if (location.hash === '#amigos') { aplicar('amigos'); seccion.scrollIntoView(); }
})();
