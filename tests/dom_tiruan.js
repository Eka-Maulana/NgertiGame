// DOM tiruan kecil: cukup untuk menjalankan HUD gamepad (innerHTML, id, kelas, data-*, event)
const VOID = { br: 1, img: 1, input: 1, hr: 1, meta: 1 };
class CL { constructor(e) { this.e = e; } _l() { return (this.e.getAttribute('class') || '').split(/\s+/).filter(Boolean); }
  contains(c) { return this._l().includes(c); } add(c) { const l = this._l(); if (!l.includes(c)) l.push(c); this.e.setAttribute('class', l.join(' ')); }
  remove(c) { this.e.setAttribute('class', this._l().filter(x => x !== c).join(' ')); }
  toggle(c, on) { if (on === undefined) on = !this.contains(c); on ? this.add(c) : this.remove(c); return on; } }
class El {
  constructor(tag) { this.tagName = tag.toUpperCase(); this.attrs = {}; this.children = []; this.parent = null; this.ls = {}; this.textContent = '';
    const st = {}; st.setProperty = (k, v) => { st[k] = v; }; this.style = st; this.classList = new CL(this); }
  get id() { return this.attrs.id || ''; } set id(v) { this.attrs.id = v; }
  get className() { return this.attrs.class || ''; } set className(v) { this.attrs.class = v; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; } setAttribute(k, v) { this.attrs[k] = String(v); }
  removeAttribute(k) { delete this.attrs[k]; } hasAttribute(k) { return k in this.attrs; }
  appendChild(c) { c.parent = this; this.children.push(c); return c; }
  remove() { if (this.parent) { this.parent.children = this.parent.children.filter(x => x !== this); this.parent = null; } }
  addEventListener(t, f) { (this.ls[t] = this.ls[t] || []).push(f); } removeEventListener() {}
  fire(t, ev) { ev = Object.assign({ type: t, target: this, preventDefault() {}, stopPropagation() {} }, ev || {}); (this.ls[t] || []).forEach(f => f(ev)); }
  click() { this.fire('click'); }
  getBoundingClientRect() { return { left: 0, top: 0, width: 100, height: 100, right: 100, bottom: 100 }; }
  setPointerCapture() {}
  set innerHTML(h) {
    this.children = []; let cur = this; const re = /<(\/?)([a-zA-Z0-9]+)([^>]*)>/g; let m;
    while ((m = re.exec(h))) {
      if (m[1]) { if (cur.parent && cur !== this) cur = cur.parent; continue; }
      const e = new El(m[2]); const ar = /([\w-]+)(?:="([^"]*)")?/g; let a;
      while ((a = ar.exec(m[3]))) e.attrs[a[1]] = a[2] === undefined ? '' : a[2];
      cur.appendChild(e); if (!VOID[m[2].toLowerCase()] && !/\/\s*$/.test(m[3])) cur = e;
    }
  }
  get innerHTML() { return ''; }
  _all(out) { this.children.forEach(c => { out.push(c); c._all(out); }); return out; }
  _cocok(sel) { return sel.split(',').some(s => { s = s.trim();
      const m = s.match(/^([a-z]*)((?:\.[\w-]+)*)((?:\[[\w-]+\])*)$/); if (!m) throw new Error('selektor ' + s);
      if (m[1] && this.tagName !== m[1].toUpperCase()) return false;
      if (m[2] && !m[2].split('.').filter(Boolean).every(c => this.classList.contains(c))) return false;
      if (m[3] && !m[3].match(/[\w-]+/g).every(a => this.hasAttribute(a))) return false; return true; }); }
  querySelectorAll(sel) { return this._all([]).filter(e => e._cocok(sel)); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  contains(n) { while (n) { if (n === this) return true; n = n.parent; } return false; }
  closest(sel) { let e = this; while (e) { if (e._cocok && e._cocok(sel)) return e; e = e.parent; } return null; }
}
function buatDokumen() {
  const html = new El('html'), head = html.appendChild(new El('head')), body = html.appendChild(new El('body'));
  const d = { readyState: 'complete', head, body, documentElement: html, ls: {}, ev: [],
    createElement: t => new El(t), addEventListener(t, f) { (d.ls[t] = d.ls[t] || []).push(f); }, removeEventListener() {},
    dispatchEvent(e) { d.ev.push(e); }, getElementById: id => html._all([]).find(e => e.id === id) || null,
    querySelectorAll: s => html.querySelectorAll(s), querySelector: s => html.querySelector(s), elementFromPoint: () => d.titik || null };
  return d;
}
module.exports = { El, buatDokumen };
