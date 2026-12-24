/* Buscador general de ChollosGamer: todo en el navegador, con el índice /buscar/indice.json. No se envía nada a ningún sitio. */
(function () {
  var form = document.getElementById('buscador-general');
  if (!form) return;
  var input = document.getElementById('q'), lista = document.getElementById('buscar-resultados');
  var resumen = document.getElementById('buscar-resumen'), ayuda = document.getElementById('buscar-ayuda');
  function normal(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9ñ ]+/g, ' ').replace(/\s+/g, ' ').trim(); }
  var VACIAS = { de: 1, la: 1, el: 1, en: 1, y: 1, a: 1, los: 1, las: 1, un: 1, una: 1, mi: 1, me: 1, que: 1, del: 1, al: 1, con: 1, para: 1, por: 1, se: 1, lo: 1, es: 1 };
  var datos = null, juegos = [], precios = null, cajaPrecios = document.getElementById('buscar-precios');
  function euros(c) { return (c / 100).toFixed(2).replace('.', ',').replace(/\B(?=(\d{3})+,)/g, '.') + ' €'; }
  function dias(f) { return (Date.now() - Date.parse(f + 'T12:00:00Z')) / 864e5; }
  /* Precios del día: Steam y Loaded de hoy o ayer; Instant Gaming de hace 3 días como mucho y con stock (igual que en /precios/) */
  function ofertaDe(id) {
    var g = precios && precios.juegos[id];
    if (!g || !g.steam || dias(g.steam.fecha) > 2.5) return null;
    var ig = g.ig && g.ig.stock && dias(g.ig.fecha) <= 3.5 ? g.ig : null;
    var lo = g.loaded && dias(g.loaded.fecha) <= 2.5 ? g.loaded : null;
    return { steam: g.steam, clave: lo && (!ig || lo.precio < ig.precio) ? lo : ig };
  }
  function buscarJuegos(q) {
    var palabras = normal(q).split(' ').filter(function (p) { return p && !VACIAS.hasOwnProperty(p); });
    if (!palabras.length) return [];
    return juegos.map(function (j) {
      var pts = 0;
      for (var i = 0; i < palabras.length; i++) {
        if (j.n.indexOf(palabras[i]) === -1) return null;
        pts += (' ' + j.n).indexOf(' ' + palabras[i]) !== -1 ? 2 : 1;
      }
      if (j.n.indexOf(palabras.join(' ')) === 0) pts += 4; else if (j.n.indexOf(palabras.join(' ')) !== -1) pts += 2;
      return { j: j, pts: pts };
    }).filter(Boolean).sort(function (a, b) { return b.pts - a.pts || a.j.n.length - b.j.n.length; }).slice(0, 8).map(function (o) { return o.j; });
  }
  function pintarPrecios(q) {
    if (!cajaPrecios) return {};
    cajaPrecios.textContent = '';
    var vistos = {};
    var r = q && juegos.length && precios ? buscarJuegos(q) : [];
    cajaPrecios.hidden = !r.length;
    if (!r.length) return vistos;
    var h = document.createElement('h2'); h.className = 'buscar-precios-titulo'; h.textContent = 'Precios de hoy';
    cajaPrecios.appendChild(h);
    var ul = document.createElement('ul'); ul.className = 'buscar-precios-lista';
    r.forEach(function (j) {
      vistos['/precios/' + j.id + '/'] = 1;
      var o = ofertaDe(j.id), li = document.createElement('li'), a = document.createElement('a'), p = document.createElement('p');
      a.href = '/precios/' + j.id + '/'; a.textContent = j.t;
      li.appendChild(a);
      if (o) {
        var mejor = o.clave && o.clave.precio < o.steam.final ? o.clave.precio : o.steam.final;
        var b = document.createElement('strong'); b.className = 'buscar-precio'; b.textContent = euros(mejor);
        li.appendChild(b);
        var txt = 'Steam: ' + euros(o.steam.final) + (o.steam.desc ? ' (-' + o.steam.desc + ' %)' : '') + (o.clave ? '. Clave: ' + euros(o.clave.precio) : '') + '.';
        p.textContent = txt;
      } else p.textContent = 'Mira el precio de hoy y el historial en su página.';
      li.appendChild(p);
      var ver = document.createElement('a'); ver.className = 'buscar-precio-ver'; ver.href = a.href; ver.textContent = 'Ver comparación y gráfica →';
      li.appendChild(ver);
      ul.appendChild(li);
    });
    cajaPrecios.appendChild(ul);
    return vistos;
  }
  function preparar(d) {
    var ahora = Date.now();
    return d.filter(function (x) { return !x.fin || Date.parse(x.fin) > ahora; }).map(function (x) {
      x.nt = normal(x.t); x.todo = x.nt + ' ' + normal(x.d) + ' ' + normal(x.k) + ' ' + (x.b || ''); return x;
    });
  }
  function buscar(q) {
    var palabras = normal(q).split(' ').filter(function (p) { return p && !VACIAS.hasOwnProperty(p); });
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
    var vistos = pintarPrecios(q);
    if (!q) { resumen.textContent = ''; ayuda.hidden = false; return; }
    var r = buscar(q).filter(function (o) { return !vistos[o.x.u]; });
    resumen.textContent = !r.length && cajaPrecios && !cajaPrecios.hidden ? '' : r.length ? (r.length === 40 ? 'Los 40 resultados que más encajan con «' + q + '»' : r.length + (r.length === 1 ? ' resultado' : ' resultados') + ' para «' + q + '»') : 'No hemos encontrado nada para «' + q + '». Prueba con menos palabras.';
    ayuda.hidden = r.length > 0 || cajaPrecios && !cajaPrecios.hidden;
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
  /* Nombres y precios de los juegos de /precios/: si no cargan, el buscador sigue funcionando sin ellos */
  function sinFallo(url) { return fetch(url, { credentials: 'same-origin' }).then(function (r) { return r.json(); }).catch(function () { return null; }); }
  Promise.all([fetch('/buscar/indice.json', { credentials: 'same-origin' }).then(function (r) { return r.json(); }), sinFallo('/buscar/juegos.json'), sinFallo('/datos/precios.json')]).then(function (res) {
    datos = preparar(res[0]);
    juegos = (res[1] || []).map(function (x) { return { id: x[0], t: x[1], n: normal(x[1]) }; });
    precios = res[2];
    pintar(input.value.trim());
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
