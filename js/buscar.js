/* Buscador general de ChollosGamer: todo en el navegador, con el índice /buscar/indice.json. No se envía nada a ningún sitio. */
(function () {
  var form = document.getElementById('buscador-general');
  if (!form) return;
  var input = document.getElementById('q'), lista = document.getElementById('buscar-resultados');
  var resumen = document.getElementById('buscar-resumen'), ayuda = document.getElementById('buscar-ayuda');
  function normal(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9ñ ]+/g, ' ').replace(/\s+/g, ' ').trim(); }
  var VACIAS = { de: 1, la: 1, el: 1, en: 1, y: 1, a: 1, los: 1, las: 1, un: 1, una: 1, mi: 1, me: 1, que: 1, del: 1, al: 1, con: 1, para: 1, por: 1, se: 1, lo: 1, es: 1 };
  var datos = null;
  function preparar(d) {
    var ahora = Date.now();
    return d.filter(function (x) { return !x.fin || Date.parse(x.fin) > ahora; }).map(function (x) {
      x.nt = normal(x.t); x.todo = x.nt + ' ' + normal(x.d) + ' ' + normal(x.k) + ' ' + (x.b || ''); return x;
    });
  }
  function buscar(q) {
    var palabras = normal(q).split(' ').filter(function (p) { return p && !VACIAS[p]; });
    if (!palabras.length) return [];
    return datos.map(function (x) {
      var pts = 0;
      for (var i = 0; i < palabras.length; i++) {
        var p = palabras[i];
        if (x.todo.indexOf(p) === -1) return null;
        if ((' ' + x.nt + ' ').indexOf(' ' + p) !== -1) pts += 3; else if (x.nt.indexOf(p) !== -1) pts += 2; else pts += 1;
      }
      if (x.nt.indexOf(palabras.join(' ')) !== -1) pts += 4;
      if (x.k === 'Oferta') pts += 1;
      return { x: x, pts: pts };
    }).filter(Boolean).sort(function (a, b) { return b.pts - a.pts || a.x.t.localeCompare(b.x.t, 'es'); }).slice(0, 40);
  }
  function pintar(q) {
    lista.textContent = '';
    if (!q) { resumen.textContent = ''; ayuda.hidden = false; return; }
    var r = buscar(q);
    resumen.textContent = r.length ? (r.length === 40 ? 'Los 40 resultados que más encajan con «' + q + '»' : r.length + (r.length === 1 ? ' resultado' : ' resultados') + ' para «' + q + '»') : 'No hemos encontrado nada para «' + q + '». Prueba con menos palabras.';
    ayuda.hidden = r.length > 0;
    r.forEach(function (o) {
      var li = document.createElement('li'), a = document.createElement('a'), et = document.createElement('span'), p = document.createElement('p');
      et.className = 'etiqueta buscar-tipo'; et.textContent = o.x.k;
      a.href = o.x.u; a.textContent = o.x.t;
      p.textContent = o.x.d;
      li.appendChild(et); li.appendChild(a); if (o.x.d) li.appendChild(p);
      lista.appendChild(li);
    });
  }
  var q0 = new URLSearchParams(location.search).get('q') || '';
  input.value = q0;
  fetch('/buscar/indice.json', { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (d) {
    datos = preparar(d); pintar(input.value.trim());
  }).catch(function () { resumen.textContent = 'No se ha podido cargar el buscador. Recarga la página.'; });
  var t;
  input.addEventListener('input', function () {
    clearTimeout(t);
    t = setTimeout(function () {
      if (!datos) return;
      var q = input.value.trim(); pintar(q);
      history.replaceState(null, '', q ? '?q=' + encodeURIComponent(q) : location.pathname);
    }, 150);
  });
  form.addEventListener('submit', function (e) { e.preventDefault(); if (datos) pintar(input.value.trim()); });
  input.focus();
})();
