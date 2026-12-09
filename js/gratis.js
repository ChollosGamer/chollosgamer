// Juegos gratis de la semana: oculta los que ya han caducado (data-caduca) y avisa si no queda ninguno.
(function () {
  var seccion = document.getElementById('gratis-semana');
  if (!seccion) return;
  var ahora = Date.now();
  var quedan = 0;
  seccion.querySelectorAll('.gratis-item').forEach(function (o) {
    var fin = Date.parse(o.dataset.caduca || '');
    if (!isNaN(fin) && fin <= ahora) o.hidden = true; else quedan++;
  });
  if (quedan === 0) {
    seccion.querySelector('.rejilla-ofertas').hidden = true;
    var aviso = seccion.querySelector('.vacio-ofertas');
    // El texto se pone desde aquí (no en el HTML) para que Google y los lectores no lo vean cuando hay juegos.
    if (aviso) { aviso.innerHTML = 'Estamos actualizando los juegos gratis de esta semana. Mientras tanto, mira el <a href="/articulos/juegos-gratis-semana.html">calendario de juegos gratis</a>.'; aviso.hidden = false; }
  }
})();
