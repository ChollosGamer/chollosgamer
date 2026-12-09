/* ¿Lo mueve mi PC? · Lógica (todo en el navegador, no se envía nada a ningún sitio) */
(function () {
  var D = window.LO_MUEVE;
  var form = document.getElementById('lm-form');
  if (!D || !form) return;

  var selCpu = document.getElementById('lm-cpu');
  var selGpu = document.getElementById('lm-gpu');
  var selRam = document.getElementById('lm-ram');
  var selJuego = document.getElementById('lm-juego');
  var caja = document.getElementById('lm-resultado');
  var lista = document.getElementById('lm-lista');
  var bloqueLista = document.getElementById('lm-todos');

  var NIVELES = [
    { clase: 'nivel-0', titulo: 'No llega a los mínimos', ajustes: 'Puede que ni arranque o que vaya a tirones. Mira abajo qué pieza se queda corta.' },
    { clase: 'nivel-1', titulo: 'Funciona, pero justito', ajustes: 'Gráficos en bajo a 1080p (o 720p). Activa DLSS, FSR o XeSS en modo rendimiento si tu gráfica lo tiene.' },
    { clase: 'nivel-2', titulo: 'Va bien en medio', ajustes: 'Gráficos en medio a 1080p. Con el escalado (DLSS/FSR) en modo calidad ganarás fluidez.' },
    { clase: 'nivel-3', titulo: 'Va genial en alto', ajustes: 'Gráficos en alto a 1080p, alrededor de 60 FPS.' },
    { clase: 'nivel-4', titulo: 'Lo mueve en ultra', ajustes: 'Todo en ultra a 1080p, o en alto a 1440p.' },
    { clase: 'nivel-5', titulo: 'Le sobra potencia', ajustes: 'Ultra a 1440p sin despeinarse, e incluso 4K con escalado.' }
  ];
  var CORTO = ['No llega', 'Justito', 'Medio', 'Alto', 'Ultra', 'Ultra 1440p+'];

  function llenar(sel, grupos) {
    Object.keys(grupos).forEach(function (g) {
      var og = document.createElement('optgroup');
      og.label = g;
      grupos[g].forEach(function (p) {
        var o = document.createElement('option');
        o.value = p[0]; o.textContent = p[0]; o.dataset.p = p[1];
        og.appendChild(o);
      });
      sel.appendChild(og);
    });
  }
  llenar(selGpu, D.graficas);
  llenar(selCpu, D.procesadores);
  D.ram.forEach(function (r) {
    var o = document.createElement('option'); o.value = r; o.textContent = r + ' GB'; selRam.appendChild(o);
  });
  D.juegos.slice().sort(function (a, b) { return a.nombre.localeCompare(b.nombre, 'es'); }).forEach(function (j) {
    var o = document.createElement('option'); o.value = j.id; o.textContent = j.nombre; selJuego.appendChild(o);
  });

  function puntos(sel) { var o = sel.options[sel.selectedIndex]; return o && o.dataset.p ? +o.dataset.p : null; }

  /* Nivel de una pieza frente a los requisitos: 0 no llega … 5 sobrada */
  /* corte: a partir de qué punto entre mínimo y recomendado pasa de "justito" a "medio"
     (el procesador pesa algo menos en los FPS, así que con él somos un poco más generosos) */
  function nivelPieza(x, min, rec, corte) {
    if (x < min * 0.9) return 0;
    if (rec <= min) return x >= rec * 1.6 ? (x >= rec * 2.4 ? 5 : 4) : 3;
    if (x < rec * 0.95) return (x - min) / (rec - min) < corte ? 1 : 2;
    if (x < rec * 1.5) return 3;
    return x < rec * 2.3 ? 4 : 5;
  }
  function nivelRam(r, min, rec) {
    if (r < min) return 0;
    if (r < rec) return 2;
    return 5;
  }
  function requisitosRec(j) {
    /* Si el juego no publica recomendados, usamos el doble del mínimo (se avisa en el resultado) */
    return j.rec || { g: j.min.g * 2, c: j.min.c * 2, ram: Math.max(j.min.ram, 8), estimado: true };
  }
  function evaluar(j, c, g, r) {
    var rec = requisitosRec(j);
    var n = {
      gpu: nivelPieza(g, j.min.g, rec.g, 0.5),
      cpu: nivelPieza(c, j.min.c, rec.c, 0.3),
      ram: nivelRam(r, j.min.ram, rec.ram)
    };
    n.total = Math.min(n.gpu, n.cpu, n.ram);
    return n;
  }

  var NOMBRE = { gpu: 'la gráfica', cpu: 'el procesador', ram: 'la memoria RAM' };
  var ESTADO = function (lv) { return lv === 0 ? ['mal', 'Por debajo del mínimo'] : lv <= 2 ? ['justo', 'Entre el mínimo y el recomendado'] : ['bien', 'Cumple el recomendado']; };

  function gb(n) { return n < 1 ? Math.round(n * 1024) + ' MB' : String(n).replace('.', ',') + ' GB'; }
  function el(tag, clase, texto) { var e = document.createElement(tag); if (clase) e.className = clase; if (texto != null) e.textContent = texto; return e; }

  function pintarDetalle(j, n, c, g, r) {
    caja.textContent = '';
    var nv = NIVELES[n.total];
    caja.className = 'lm-resultado ' + nv.clase;
    caja.hidden = false;

    var cab = el('div', 'lm-veredicto');
    cab.appendChild(el('span', 'lm-juego-nombre', j.nombre));
    cab.appendChild(el('strong', 'lm-titulo', nv.titulo));
    cab.appendChild(el('p', 'lm-ajustes', nv.ajustes));
    caja.appendChild(cab);

    /* Qué pieza frena */
    var piezas = ['gpu', 'cpu', 'ram'];
    var frenan = piezas.filter(function (p) { return n[p] === n.total; });
    var mejores = piezas.filter(function (p) { return n[p] > n.total; });
    if (n.total < 5 && mejores.length) {
      caja.appendChild(el('p', 'lm-cuello', 'Lo que más te frena: ' + frenan.map(function (p) { return NOMBRE[p]; }).join(' y ') + '. Si algún día mejoras tu PC, empieza por ahí.'));
    }

    var ul = el('ul', 'lm-piezas');
    var rec = requisitosRec(j);
    [['gpu', 'Gráfica', selGpu.value], ['cpu', 'Procesador', selCpu.value], ['ram', 'RAM', r + ' GB']].forEach(function (f) {
      var est = ESTADO(n[f[0]]);
      var li = el('li', 'lm-pieza ' + est[0]);
      li.appendChild(el('span', 'lm-pieza-nombre', f[1] + ': ' + f[2]));
      li.appendChild(el('span', 'lm-pieza-estado', est[1]));
      ul.appendChild(li);
    });
    caja.appendChild(ul);

    /* Requisitos oficiales */
    var req = el('div', 'lm-requisitos');
    req.appendChild(el('h3', null, 'Requisitos oficiales de ' + j.nombre));
    var tabla = el('table');
    var thead = el('thead'); var trh = el('tr');
    ['', 'Mínimos', 'Recomendados'].forEach(function (t) { trh.appendChild(el('th', null, t)); });
    thead.appendChild(trh); tabla.appendChild(thead);
    var tb = el('tbody');
    var filas = [
      ['Procesador', j.min.txt[0], j.rec ? j.rec.txt[0] : '—'],
      ['Gráfica', j.min.txt[1], j.rec ? j.rec.txt[1] : '—'],
      ['RAM', gb(j.min.ram), j.rec ? gb(j.rec.ram) : '—'],
      ['Espacio', j.disco ? j.disco + ' GB' : 'No lo indica', j.disco ? j.disco + ' GB' : 'No lo indica']
    ];
    filas.forEach(function (f) {
      var tr = el('tr'); tr.appendChild(el('th', null, f[0])); tr.appendChild(el('td', null, f[1])); tr.appendChild(el('td', null, f[2])); tb.appendChild(tr);
    });
    tabla.appendChild(tb); req.appendChild(tabla);
    if (!j.rec) req.appendChild(el('p', 'lm-nota', 'Este juego solo publica requisitos mínimos. Para calcular los niveles altos usamos el doble de lo mínimo como referencia.'));
    if (j.disco) req.appendChild(el('p', 'lm-nota', 'Necesitas ' + j.disco + ' GB libres; mejor en un SSD para que cargue rápido.'));
    var a = document.createElement('a');
    a.className = 'boton boton-principal';
    a.target = '_blank'; a.rel = 'noopener noreferrer';
    if (j.steam) { a.href = 'https://store.steampowered.com/app/' + j.steam + '/'; a.textContent = 'Ver el juego en Steam ↗'; }
    else { a.href = j.oficial; a.textContent = 'Ver la web oficial ↗'; }
    req.appendChild(a);
    caja.appendChild(req);
  }

  function pintarLista(c, g, r) {
    lista.textContent = '';
    var res = D.juegos.map(function (j) { return { j: j, n: evaluar(j, c, g, r) }; });
    res.sort(function (a, b) { return b.n.total - a.n.total || a.j.nombre.localeCompare(b.j.nombre, 'es'); });
    var MAX = 24;
    res.forEach(function (x, i) {
      var li = el('li');
      if (i >= MAX && !verTodos && x.j.id !== selJuego.value) li.hidden = true;
      var b = el('button', 'lm-chip nivel-' + x.n.total);
      b.type = 'button';
      b.dataset.id = x.j.id;
      if (x.j.id === selJuego.value) b.classList.add('activo');
      b.appendChild(el('span', 'lm-chip-juego', x.j.nombre));
      b.appendChild(el('span', 'lm-chip-nivel', CORTO[x.n.total]));
      li.appendChild(b);
      lista.appendChild(li);
    });
    var boton = document.getElementById('lm-ver-todos');
    boton.hidden = verTodos || res.length <= MAX;
    boton.textContent = 'Ver los ' + res.length + ' juegos';
    bloqueLista.hidden = false;
  }
  var verTodos = false;
  document.getElementById('lm-ver-todos').addEventListener('click', function () { verTodos = true; actualizar(); });

  function guardarEnUrl() {
    var q = new URLSearchParams();
    if (selCpu.value) q.set('cpu', selCpu.value);
    if (selGpu.value) q.set('grafica', selGpu.value);
    if (selRam.value) q.set('ram', selRam.value);
    if (selJuego.value) q.set('juego', selJuego.value);
    var s = q.toString();
    history.replaceState(null, '', location.pathname + (s ? '?' + s : ''));
  }

  function actualizar() {
    var c = puntos(selCpu), g = puntos(selGpu), r = selRam.value ? +selRam.value : null;
    guardarEnUrl();
    var listo = c != null && g != null && r != null;
    document.getElementById('lm-falta').hidden = listo;
    if (!listo) { caja.hidden = true; bloqueLista.hidden = true; return; }
    pintarLista(c, g, r);
    var j = D.juegos.filter(function (x) { return x.id === selJuego.value; })[0];
    if (j) pintarDetalle(j, evaluar(j, c, g, r), c, g, r); else caja.hidden = true;
  }

  /* Recuperar lo elegido desde la dirección (para compartir el resultado) */
  var q = new URLSearchParams(location.search);
  [[selCpu, 'cpu'], [selGpu, 'grafica'], [selRam, 'ram'], [selJuego, 'juego']].forEach(function (p) {
    var v = q.get(p[1]);
    if (v && Array.prototype.some.call(p[0].options, function (o) { return o.value === v; })) p[0].value = v;
  });

  form.addEventListener('change', actualizar);
  form.addEventListener('submit', function (e) { e.preventDefault(); actualizar(); if (!caja.hidden) caja.scrollIntoView({ behavior: 'smooth', block: 'start' }); });
  lista.addEventListener('click', function (e) {
    var b = e.target.closest('.lm-chip');
    if (!b) return;
    selJuego.value = b.dataset.id;
    actualizar();
    caja.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  actualizar();
})();
