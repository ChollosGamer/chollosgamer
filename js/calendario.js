// Calendario de rebajas: busca en data-eventos la próxima rebaja (o la que está en marcha)
// y pinta cuántos días faltan. Fechas en hora de Madrid, solo el día.
(function () {
  var caja = document.querySelector('.cal-proximo');
  if (!caja) return;
  var eventos;
  try { eventos = JSON.parse(caja.dataset.eventos); } catch (e) { return; }
  var titulo = caja.querySelector('strong');
  var detalle = caja.querySelector('span');
  var MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

  function hoyMadrid() {
    // Día de hoy en Madrid como AAAA-MM-DD
    var p = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Madrid', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
    return p.slice(0, 10);
  }
  function dias(a, b) { return Math.round((Date.parse(b) - Date.parse(a)) / 86400000); }
  function bonita(f) { var d = f.split('-'); return +d[2] + ' de ' + MESES[+d[1] - 1] + ' de ' + d[0]; }

  var hoy = hoyMadrid();
  for (var i = 0; i < eventos.length; i++) {
    var ev = eventos[i];
    if (hoy > ev.f) continue;
    if (hoy < ev.i) {
      var n = dias(hoy, ev.i);
      titulo.textContent = ev.n + (ev.s ? ': empieza en ' : ': empiezan en ') + n + (n === 1 ? ' día' : ' días');
    } else {
      var q = dias(hoy, ev.f);
      titulo.textContent = '¡' + ev.n + ' en marcha! ' + (q === 0 ? (ev.s ? 'Termina hoy' : 'Terminan hoy') : 'Quedan ' + q + (q === 1 ? ' día' : ' días'));
    }
    detalle.textContent = 'Del ' + bonita(ev.i) + ' al ' + bonita(ev.f);
    return;
  }
  titulo.textContent = 'Pronto pondremos las próximas fechas';
  detalle.textContent = 'Valve aún no ha anunciado más rebajas';
})();
