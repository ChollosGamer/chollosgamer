// Toque navideño: se activa solo hasta el 7 de enero de 2027 (hora de Madrid) y luego desaparece.
(function () {
  if (Date.now() >= Date.parse('2027-01-07T00:00:00+01:00')) return;
  document.documentElement.classList.add('navidad');

  // Día de hoy en hora de Madrid (medianoche UTC de esa fecha), para contar días de calendario
  function hoyMadrid() {
    var d = new Date();
    try {
      var p = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Madrid', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(d);
      var v = {}; p.forEach(function (x) { v[x.type] = x.value; });
      return Date.UTC(+v.year, +v.month - 1, +v.day);
    } catch (e) {
      return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
    }
  }
  function dias(y, m, d) { return Math.round((Date.UTC(y, m - 1, d) - hoyMadrid()) / 86400000); }

  function texto() {
    var noche = dias(2026, 12, 24), reyes = dias(2027, 1, 6);
    if (noche > 1) return 'Faltan ' + noche + ' días para Nochebuena. Regalos, juegos gratis y rebajas para estas fiestas.';
    if (noche === 1) return '¡Mañana es Nochebuena! Aún llegas: los regalos digitales se envían al momento.';
    if (noche === 0) return '¡Hoy es Nochebuena! Los regalos digitales se envían al momento.';
    if (noche === -1) return '¡Feliz Navidad! Juegos gratis y rebajas hasta Reyes.';
    if (reyes > 1) return 'Faltan ' + reyes + ' días para Reyes. Juegos gratis y rebajas para estas fiestas.';
    if (reyes === 1) return '¡Mañana es el Día de Reyes! Los regalos digitales se envían al momento.';
    return '¡Feliz Día de Reyes!';
  }

  document.addEventListener('DOMContentLoaded', function () {
    var el = document.getElementById('cuenta-navidad');
    if (!el) return;
    function pintar() { el.textContent = texto(); }
    pintar();
    setInterval(pintar, 60000); // si la página se queda abierta, cambia sola a medianoche
  });
})();
