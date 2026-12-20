// część ZESZYT dla po_win.py: dla modeli ZESZYTU z telefonu (id + Nr oceny T0) — pierwsza gra zamknięta po T0 (WIN na kroku / LOST) i jej Nr.
// Wejście (stdin): {"t50": [{"id": "u…", "T0": 15755}], "t60": [...]}; wyjście (stdout): {"id": {"s": krok, "win": true|false, "nr": Nr, "lim": limit} | null}
// Użycie: node po_win_zeszyt.js STAN.json [katalog_zeszyt] < lista.json
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
const [, , STAN, ZD0] = process.argv, ZD = ZD0 || path.join(process.env.PX5060 || path.join(__dirname, '..', '..', '..', 'px5060'), 'zeszyt');
const d = JSON.parse(fs.readFileSync(STAN, 'utf8')), Q = JSON.parse(fs.readFileSync(0, 'utf8')), out = {};
for (const T of ['t50', 't60']) {
  if (!(Q[T] || []).length) continue;
  const E = vm.runInNewContext(fs.readFileSync(path.join(ZD, T === 't50' ? 'silnik.js' : 'silnik60.js'), 'utf8') + '\n;({buildBook, liczModel, modDef});', {});
  const C = d[T].kody.match(/.{3}/g); let P = {};
  try { P = JSON.parse((d.storage || {})['zeszyt_v1_poprawki_' + T] || '{}') || {}; } catch (e) {}
  for (const nr in P) if (+nr >= 1 && +nr <= C.length && /^\d{3}$/.test(P[nr])) C[nr - 1] = P[nr];   // poprawki kodów z ZESZYTU — jak liczy appka
  const B = E.buildBook(C.length), L = JSON.parse((d.storage || {})[T === 't50' ? 'zeszyt_v1_modele' : 'zeszyt_v1_modele60'] || '[]');
  const nrOf = key => { const [k, p, r] = String(key).split('.').map(Number); for (let n = 1; n < B.pos.length; n++) { const q = B.pos[n]; if (q && q.k === k && q.p === p && q.r === r) return n; } return null; };
  for (const { id, T0 } of Q[T]) {
    const m = L.find(x => x.id === id); if (!m) { out[id] = null; continue; }
    const md = E.modDef(m), a = E.liczModel(C.slice(0, T0), E.buildBook(T0), md), b = E.liczModel(C, B, md), g = b.gry[a.gry.length];
    if (!g) { out[id] = null; continue; }   // gra jeszcze się nie zamknęła
    const keys = (g.pol || []).flatMap(h => h.rs || []), last = [...keys].reverse().find(x => x.hit) || keys[keys.length - 1];
    out[id] = { s: g.s, win: g.s <= md.limit, nr: last ? nrOf(last.key) : null, lim: md.limit };
  }
}
console.log(JSON.stringify(out));
