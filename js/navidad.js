// Toque navideño: se activa solo hasta el 7 de enero de 2027 (hora de Madrid) y luego desaparece.
(function () {
  var ahora = Date.now();
  if (ahora >= Date.parse('2027-01-07T00:00:00+01:00')) return;
  document.documentElement.classList.add('navidad');
  document.addEventListener('DOMContentLoaded', function () {
    var el = document.getElementById('cuenta-navidad');
    if (!el) return;
    var dias = Math.ceil((Date.parse('2026-12-24T00:00:00+01:00') - ahora) / 86400000);
    if (dias > 1) el.textContent = 'Faltan ' + dias + ' días para Nochebuena. Regalos, juegos gratis y rebajas para estas fiestas.';
    else if (dias === 1) el.textContent = '¡Mañana es Nochebuena! Aún llegas: los regalos digitales se envían al momento.';
    else el.textContent = '¡Felices fiestas! Juegos gratis y rebajas hasta Reyes.';
  });
})();
