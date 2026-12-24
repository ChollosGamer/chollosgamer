// Recuadro de ofertas de las guías de errores: pone el precio de hoy a las tarjetas de saldo
// (/datos/tarjetas.json) y, en las guías de PC, tres juegos muy rebajados (/datos/precios.json).
// Si los datos tienen más de 3 días no enseña precios.
(function () {
  var caja = document.querySelector('.recomendado');
  if (!caja || !window.fetch) return;

  function json(url) { return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function euros(c) { return (c / 100).toFixed(2).replace('.', ',') + ' €'; }
  function reciente(fecha) { return Date.now() - Date.parse(fecha) < 3 * 86400000; }
  function nuevo(etiqueta, texto) {
    var el = document.createElement(etiqueta);
    if (texto) el.textContent = texto;
    return el;
  }

  if (caja.dataset.tipo !== 'pc') {
    json('/datos/tarjetas.json').then(function (datos) {
      if (!reciente(datos.actualizado)) return;
      caja.querySelectorAll('[data-tarjeta]').forEach(function (li) {
        var precio = datos.precios[li.dataset.tarjeta];
        if (precio) li.querySelector('.recomendado-precio').textContent = 'desde ' + euros(precio);
      });
    }).catch(function () {}); // sin datos quedan los enlaces sin precio
    return;
  }

  var lista = caja.querySelector('.recomendado-rebajas');
  Promise.all([json('/datos/precios.json'), json('/buscar/juegos.json')]).then(function (res) {
    var datos = res[0], nombres = {}, juegos = [];
    if (!reciente(datos.actualizado)) return;
    var dia = String(datos.actualizado).slice(0, 10);
    res[1].forEach(function (j) { nombres[j[0]] = j[1]; });
    Object.keys(datos.juegos).forEach(function (id) {
      var s = datos.juegos[id].steam, ig = datos.juegos[id].ig;
      if (!nombres[id] || !s || s.fecha !== dia || s.desc < 50 || s.inicial < 2000) return;
      var precio = s.final, tienda = 'Steam';
      if (ig && ig.stock && ig.fecha === dia && ig.precio < precio) { precio = ig.precio; tienda = 'Instant Gaming'; }
      var lo = datos.juegos[id].loaded;
      if (lo && lo.fecha === dia && lo.precio < precio) { precio = lo.precio; tienda = 'Loaded'; }
      juegos.push({ id: id, nombre: nombres[id], antes: s.inicial, precio: precio, tienda: tienda });
    });
    juegos.sort(function (a, b) { return (b.antes - b.precio) - (a.antes - a.precio); });
    juegos = juegos.slice(0, 24);
    if (juegos.length < 3) return;
    // Cada guía enseña tres distintos de entre las 24 mayores rebajas (según su dirección).
    var n = 0, i;
    for (i = 0; i < location.pathname.length; i++) n = (n * 31 + location.pathname.charCodeAt(i)) % 9973;
    var paso = Math.floor(juegos.length / 3);
    for (i = 0; i < 3; i++) {
      var j = juegos[(n + i * paso) % juegos.length];
      var li = nuevo('li'), precio = nuevo('span'), a = nuevo('a', 'Ver precios →');
      precio.className = 'recomendado-precio';
      precio.append(nuevo('s', euros(j.antes)), ' ' + euros(j.precio) + ' en ' + j.tienda);
      a.href = '/precios/' + encodeURIComponent(j.id) + '/';
      li.append(nuevo('strong', j.nombre), ' ', precio, ' ', a);
      lista.append(li);
    }
    caja.querySelector('.recomendado-titulo').textContent = 'Juegos de PC muy rebajados hoy';
  }).catch(function () {}); // sin datos queda el enlace a las ofertas
})();
