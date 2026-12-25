/* Ejecuta js/lo-mueve.js tal cual, con una página mínima simulada, y escribe en JSON lo que contesta. Lo usa test_lo_mueve.py.
   Uso: node lo_mueve_node.js <raíz del sitio> < pedido.json
   Pedido: { "listas": [[cpu, gráfica, ram], …], "detalles": [[cpu, gráfica, ram, juego, ficha], …], "webgl": ["nombre", …] } */
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const raiz = process.argv[2], pedido = JSON.parse(fs.readFileSync(0, 'utf8'));
const leer = (f) => fs.readFileSync(path.join(raiz, 'js', f), 'utf8');

function pagina(ficha, webgl) {
  const doc = { activeElement: null };
  class Nodo {
    constructor(tag) {
      Object.assign(this, { tag, hijos: [], parentNode: null, dataset: {}, atributos: {}, oyentes: {}, hidden: false, className: '', texto: '', value_: undefined, id: '' });
      this.style = { setProperty: (k, v) => { this.style[k] = v; }, removeProperty: (k) => { delete this.style[k]; } };
      const n = this;
      this.classList = { add: (c) => { n.className += ' ' + c; }, contains: (c) => n.className.split(' ').includes(c) };
    }
    get textContent() { return this.texto + this.hijos.map((h) => h.textContent).join(' '); }
    set textContent(t) { if (this.contains(doc.activeElement) && doc.activeElement !== this) doc.activeElement = null; this.texto = String(t); this.hijos = []; }
    appendChild(h) { h.parentNode = this; this.hijos.push(h); return h; }
    insertBefore(h, ref) { h.parentNode = this; const i = ref ? this.hijos.indexOf(ref) : -1; this.hijos.splice(i < 0 ? this.hijos.length : i, 0, h); return h; }
    get nextSibling() { const h = this.parentNode.hijos; return h[h.indexOf(this) + 1] || null; }
    todos() { return this.hijos.flatMap((h) => [h, ...h.todos()]); }
    contains(o) { return !!o && (o === this || this.todos().includes(o)); }
    setAttribute(k, v) { this.atributos[k] = v; }
    removeAttribute(k) { delete this.atributos[k]; }
    get options() { return this.todos().filter((h) => h.tag === 'option'); }
    get selectedIndex() { return this.options.findIndex((o) => o.value === this.value); }
    get value() { return this.value_ === undefined ? (this.tag === 'option' ? this.textContent : '') : this.value_; }
    set value(v) { this.value_ = this.tag === 'select' && !this.options.some((o) => o.value === String(v)) ? '' : String(v); }
    querySelector(s) { return this.querySelectorAll(s)[0] || null; }
    querySelectorAll(s) {
      if (s === 'li:not([hidden])') return this.todos().filter((h) => h.tag === 'li' && !h.hidden);
      return s[0] === '.' ? this.todos().filter((h) => h.className.split(' ').includes(s.slice(1))) : [];
    }
    addEventListener(t, f) { (this.oyentes[t] = this.oyentes[t] || []).push(f); }
    dispatchEvent(e) { e.target = e.target || this; for (let n = this; n; n = n.parentNode) (n.oyentes[e.type] || []).forEach((f) => f(e)); }
    closest(s) { for (let n = this; n; n = n.parentNode) if (n.className.split(' ').includes(s.slice(1))) return n; return null; }
    scrollIntoView() {} select() {}
    focus() { doc.activeElement = this; }
    getContext() { return webgl ? { getExtension: () => ({ UNMASKED_RENDERER_WEBGL: 1 }), getParameter: () => webgl } : null; }
  }
  const main = new Nodo('main'), ids = {};
  const pon = (padre, tag, id) => { const n = new Nodo(tag); n.id = id; ids[id] = n; return padre.appendChild(n); };
  const form = pon(main, 'form', 'lm-form');
  if (ficha) form.dataset.juego = ficha;
  ['cpu', 'gpu', 'ram', 'juego'].forEach((c) => {
    const s = pon(form, 'select', 'lm-' + c), o = s.appendChild(new Nodo('option'));
    o.value = ''; o.textContent = 'Elige';
  });
  const acciones = form.appendChild(new Nodo('div')); acciones.className = 'lm-acciones';
  pon(form, 'p', 'lm-falta'); pon(form, 'p', 'lm-gpu-detectada').hidden = true;
  const caja = pon(main, 'section', 'lm-resultado'); caja.hidden = true; caja.setAttribute('aria-live', 'polite');
  if (!ficha) { const t = pon(main, 'section', 'lm-todos'); t.hidden = true; pon(t, 'ul', 'lm-lista'); pon(t, 'button', 'lm-ver-todos'); }
  Object.assign(doc, {
    getElementById: (id) => ids[id] || main.todos().find((n) => n.id === id) || null,
    createElement: (t) => new Nodo(t),
    createTextNode: (t) => { const n = new Nodo('#texto'); n.texto = t; return n; }
  });
  const ventana = {
    document: doc, location: { search: '', pathname: '/' }, history: { replaceState() {} }, localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    URLSearchParams, Event: class { constructor(type) { this.type = type; } }, fetch: () => new Promise(() => {}), console
  };
  ventana.window = ventana;
  vm.createContext(ventana);
  vm.runInContext(datos, ventana);
  ventana.LO_MUEVE.procesadores.Prueba = [['De prueba', 9999]]; /* que nunca frene: así el resultado es el de la gráfica */
  vm.runInContext(codigo, ventana);
  const $ = doc.getElementById;
  return {
    doc, $, elegir: (id, v) => { const s = $('lm-' + id); s.value = v; if (v && s.value !== String(v)) throw new Error('No existe la opción ' + v); },
    enviar: () => form.dispatchEvent({ type: 'submit', preventDefault() {} }),
    pulsar: (n) => { n.focus(); n.dispatchEvent({ type: 'click' }); }
  };
}
const datos = leer('lo-mueve-datos.js'), codigo = leer('lo-mueve.js');
const voz = (p) => { const v = p.$('lm-voz'); return v ? v.textContent : null; };
const sal = { listas: [], detalles: [], webgl: [] };

