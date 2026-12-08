// Toque navideño: se activa solo hasta el 7 de enero de 2027 (hora de Madrid) y luego desaparece.
(function () {
  if (Date.now() < Date.parse('2027-01-07T00:00:00+01:00')) document.documentElement.classList.add('navidad');
})();
