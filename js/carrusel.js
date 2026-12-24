// Carrusel de la portada: alterna diapositivas, quita las caducadas y se puede pausar.
(function () {
  var carrusel = document.querySelector('.carrusel');
  if (!carrusel) return;
  var ahora = Date.now();

  // Quitar las diapositivas cuya fecha data-caduca ya ha pasado
  carrusel.querySelectorAll('.diapo[data-caduca]').forEach(function (d) {
    var fin = Date.parse(d.dataset.caduca);
    if (!isNaN(fin) && fin <= ahora) d.remove();
  });
  // Y las que aún no tocan (data-desde): salen solas a esa hora
  carrusel.querySelectorAll('.diapo[data-desde]').forEach(function (d) {
    var ini = Date.parse(d.dataset.desde);
    if (!isNaN(ini) && ini > ahora) d.remove();
  });

  var diapos = Array.prototype.slice.call(carrusel.querySelectorAll('.diapo'));
  if (diapos.length < 2) return;

  var controles = carrusel.querySelector('.carrusel-controles');
  var puntos = carrusel.querySelector('.carrusel-puntos');
  var botonPausa = carrusel.querySelector('.carrusel-pausa');
  var actual = 0;
  // Con «reducir movimiento» activado empieza parado; el botón ▶ lo pone en marcha si se quiere
  var pausado = !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
  var conRaton = false, conFoco = false;   // parada temporal: ratón encima o teclado dentro
  var temporizador = null;
  var INTERVALO = 25000;

  diapos.forEach(function (d, i) {
    d.setAttribute('aria-label', (i + 1) + ' de ' + diapos.length);
    var p = document.createElement('button');
    p.type = 'button';
    p.className = 'carrusel-punto';
    p.setAttribute('aria-label', 'Ir a la diapositiva ' + (i + 1));
    p.addEventListener('click', function () { mostrar(i); reiniciar(); });
    puntos.appendChild(p);
  });

  function mostrar(n) {
    actual = (n + diapos.length) % diapos.length;
    diapos.forEach(function (d, i) {
      var activa = i === actual;
      d.classList.toggle('activa', activa);
      d.setAttribute('aria-hidden', activa ? 'false' : 'true');
      // Que el teclado no entre en los enlaces de las diapositivas ocultas
      d.querySelectorAll('a, button').forEach(function (e) {
        if (activa) e.removeAttribute('tabindex'); else e.setAttribute('tabindex', '-1');
      });
    });
    puntos.querySelectorAll('.carrusel-punto').forEach(function (p, i) {
      if (i === actual) p.setAttribute('aria-current', 'true'); else p.removeAttribute('aria-current');
    });
  }

  function reiniciar() {
    clearInterval(temporizador);
    temporizador = null;
    var parado = pausado || conRaton || conFoco;
    if (!parado) temporizador = setInterval(function () { mostrar(actual + 1); }, INTERVALO);
    carrusel.querySelector('.diapositivas').setAttribute('aria-live', parado ? 'polite' : 'off');
  }

  function actualizarPausa() {
    botonPausa.textContent = pausado ? '▶' : '❚❚';
    botonPausa.setAttribute('aria-label', pausado ? 'Reanudar el carrusel' : 'Pausar el carrusel');
  }

  carrusel.querySelector('[data-accion="anterior"]').addEventListener('click', function () { mostrar(actual - 1); reiniciar(); });
  carrusel.querySelector('[data-accion="siguiente"]').addEventListener('click', function () { mostrar(actual + 1); reiniciar(); });
  botonPausa.addEventListener('click', function () { pausado = !pausado; actualizarPausa(); reiniciar(); });

  // No cambiar de diapositiva mientras se lee con el ratón encima o se recorre con el teclado (se perdería el foco)
  carrusel.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') { conRaton = true; reiniciar(); } });
  carrusel.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') { conRaton = false; reiniciar(); } });
  carrusel.addEventListener('focusin', function (e) {
    // En los botones de control solo cuenta el foco del teclado: tras un clic, el carrusel sigue
    conFoco = !controles.contains(e.target) || e.target.matches(':focus-visible');
    reiniciar();
  });
  carrusel.addEventListener('focusout', function (e) {
    // Si solo se ha cambiado de ventana, el foco sigue dentro (activeElement) y no se reanuda
    if (!carrusel.contains(e.relatedTarget) && !carrusel.contains(document.activeElement)) { conFoco = false; reiniciar(); }
  });

  // Deslizar con el dedo en el móvil (solo si el gesto es claramente horizontal: al bajar por la página no cambia)
  var inicioX = null, inicioY = 0;
  carrusel.addEventListener('touchstart', function (e) {
    inicioX = e.touches.length === 1 ? e.touches[0].clientX : null;
    inicioY = e.touches[0].clientY;
  }, { passive: true });
  carrusel.addEventListener('touchcancel', function () { inicioX = null; }, { passive: true });
  carrusel.addEventListener('touchend', function (e) {
    if (inicioX === null) return;
    var dx = e.changedTouches[0].clientX - inicioX;
    var dy = e.changedTouches[0].clientY - inicioY;
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.5) { mostrar(actual + (dx < 0 ? 1 : -1)); reiniciar(); }
    inicioX = null;
  }, { passive: true });

  carrusel.classList.add('con-js');
  controles.hidden = false;
  mostrar(0);
  actualizarPausa();
  reiniciar();
})();
