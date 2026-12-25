// «Avísame cuando baje»: lista de juegos guardada solo en este navegador (localStorage).
// En /precios/<juego>/ el botón guarda el juego con el precio más barato de ese día.
// En /mi-lista/ se compara con los precios de hoy (datos/precios.json, que se actualiza cada mañana).
(function () {
  var CLAVE = 'chollosgamer-mi-lista';
  function leer() { try { return JSON.parse(localStorage.getItem(CLAVE)) || {}; } catch (e) { return {}; } }
  function guardar(l) { try { localStorage.setItem(CLAVE, JSON.stringify(l)); } catch (e) {} }
  function euros(c) { return (c / 100).toFixed(2).replace('.', ',') + ' €'; }
  function hoyISO() { var d = new Date(); return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); }
  function contar(n) { if (window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: 'mi-lista-' + n, title: 'Mi lista', event: true }); }

  // Botón en la página de un juego
  var boton = document.getElementById('ml-boton');
  if (boton) {
    var id = boton.dataset.juego;
    var pintar = function () {
      var dentro = !!leer()[id];
      boton.textContent = dentro ? '★ En tu lista: te avisamos aquí cuando baje' : '☆ Avísame cuando baje';
      boton.setAttribute('aria-pressed', dentro ? 'true' : 'false');
      document.getElementById('ml-ver').hidden = !dentro;
    };
    boton.hidden = false;
    boton.addEventListener('click', function () {
      var l = leer();
      if (l[id]) { delete l[id]; contar('quitar'); }
      else { l[id] = { nombre: boton.dataset.nombre, precio: parseInt(boton.dataset.precio, 10) || 0, fecha: hoyISO() }; contar('guardar'); }
      guardar(l); pintar();
    });
    pintar();
  }

  // Página /mi-lista/
  var caja = document.getElementById('ml-lista');
  if (!caja) return;
  var lista = leer();
  var ids = Object.keys(lista);
  var vacia = document.getElementById('ml-vacia');
  if (!ids.length) { vacia.hidden = false; return; }
  fetch('/datos/precios.json', { cache: 'no-cache' }).then(function (r) { return r.json(); }).then(function (datos) {
    var hoy = (datos.actualizado || '').slice(0, 10);
    var filas = ids.map(function (id) {
      var g = (datos.juegos || {})[id] || {};
      var s = g.steam && g.steam.fecha === hoy ? g.steam : null;
      var i = g.ig && g.ig.fecha === hoy && g.ig.stock ? g.ig : null;
      var lo = g.loaded && g.loaded.fecha === hoy ? g.loaded : null;
      var ahora = null, donde = '';
      if (s && !s.gratis) { ahora = s.final; donde = 'Steam'; }
      if (i && (ahora === null || i.precio < ahora)) { ahora = i.precio; donde = 'Instant Gaming'; }
      if (lo && (ahora === null || lo.precio < ahora)) { ahora = lo.precio; donde = 'Loaded'; }
      return { id: id, j: lista[id], ahora: ahora, donde: donde, rebaja: s && s.desc ? s.desc : 0 };
    });
    filas.sort(function (a, b) {
      var da = a.ahora === null ? 0 : a.j.precio - a.ahora, db = b.ahora === null ? 0 : b.j.precio - b.ahora;
      return db - da;
    });
    var bajan = 0;
    filas.forEach(function (f) {
      var tarjeta = document.createElement('div');
      tarjeta.className = 'ml-juego';
      var estado = 'Aún no tenemos el precio de hoy.', clase = 'ml-igual';
      if (f.ahora !== null) {
        var dif = f.j.precio - f.ahora;
        if (dif > 0) { estado = '¡Ha bajado ' + euros(dif) + '! Ahora ' + euros(f.ahora) + ' en ' + f.donde + '.'; clase = 'ml-baja'; bajan++; }
        else if (dif < 0) { estado = 'Ha subido: ahora ' + euros(f.ahora) + ' en ' + f.donde + '.'; clase = 'ml-sube'; }
        else { estado = 'Sigue igual: ' + euros(f.ahora) + ' en ' + f.donde + '.'; }
      }
      var a = document.createElement('a'); a.href = '/precios/' + f.id + '/'; a.textContent = f.j.nombre;
      var h = document.createElement('h2'); h.appendChild(a);
      var p1 = document.createElement('p'); p1.className = clase; p1.textContent = estado;
      var p2 = document.createElement('p'); p2.className = 'ml-desde';
      p2.textContent = 'Cuando lo guardaste (' + f.j.fecha.split('-').reverse().join('/') + '): ' + euros(f.j.precio) + (f.rebaja ? '. Hoy Steam lo tiene al -' + f.rebaja + ' %.' : '.');
      var quitar = document.createElement('button'); quitar.type = 'button'; quitar.className = 'ml-quitar'; quitar.textContent = 'Quitar';
      quitar.addEventListener('click', function () { var l = leer(); delete l[f.id]; guardar(l); tarjeta.remove(); if (!caja.children.length) vacia.hidden = false; });
      tarjeta.appendChild(h); tarjeta.appendChild(p1); tarjeta.appendChild(p2); tarjeta.appendChild(quitar);
      caja.appendChild(tarjeta);
    });
    var res = document.getElementById('ml-resumen');
    res.textContent = bajan ? (bajan === 1 ? '1 juego de tu lista ha bajado de precio.' : bajan + ' juegos de tu lista han bajado de precio.') : 'Ninguno de tus juegos ha bajado todavía. Vuelve otro día: los precios se actualizan cada mañana.';
    res.hidden = false;
  }).catch(function () {
    vacia.textContent = 'No hemos podido cargar los precios de hoy. Prueba otra vez en un rato.';
    vacia.hidden = false;
  });
})();
