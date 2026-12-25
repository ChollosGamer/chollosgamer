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
  /* Lectores de pantalla: el recuadro se rellena entero (tablas y enlaces incluidos) y pasa de oculto a visible, así que muchos
     no lo leen o lo leen todo. El veredicto se anuncia con una frase en una región aparte que siempre está en la página. */
  var voz = document.createElement('p');
  voz.id = 'lm-voz';
  voz.className = 'solo-lectores';
  voz.setAttribute('role', 'status');
  form.parentNode.insertBefore(voz, form.nextSibling);
  caja.removeAttribute('aria-live');
  caja.tabIndex = -1;
  function anunciar(t) { if (voz.textContent !== t) voz.textContent = t; }
  /* Ficha de un juego (/requisitos/<juego>/): el juego viene fijado en el formulario (data-juego) */
  var fijo = form.dataset.juego || '';

  var NIVELES = [
    { clase: 'nivel-0', titulo: 'No llega a los mínimos', ajustes: 'Puede que ni arranque o que vaya a tirones. Mira abajo qué pieza se queda corta.' },
    { clase: 'nivel-1', titulo: 'Funciona, pero justito', ajustes: 'Gráficos en bajo a 1080p (o 720p). Activa DLSS, FSR o XeSS en modo rendimiento si tu gráfica lo tiene.' },
    { clase: 'nivel-2', titulo: 'Va bien en medio', ajustes: 'Gráficos en medio a 1080p. Con el escalado (DLSS/FSR) en modo calidad ganarás fluidez.' },
    { clase: 'nivel-3', titulo: 'Va genial en alto', ajustes: 'Gráficos en alto a 1080p, alrededor de 60 FPS.' },
    { clase: 'nivel-4', titulo: 'Lo mueve en ultra', ajustes: 'Todo en ultra a 1080p, o en alto a 1440p.' },
    { clase: 'nivel-5', titulo: 'Le sobra potencia', ajustes: 'Ultra a 1440p sin despeinarse, e incluso 4K con escalado.' }
  ];
  var CORTO = ['No llega', 'Justito', 'Medio', 'Alto', 'Ultra', 'Ultra 1440p+'];
  /* Cuando el juego no publica un dato y lo demás se cumple: ni «va» ni «no va» */
  var NO_SE_SABE = { clase: 'nivel-nd', color: '#94a3b8', titulo: 'No lo sabemos', corto: 'Faltan datos' };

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

  /* Campos con búsqueda: el <select> sigue guardando el valor (oculto) y encima va un campo de texto con
     autocompletado (<datalist>) para encontrar la pieza o el juego escribiendo. */
  function normal(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/\s+/g, ' ').trim(); }
  var buscadores = [];
  function buscador(sel) {
    var opciones = Array.prototype.filter.call(sel.options, function (o) { return o.value; });
    var input = document.createElement('input');
    input.type = 'text';
    input.id = sel.id + '-buscar';
    input.className = 'lm-buscar';
    input.autocomplete = 'off';
    input.spellcheck = false;
    input.placeholder = sel.options[0].textContent.replace('Elige', 'Escribe o elige');
    var dl = document.createElement('datalist');
    dl.id = sel.id + '-lista';
    opciones.forEach(function (o) {
      var op = document.createElement('option');
      op.value = o.textContent;
      if (o.parentNode && o.parentNode.label) op.label = o.parentNode.label;
      dl.appendChild(op);
    });
    input.setAttribute('list', dl.id);
    input.setAttribute('aria-describedby', sel.id + '-aviso');
    var aviso = document.createElement('small');
    aviso.className = 'lm-aviso-campo';
    aviso.id = sel.id + '-aviso';
    aviso.hidden = true;
    aviso.textContent = 'No lo encontramos: elige uno de la lista (o el más parecido).';
    var label = form.querySelector('label[for="' + sel.id + '"]');
    if (label) label.htmlFor = input.id;
    sel.hidden = true;
    sel.tabIndex = -1;
    sel.setAttribute('aria-hidden', 'true');
    sel.parentNode.insertBefore(input, sel);
    sel.parentNode.insertBefore(dl, sel);
    sel.parentNode.insertBefore(aviso, sel.nextSibling);
    var sinPieza = false;   // lo escrito no está en la lista: se conserva el texto y no hay pieza elegida
    function elegir(final) {
      var t = normal(input.value);
      var exacta = opciones.filter(function (o) { return normal(o.textContent) === t; })[0];
      var parecidas = t ? opciones.filter(function (o) { return normal(o.textContent).indexOf(t) !== -1; }) : [];
      var o = exacta || (final && parecidas.length === 1 ? parecidas[0] : null);
      if (o) {
        sinPieza = false;
        if (final) input.value = o.textContent;
        aviso.hidden = true;
        if (sel.value !== o.value) { sel.value = o.value; sel.dispatchEvent(new Event('change', { bubbles: true })); }
      } else if (final) {
        aviso.hidden = !t;
        sinPieza = !!t;
        /* Se vacía también lo elegido antes: si no, el resultado seguiría siendo el de la pieza anterior */
        if (sel.value) { sel.value = ''; sel.dispatchEvent(new Event('change', { bubbles: true })); }
        if (t) anunciar(aviso.textContent);
      }
    }
    input.addEventListener('input', function () { elegir(false); });
    input.addEventListener('change', function (e) { e.stopPropagation(); elegir(true); });
    input.addEventListener('focus', function () { input.select(); });
    var b = { sincronizar: function () { if (document.activeElement === input) return; var o = sel.options[sel.selectedIndex], hay = o && o.value; if (!hay && sinPieza) return; sinPieza = false; input.value = hay ? o.textContent : ''; aviso.hidden = true; } };
    buscadores.push(b);
    return b;
  }

  buscador(selCpu); buscador(selGpu); buscador(selJuego);
  if (fijo) selJuego.value = fijo;

  function puntos(sel) { var o = sel.options[sel.selectedIndex]; return o && o.dataset.p ? +o.dataset.p : null; }

  /* Nivel de una pieza frente a los requisitos: 0 no llega … 5 sobrada */
  /* corte: a partir de qué punto entre mínimo y recomendado pasa de "justito" a "medio"
     (el procesador pesa algo menos en los FPS, así que con él somos un poco más generosos) */
  function nivelPieza(x, min, rec, corte) {
    if (x < min * 0.9) return 0;
    if (x < min) return 1; /* un pelín por debajo del mínimo: justito como mucho, aunque el recomendado sea igual que el mínimo */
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
  /* Piezas por su nombre: potencia y marca. Las gráficas integradas no tienen marca: solo valen si el juego las nombra */
  function fichero(grupos) {
    var f = {};
    Object.keys(grupos).forEach(function (g) { grupos[g].forEach(function (p) { f[p[0]] = { p: p[1], marca: (g.match(/^(NVIDIA|AMD|Intel)/) || [''])[0] }; }); });
    return f;
  }
  var PIEZAS = { g: fichero(D.graficas), c: fichero(D.procesadores) };
  /* ¿El mínimo del juego nombra esta pieza, o una más floja de su misma marca? */
  function citada(j, k, nombre) {
    var yo = PIEZAS[k][nombre];
    return !!yo && ((k === 'g' ? j.min.citaG : j.min.citaC) || []).some(function (n) {
      var o = PIEZAS[k][n];
      return n === nombre || (!!yo.marca && yo.marca === o.marca && yo.p >= o.p);
    });
  }
  function publicaRec(j, k) { return !!j.rec && (j.rec.nose || '').indexOf(k) === -1; }
  /* null = no se sabe: el juego no dice qué pieza pide como mínimo. Solo se contesta si se llega a la recomendada, que sí publica */
  function nivelConocido(j, k, x, corte, nombre) {
    var hayRec = publicaRec(j, k);
    if ((j.min.nose || '').indexOf(k) !== -1 && !(hayRec && x >= j.rec[k] * 0.95)) return null;
    /* Una pieza que el propio juego acepta como mínima no puede quedarse en «No llega», aunque puntúe menos que la otra que cita */
    return nivelPieza(x, j.min[k], hayRec ? j.rec[k] : j.min[k] * 2, corte) || (citada(j, k, nombre) ? 1 : 0);
  }
  function evaluar(j, c, g, r) {
    var n = {
      gpu: nivelConocido(j, 'g', g, 0.5, selGpu.value),
      cpu: nivelConocido(j, 'c', c, 0.3, selCpu.value),
      ram: nivelRam(r, j.min.ram, requisitosRec(j).ram)
    };
    var niveles = [n.gpu, n.cpu, n.ram];
    /* Si algo no llega, no llega; si todo lo conocido llega pero falta un dato, no se sabe */
    n.total = niveles.indexOf(0) !== -1 ? 0 : niveles.indexOf(null) !== -1 ? null : Math.min(n.gpu, n.cpu, n.ram);
    return n;
  }
  /* Lo que se cuenta de cada pieza: [clase, texto] */
  function estado(j, k, lv, x, nombre) {
    if (lv === null) return ['', k === 'c' ? 'No lo sabemos: el juego no da un procesador comparable' : 'No lo sabemos: el juego no dice qué gráfica pide'];
    if (lv === 0) return ['mal', 'Por debajo del mínimo'];
    if (x < j.min[k] && k !== 'ram' && citada(j, k, nombre)) return ['justo', 'Justo en el mínimo que publica el juego'];
    if (x < j.min[k]) return ['justo', 'Un poco por debajo del mínimo'];
    if (!publicaRec(j, k)) return [lv <= 2 ? 'justo' : 'bien', (lv <= 2 || k === 'ram' ? 'Cumple el mínimo' : 'Supera de sobra el mínimo') + ' (no publica el recomendado)'];
    return lv <= 2 ? ['justo', 'Entre el mínimo y el recomendado'] : ['bien', 'Cumple el recomendado'];
  }
  /* Avisos de lo que el juego no publica: van siempre a la vista, también en las fichas */
  function avisos(j, n) {
    var a = [], nose = j.min.nose || '';
    if (n.gpu === null || n.cpu === null) a.push('El juego no publica ' + (nose === 'gc' ? 'qué gráfica ni qué procesador necesita' : nose === 'g' ? 'qué gráfica necesita' : 'un procesador mínimo que podamos comparar') + ', así que no podemos asegurarte que vaya bien.');
    if (j.min.aprox) a.push('El juego no nombra ninguna gráfica, solo la memoria o la versión de DirectX u OpenGL que necesita: el nivel de la gráfica es orientativo.');
    if (!j.rec && nose !== 'gc') a.push('Este juego solo publica requisitos mínimos. Para calcular los niveles altos usamos el doble de lo mínimo como referencia.');
    return a;
  }

  var NOMBRE = { gpu: 'la gráfica', cpu: 'el procesador', ram: 'la memoria RAM' };

  function gb(n) { return n < 1 ? Math.round(n * 1024) + ' MB' : String(n).replace('.', ',') + ' GB'; }
  function el(tag, clase, texto) { var e = document.createElement(tag); if (clase) e.className = clase; if (texto != null) e.textContent = texto; return e; }

  function pintarDetalle(j, n, c, g, r) {
    caja.textContent = '';
    var nv = n.total === null ? NO_SE_SABE : NIVELES[n.total];
    var piezas = ['gpu', 'cpu', 'ram'];
    var faltan = piezas.filter(function (p) { return n[p] === null; }).map(function (p) { return NOMBRE[p]; });
    var consejo = n.total === null ? 'No podemos comparar ' + faltan.join(' ni ') + ' con lo que pide el juego. Abajo tienes cómo va lo demás.' : nv.ajustes;
    caja.className = 'lm-resultado ' + nv.clase;
    if (n.total === null) caja.style.setProperty('--nivel', NO_SE_SABE.color); else caja.style.removeProperty('--nivel');
    anunciar(j.nombre + ': ' + nv.titulo + '. ' + consejo);
    caja.hidden = false;

    var cab = el('div', 'lm-veredicto');
    cab.appendChild(el('span', 'lm-juego-nombre', j.nombre));
    cab.appendChild(el('strong', 'lm-titulo', nv.titulo));
    cab.appendChild(el('p', 'lm-ajustes', consejo));
    caja.appendChild(cab);

    /* Qué pieza frena */
    var frenan = piezas.filter(function (p) { return n[p] === n.total; });
    var mejores = piezas.filter(function (p) { return n[p] > n.total; });
    if (n.total !== null && n.total < 5 && mejores.length) {
      caja.appendChild(el('p', 'lm-cuello', 'Lo que más te frena: ' + frenan.map(function (p) { return NOMBRE[p]; }).join(' y ') + '. Si algún día mejoras tu PC, empieza por ahí.'));
    }

    var ul = el('ul', 'lm-piezas');
    [['gpu', 'Gráfica', selGpu.value, 'g', g], ['cpu', 'Procesador', selCpu.value, 'c', c], ['ram', 'RAM', r + ' GB', 'ram', r]].forEach(function (f) {
      var est = estado(j, f[3], n[f[0]], f[4], f[2]);
      var li = el('li', ('lm-pieza ' + est[0]).trim());
      li.appendChild(el('span', 'lm-pieza-nombre', f[1] + ': ' + f[2]));
      li.appendChild(el('span', 'lm-pieza-estado', est[1]));
      ul.appendChild(li);
    });
    caja.appendChild(ul);
    avisos(j, n).forEach(function (t) { caja.appendChild(el('p', 'lm-nota', t)); });

    /* Mejor precio en nuestras ofertas */
    var of = !fijo && j.steam && ofertas[j.steam]; /* en las fichas la oferta va en su propio bloque */
    if (of) {
      var bo = el('div', 'lm-oferta');
      var txt = el('p', 'lm-oferta-texto');
      txt.appendChild(document.createTextNode(of.chollazo ? '🔥 Chollazo: ' : 'Mejor precio ahora: '));
      txt.appendChild(el('strong', null, euros(of.precio)));
      txt.appendChild(document.createTextNode(' en ' + of.tienda));
      bo.appendChild(txt);
      var ao = document.createElement('a');
      ao.className = 'boton boton-principal';
      ao.href = of.url; ao.target = '_blank';
      ao.rel = of.afiliado ? 'sponsored nofollow noopener' : 'noopener noreferrer';
      ao.textContent = 'Ver la oferta ↗';
      bo.appendChild(ao);
      if (of.afiliado) bo.appendChild(el('span', 'marca-afiliado', 'Enlace de afiliado'));
      var av = document.createElement('a');
      av.className = 'lm-enlace'; av.href = '/pc/#ofertas'; av.textContent = 'Comparar con otras tiendas';
      bo.appendChild(av);
      caja.appendChild(bo);
    }
    if (n.total === 0) {
      var flojo = el('p', 'lm-cuello');
      flojo.appendChild(document.createTextNode('¿Tu PC no llega? Mira los '));
      var af = document.createElement('a'); af.href = '/articulos/juegos-pc-portatil-flojo.html'; af.textContent = 'juegos que van bien en PC o portátil flojo';
      flojo.appendChild(af);
      flojo.appendChild(document.createTextNode('.'));
      caja.appendChild(flojo);
    }

    /* Requisitos oficiales (en las fichas ya están en la página, no se repiten) */
    if (fijo) return;
    var req = el('div', 'lm-requisitos');
    req.appendChild(el('h3', null, 'Requisitos oficiales de ' + j.nombre));
    var tabla = el('table');
    var thead = el('thead'); var trh = el('tr');
    ['', 'Mínimos', 'Recomendados'].forEach(function (t) { trh.appendChild(el('th', null, t)); });
    thead.appendChild(trh); tabla.appendChild(thead);
    var tb = el('tbody'), nose = j.min.nose || '';
    var filas = [
      ['Procesador', nose.indexOf('c') !== -1 && !/\d{3}/.test(j.min.txt[0]) ? 'No lo indica' : j.min.txt[0], j.rec ? j.rec.txt[0] : '—'],
      ['Gráfica', nose.indexOf('g') !== -1 ? 'No lo indica' : j.min.txt[1], j.rec ? j.rec.txt[1] : '—'],
      ['RAM', gb(j.min.ram), j.rec ? gb(j.rec.ram) : '—'],
      ['Espacio', j.disco ? j.disco + ' GB' : 'No lo indica', j.disco ? j.disco + ' GB' : 'No lo indica']
    ];
    filas.forEach(function (f) {
      var tr = el('tr'); tr.appendChild(el('th', null, f[0])); tr.appendChild(el('td', null, f[1])); tr.appendChild(el('td', null, f[2])); tb.appendChild(tr);
    });
    tabla.appendChild(tb); req.appendChild(tabla);
    if (j.disco) req.appendChild(el('p', 'lm-nota', 'Necesitas ' + j.disco + ' GB libres; mejor en un SSD para que cargue rápido.'));
    var a = document.createElement('a');
    a.className = 'boton boton-principal';
    a.target = '_blank'; a.rel = 'noopener noreferrer';
    if (j.steam) { a.href = 'https://store.steampowered.com/app/' + j.steam + '/'; a.textContent = 'Ver el juego en Steam ↗'; }
    else { a.href = j.oficial; a.textContent = 'Ver la web oficial ↗'; }
    req.appendChild(a);
    if (j.ficha) {
      var fi = document.createElement('a');
      fi.className = 'lm-enlace lm-enlace-ficha'; fi.href = j.ficha; fi.textContent = 'Ficha completa de ' + j.nombre + ': requisitos en sencillo y errores típicos';
      req.appendChild(fi);
    }
    caja.appendChild(req);
  }

  function pintarLista(c, g, r) {
    if (!lista || !bloqueLista) return;
    /* Al rehacer la lista se perdería el foco de quien la recorre con el teclado */
    var enfocado = lista.contains(document.activeElement) ? document.activeElement.dataset.id : null;
    lista.textContent = '';
    var res = D.juegos.map(function (j) { return { j: j, n: evaluar(j, c, g, r) }; });
    function orden(n) { return n.total === null ? -1 : n.total; } /* los que no se saben, al final */
    res.sort(function (a, b) { return orden(b.n) - orden(a.n) || a.j.nombre.localeCompare(b.j.nombre, 'es'); });
    var MAX = 24;
    res.forEach(function (x, i) {
      var li = el('li');
      if (i >= MAX && !verTodos && x.j.id !== selJuego.value) li.hidden = true;
      var b = el('button', 'lm-chip ' + (x.n.total === null ? NO_SE_SABE.clase : NIVELES[x.n.total].clase));
      if (x.n.total === null) b.style.setProperty('--nivel', NO_SE_SABE.color);
      b.type = 'button';
      b.dataset.id = x.j.id;
      if (x.j.id === selJuego.value) b.classList.add('activo');
      b.appendChild(el('span', 'lm-chip-juego', x.j.nombre));
      b.appendChild(el('span', 'lm-chip-nivel', x.n.total === null ? NO_SE_SABE.corto : CORTO[x.n.total]));
      var of = x.j.steam && ofertas[x.j.steam];
      if (of) b.appendChild(el('span', 'lm-chip-precio', (of.chollazo ? '🔥 ' : '') + euros(of.precio)));
      li.appendChild(b);
      lista.appendChild(li);
      if (enfocado === x.j.id) b.focus({ preventScroll: true });
    });
    var boton = document.getElementById('lm-ver-todos');
    boton.hidden = verTodos || res.length <= MAX;
    boton.textContent = 'Ver los ' + res.length + ' juegos';
    bloqueLista.hidden = false;
  }
  var verTodos = false;
  var botonTodos = document.getElementById('lm-ver-todos');
  if (botonTodos) botonTodos.addEventListener('click', function () {
    verTodos = true;
    var vistos = lista.querySelectorAll('li:not([hidden])').length;
    actualizar();
    /* El botón desaparece: el foco pasa al primer juego que estaba escondido */
    var chips = lista.querySelectorAll('.lm-chip');
    if (chips.length) chips[Math.min(vistos, chips.length - 1)].focus();
  });

  function guardarEnUrl() {
    var q = new URLSearchParams();
    if (selCpu.value) q.set('cpu', selCpu.value);
    if (selGpu.value) q.set('grafica', selGpu.value);
    if (selRam.value) q.set('ram', selRam.value);
    if (selJuego.value && !fijo) q.set('juego', selJuego.value);
    var s = q.toString();
    history.replaceState(null, '', location.pathname + (s ? '?' + s : ''));
  }

  var avisoFalta = el('p', 'lm-falta lm-aviso-campo');
  avisoFalta.id = 'lm-que-falta';
  avisoFalta.hidden = true;
  form.querySelector('.lm-acciones').appendChild(avisoFalta);

  function actualizar() {
    var c = puntos(selCpu), g = puntos(selGpu), r = selRam.value ? +selRam.value : null;
    guardarEnUrl();
    buscadores.forEach(function (b) { b.sincronizar(); });
    guardar();
    var listo = c != null && g != null && r != null;
    document.getElementById('lm-falta').hidden = listo;
    avisoFalta.hidden = true;
    if (!listo) { caja.hidden = true; if (bloqueLista) bloqueLista.hidden = true; anunciar(''); return; }
    pintarLista(c, g, r);
    var j = D.juegos.filter(function (x) { return x.id === selJuego.value; })[0];
    if (j) pintarDetalle(j, evaluar(j, c, g, r), c, g, r);
    else { caja.hidden = true; anunciar(D.juegos.length + ' juegos comparados con tu PC. Elige uno para ver el detalle.'); }
  }

  /* Recordar mi PC (opcional): se guarda solo en este navegador (localStorage), nunca se envía a ningún sitio */
  var CLAVE = 'chollosgamer-mi-pc';
  var recordar = document.getElementById('lm-recordar');
  function leerGuardado() { try { return JSON.parse(localStorage.getItem(CLAVE) || 'null'); } catch (e) { return null; } }
  function guardar() {
    try {
      if (recordar && recordar.checked && selCpu.value && selGpu.value && selRam.value) {
        localStorage.setItem(CLAVE, JSON.stringify({ cpu: selCpu.value, grafica: selGpu.value, ram: selRam.value }));
      }
    } catch (e) { /* navegador sin almacenamiento: no pasa nada */ }
  }
  if (recordar) recordar.addEventListener('change', function () {
    if (recordar.checked) guardar();
    else { try { localStorage.removeItem(CLAVE); } catch (e) {} }
  });

  /* Mejor precio de cada juego: se lee de nuestras propias páginas de ofertas (mismo dominio), así siempre
     coincide con lo publicado y las ofertas caducadas desaparecen solas. Clave: id de Steam del juego. */
  var ofertas = {};
  function precioNum(t) { var m = (t || '').replace(/\./g, '').match(/(\d+(?:,\d+)?)\s*€/); return m ? parseFloat(m[1].replace(',', '.')) : null; }
  function leerOfertas(html) {
    var doc = new DOMParser().parseFromString(html, 'text/html');
    var ahora = Date.now();
    doc.querySelectorAll('.oferta').forEach(function (o) {
      var fin = Date.parse(o.dataset.caduca || '');
      if (!isNaN(fin) && fin <= ahora) return;
      var st = o.querySelector('a[href*="store.steampowered.com/app/"]');
      var m = st && st.getAttribute('href').match(/app\/(\d+)/);
      if (!m) return;
      var fila = o.querySelector('.precio-fila.chollazo') || o.querySelector('.precio-fila.precio-oficial');
      var precio = fila && precioNum((fila.querySelector('.precio strong') || {}).textContent);
      if (precio == null) return;
      var tipo = (fila.querySelector('.precio-tipo') || {}).textContent || '';
      var tienda = tipo.split('·').pop().replace('Chollazo', '').trim();
      var boton = o.querySelector('a.boton-oferta-steam') || st;
      var id = +m[1];
      if (!ofertas[id] || precio < ofertas[id].precio) {
        ofertas[id] = { precio: precio, tienda: tienda, url: boton.getAttribute('href'), afiliado: /sponsored/.test(boton.getAttribute('rel') || ''), chollazo: fila.classList.contains('chollazo') };
      }
    });
  }
  function euros(n) { return n.toFixed(2).replace('.', ',') + ' €'; }
  var ofertasListas = Promise.all(['/pc/', '/minimos-historicos/', '/'].map(function (u) {
    return fetch(u, { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.text() : ''; }).then(leerOfertas).catch(function () {});
  }));

  /* Recuperar lo elegido: primero la dirección (enlace compartido); si no trae nada, el PC recordado */
  var q = new URLSearchParams(location.search);
  [[selCpu, 'cpu'], [selGpu, 'grafica'], [selRam, 'ram'], [selJuego, 'juego']].forEach(function (p) {
    var v = q.get(p[1]);
    if (v && Array.prototype.some.call(p[0].options, function (o) { return o.value === v; })) p[0].value = v;
  });
  var guardado = leerGuardado();
  if (guardado && !q.get('cpu') && !q.get('grafica')) {
    [[selCpu, 'cpu'], [selGpu, 'grafica'], [selRam, 'ram']].forEach(function (p) {
      var v = guardado[p[1]];
      if (v && Array.prototype.some.call(p[0].options, function (o) { return o.value === v; })) p[0].value = v;
    });
    if (recordar) recordar.checked = true;
  }
  /* Detectar la gráfica: el navegador dice qué gráfica usa (WebGL). Se hace aquí, en tu equipo; no se envía a ningún sitio.
     Solo rellena el campo si está vacío, y avisa para que la persona lo compruebe. */
  var QUITAR = /\((r|tm)\)|\b(nvidia|geforce|amd|ati|radeon|intel|graphics|laptop gpu|gpu|series)\b/g;
  function limpiarGpu(t) { return normal(t).replace(QUITAR, ' ').replace(/(\d)\s*gb\b/g, '$1 gb').replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim(); }
  function rendererGpu() {
    try {
      var c = document.createElement('canvas');
      var gl = c.getContext('webgl') || c.getContext('experimental-webgl');
      if (!gl) return '';
      var ext = gl.getExtension('WEBGL_debug_renderer_info');
      return String(gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER) || '');
    } catch (e) { return ''; }
  }
  function detectarGpu() {
    var r = limpiarGpu(rendererGpu());
    if (!r) return null;
    var mejor = null, largo = 0;
    Array.prototype.forEach.call(selGpu.options, function (o) {
      if (!o.value) return;
      var partes = o.value.split(' / '), base = limpiarGpu(partes[0]), prefijo = base.replace(/\s*\S+$/, '');
      partes.forEach(function (pt, i) {
        var alt = i === 0 ? base : (/^\d+$/.test(pt.trim()) ? prefijo + ' ' + pt.trim() : limpiarGpu(pt));
        [alt, alt.replace(/\s\d+\s?gb$/, '')].forEach(function (a) {
          if (!a) return;
          var re = new RegExp('(^|[^a-z0-9])' + a.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?![a-z0-9]| (ti|super|xt|xtx|gre)\\b)');
          if (re.test(r) && a.length > largo) { mejor = o.value; largo = a.length; }
        });
      });
    });
    return mejor;
  }
  var avisoGpu = document.getElementById('lm-gpu-detectada');
  if (!selGpu.value) {
    var gpuDetectada = detectarGpu();
    if (gpuDetectada) {
      selGpu.value = gpuDetectada;
      if (avisoGpu) { avisoGpu.textContent = 'Hemos detectado tu gráfica: ' + gpuDetectada + (/laptop|mobile|max-q/i.test(rendererGpu()) ? ' (de portátil, rinde algo menos que la de sobremesa)' : '') + '. Si no es la tuya, cámbiala.'; avisoGpu.hidden = false; }
    }
  }
  buscadores.forEach(function (b) { b.sincronizar(); });

  form.addEventListener('change', actualizar);
  /* Comprobar sin elegirlo todo: se dice qué falta y se va al primer campo vacío (antes no pasaba nada) */
  function pedirLoQueFalta() {
    var faltan = [[selCpu, 'el procesador'], [selGpu, 'la gráfica'], [selRam, 'la memoria RAM']].filter(function (p) { return !p[0].value; });
    if (!faltan.length) return false;
    var nombres = faltan.map(function (p) { return p[1]; }), ultimo = nombres.pop();
    var campo = faltan[0][0];
    avisoFalta.textContent = 'Te falta elegir ' + (nombres.length ? nombres.join(', ') + ' y ' : '') + ultimo + '.';
    avisoFalta.hidden = false;
    anunciar(avisoFalta.textContent);
    (document.getElementById(campo.id + '-buscar') || campo).focus();
    return true;
  }
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    actualizar();
    if (pedirLoQueFalta()) return;
    var destino = !caja.hidden ? caja : bloqueLista;
    if (destino) destino.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  if (lista) lista.addEventListener('click', function (e) {
    var b = e.target.closest('.lm-chip');
    if (!b) return;
    selJuego.value = b.dataset.id;
    actualizar();
    caja.focus({ preventScroll: true }); /* el detalle sale arriba: el foco va con él */
    caja.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  actualizar();
  ofertasListas.then(function () { if (Object.keys(ofertas).length) actualizar(); pintarOfertaFicha(); });

  /* Ficha: mejor oferta del juego ahora mismo (sale sola de nuestras páginas de ofertas y desaparece al caducar) */
  function pintarOfertaFicha() {
    var hueco = document.getElementById('ficha-oferta');
    if (!fijo || !hueco) return;
    var j = D.juegos.filter(function (x) { return x.id === fijo; })[0];
    var of = j && j.steam && ofertas[j.steam];
    if (!of) return; /* sin oferta: se queda el texto que ya trae la página */
    hueco.textContent = '';
    var txt = el('p', 'lm-oferta-texto');
    txt.appendChild(document.createTextNode(of.chollazo ? '🔥 Chollazo ahora: ' : 'Mejor precio ahora: '));
    txt.appendChild(el('strong', null, euros(of.precio)));
    txt.appendChild(document.createTextNode(' en ' + of.tienda));
    hueco.appendChild(txt);
    var ao = document.createElement('a');
    ao.className = 'boton boton-principal';
    ao.href = of.url; ao.target = '_blank';
    ao.rel = of.afiliado ? 'sponsored nofollow noopener' : 'nofollow noopener noreferrer';
    ao.textContent = 'Ver la oferta ↗';
    hueco.appendChild(ao);
    if (of.afiliado) hueco.appendChild(el('span', 'marca-afiliado', 'Enlace de afiliado'));
    var av = document.createElement('a');
    av.className = 'lm-enlace'; av.href = '/pc/#ofertas'; av.textContent = 'Comparar con otras tiendas';
    hueco.appendChild(av);
    hueco.classList.add('con-oferta');
  }
})();
