// Cuenta atrás de las rebajas: lee data-inicio y data-fin (con zona horaria) del bloque .cuenta-atras.
(function () {
  var caja = document.querySelector('.cuenta-atras');
  if (!caja) return;
  var inicio = Date.parse(caja.dataset.inicio);
  var fin = Date.parse(caja.dataset.fin);
  var titulo = caja.querySelector('strong');
  var detalle = caja.querySelector('span');
  if (isNaN(inicio) || isNaN(fin) || !titulo || !detalle) return;

  function falta(ms) {
    var min = Math.floor(ms / 60000);
    var d = Math.floor(min / 1440), h = Math.floor((min % 1440) / 60), m = min % 60;
    if (d > 0) return d + (d === 1 ? ' día' : ' días') + ' y ' + h + (h === 1 ? ' hora' : ' horas');
    return h + ' h y ' + m + ' min';
  }

  function pintar() {
    var ahora = Date.now();
    if (ahora < inicio) {
      titulo.textContent = 'Empiezan en ' + falta(inicio - ahora);
      detalle.textContent = 'Jueves 17 de diciembre a las 19:00 (hora peninsular)';
    } else if (ahora < fin) {
      titulo.textContent = '¡Ya están en marcha! Quedan ' + falta(fin - ahora);
      detalle.textContent = 'Terminan el lunes 4 de enero a las 19:00 (hora peninsular)';
    } else {
      titulo.textContent = 'Las Rebajas de Invierno de 2026 ya han terminado';
      detalle.textContent = 'Las próximas grandes rebajas están en nuestro calendario de rebajas de Steam';
      clearInterval(reloj);
    }
  }
  var reloj = setInterval(pintar, 30000);
  pintar();
})();