const p = pagina();
const alinicio = { oculto: p.$('lm-resultado').hidden && p.$('lm-todos').hidden };
p.enviar();
sal.vacio = { ...alinicio, sigueOculto: p.$('lm-resultado').hidden, dice: voz(p), foco: p.doc.activeElement && p.doc.activeElement.id };
(pedido.listas || []).forEach(([c, g, r]) => {
  p.elegir('cpu', c); p.elegir('gpu', g); p.elegir('ram', r); p.enviar();
  sal.listas.push(Object.fromEntries(p.$('lm-lista').querySelectorAll('.lm-chip').map((b) => [b.dataset.id, (b.className.match(/nivel-(\w+)/) || [])[1]])));
});
if ((pedido.listas || []).length) {
  const lista = p.$('lm-lista'), boton = lista.querySelectorAll('.lm-chip')[3], id = boton.dataset.id;
  p.pulsar(boton);
  sal.pulsar = { esperado: id, juego: p.$('lm-juego').value, foco: p.doc.activeElement && p.doc.activeElement.id, dice: voz(p) };
  const visibles = lista.querySelectorAll('li:not([hidden])').length;
  p.pulsar(p.$('lm-ver-todos'));
  sal.verTodos = { visibles, foco: lista.querySelectorAll('.lm-chip').indexOf(p.doc.activeElement) };
}
(pedido.detalles || []).forEach(([c, g, r, j, ficha]) => {
  const q = pagina(ficha ? j : '');
  q.elegir('cpu', c); q.elegir('gpu', g); q.elegir('ram', r); if (!ficha) q.elegir('juego', j);
  q.enviar();
  sal.detalles.push({ clase: q.$('lm-resultado').className, texto: q.$('lm-resultado').textContent, dice: voz(q) });
});
(pedido.webgl || []).forEach((n) => sal.webgl.push(pagina('', n).$('lm-gpu').value));
process.stdout.write(JSON.stringify(sal));
