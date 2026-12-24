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
    if (seccion.hasAttribute('data-respaldo')) respaldo(seccion);
  }

  // Sin ofertas vigentes (portada y /pc/): enseña los juegos que hoy cuestan la mitad o menos (en Steam o con clave) según /datos/precios.json,
  // que se actualiza solo cada mañana. Si los datos tienen más de 3 días, no enseña nada.
  function respaldo(seccion) {
    function json(url) { return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
    function euros(c) { return (c / 100).toFixed(2).replace('.', ',') + ' €'; }
    Promise.all([json('/datos/precios.json'), json('/buscar/juegos.json')]).then(function (res) {
      var datos = res[0], nombres = {};
      var dia = String(datos.actualizado).slice(0, 10);
      if (!(ahora - Date.parse(datos.actualizado) < 3 * 86400000)) return;
      res[1].forEach(function (j) { nombres[j[0]] = j[1]; });
      var lista = [];
      Object.keys(datos.juegos).forEach(function (id) {
        var s = datos.juegos[id].steam, ig = datos.juegos[id].ig;
        if (!nombres[id] || !s || s.fecha !== dia || s.inicial < 2000) return;
        var precio = s.final, tienda = 'Steam';
        if (ig && ig.stock && ig.fecha === dia && ig.precio < precio) { precio = ig.precio; tienda = 'Instant Gaming'; }
        var lo = datos.juegos[id].loaded;
        if (lo && lo.fecha === dia && lo.precio < precio) { precio = lo.precio; tienda = 'Loaded'; }
        if (precio * 2 > s.inicial) return;
        lista.push({ id: id, nombre: nombres[id], antes: s.inicial, precio: precio, tienda: tienda });
      });
      if (lista.length < 4) return;
      lista.sort(function (a, b) { return (b.antes - b.precio) - (a.antes - a.precio); });
      var caja = document.createElement('div');
      caja.className = 'respaldo-ofertas';
      var h = document.createElement('h3');
      h.textContent = 'Mientras tanto: juegos que hoy cuestan la mitad o menos';
      var ul = document.createElement('ul');
      lista.slice(0, 10).forEach(function (j) {
        var li = document.createElement('li'), a = document.createElement('a'), n = document.createElement('span'), p = document.createElement('span'), t = document.createElement('s'), f = document.createElement('strong');
        a.href = '/precios/' + encodeURIComponent(j.id) + '/';
        n.textContent = j.nombre;
        t.textContent = euros(j.antes);
        f.textContent = euros(j.precio);
        p.append(t, ' ', f, ' en ' + j.tienda);
        a.append(n, p); li.append(a); ul.append(li);
      });
      caja.append(h, ul);
      // Ocupa el sitio de la rejilla vacía, junto con el aviso de que las ofertas han terminado.
      var rejilla = seccion.querySelector('.rejilla-ofertas'), aviso = seccion.querySelector('.vacio-ofertas');
      if (aviso) rejilla.before(aviso);
      rejilla.before(caja);
    }).catch(function () {}); // sin datos, se queda solo el aviso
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
// Guías con ofertas (data-fin): no se quitan las tarjetas, pero al acabar la rebaja se avisa de que ese precio ya no vale.
(function () {
  var ahora = Date.now();
  document.querySelectorAll('article .oferta[data-fin]').forEach(function (o) {
    var fin = Date.parse(o.dataset.fin);
    if (isNaN(fin) || fin > ahora) return;
    o.classList.add('terminada');
    o.querySelectorAll('.sello-chollazo, .sello-barato, .oferta-descuento').forEach(function (e) { e.remove(); });
    o.querySelectorAll('.chollazo, .mas-barato').forEach(function (e) { e.classList.remove('chollazo', 'mas-barato'); });
    var aviso = document.createElement('p'), titulo = o.querySelector('h3');
    aviso.className = 'aviso-terminada';
    aviso.textContent = 'Oferta terminada: mira el precio actual en la tienda.';
    if (titulo) titulo.after(aviso);
  });
})();
// Buscador de la portada (móvil): lleva a /buscar/. Con JavaScript porque la página no permite enviar formularios.
(function () {
  var form = document.querySelector('.portada-busca form');
  if (!form) return;
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var q = form.querySelector('input').value.trim();
    location.assign('/buscar/' + (q ? '?q=' + encodeURIComponent(q) : ''));
  });
})();
