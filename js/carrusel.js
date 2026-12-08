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

  var diapos = Array.prototype.slice.call(carrusel.querySelectorAll('.diapo'));
  if (diapos.length < 2) return;

  var controles = carrusel.querySelector('.carrusel-controles');
  var puntos = carrusel.querySelector('.carrusel-puntos');
  var botonPausa = carrusel.querySelector('.carrusel-pausa');
  var sinMovimiento = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var actual = 0;
  var pausado = sinMovimiento;
  var encima = false;
  var temporizador = null;
  var INTERVALO = 7000;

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
    if (!pausado && !encima) temporizador = setInterval(function () { mostrar(actual + 1); }, INTERVALO);
    carrusel.querySelector('.diapositivas').setAttribute('aria-live', pausado ? 'polite' : 'off');
  }

  function actualizarPausa() {
    botonPausa.textContent = pausado ? '▶' : '❚❚';
    botonPausa.setAttribute('aria-label', pausado ? 'Reanudar el carrusel' : 'Pausar el carrusel');
  }

  carrusel.querySelector('[data-accion="anterior"]').addEventListener('click', function () { mostrar(actual - 1); reiniciar(); });
  carrusel.querySelector('[data-accion="siguiente"]').addEventListener('click', function () { mostrar(actual + 1); reiniciar(); });
  botonPausa.addEventListener('click', function () { pausado = !pausado; actualizarPausa(); reiniciar(); });

  // Se para mientras el ratón o el foco del teclado están dentro
  carrusel.addEventListener('mouseenter', function () { encima = true; reiniciar(); });
  carrusel.addEventListener('mouseleave', function () { encima = false; reiniciar(); });
  carrusel.addEventListener('focusin', function () { encima = true; reiniciar(); });
  carrusel.addEventListener('focusout', function (e) {
    if (!carrusel.contains(e.relatedTarget)) { encima = false; reiniciar(); }
  });

  // Deslizar con el dedo en el móvil
  var inicioX = null;
  carrusel.addEventListener('touchstart', function (e) { inicioX = e.touches[0].clientX; }, { passive: true });
  carrusel.addEventListener('touchend', function (e) {
    if (inicioX === null) return;
    var dx = e.changedTouches[0].clientX - inicioX;
    if (Math.abs(dx) > 50) { mostrar(actual + (dx < 0 ? 1 : -1)); reiniciar(); }
    inicioX = null;
  }, { passive: true });

  carrusel.classList.add('con-js');
  controles.hidden = false;
  mostrar(0);
  actualizarPausa();
  reiniciar();
})();
