// 🟣 MODELE FIOLETOWE — część ZESZYT (woła fioletowe.py): układy ZESZYTU z otwartą grą na kroku z listy (domyślnie k1–k3, Nr znany), ≥ 100 gier.
// Na wyjściu JSON: {tabela, n, baza: {X: [do k5, przypadków]}, kand: [...]} — dla każdego kandydata: ostatnia gra (X = krok WIN albo 9 = LOST),
// po wcześniejszych X: ile następnych gier zamknęło się do k5, k1–k3 całej historii, LOST-y.
// Użycie: node fioletowe_zeszyt.js t50|t60 STAN.json [katalog_zeszyt] [kroki, np. 1,2,3]
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
const [, , T, STAN, ZD0, KR] = process.argv, KS = (KR || '1,2,3').split(',').map(Number), ZD = ZD0 || path.join(process.env.PX5060 || path.join(__dirname, '..', '..', '..', 'px5060'), 'zeszyt');
const E = vm.runInNewContext(fs.readFileSync(path.join(ZD, T === 't50' ? 'silnik.js' : 'silnik60.js'), 'utf8') + '\n;({buildBook, liczModel, modDef});', {});
const d = JSON.parse(fs.readFileSync(STAN, 'utf8')), C = d[T].kody.match(/.{3}/g);
let P = {}; try { P = JSON.parse((d.storage || {})['zeszyt_v1_poprawki_' + T] || '{}') || {}; } catch (e) {}
for (const nr in P) if (+nr >= 1 && +nr <= C.length && /^\d{3}$/.test(P[nr])) C[nr - 1] = P[nr];
const B = E.buildBook(C.length), kand = [], baza = {};
const kat = (x, L) => x > L ? 9 : x;
const defs = [];
if (T === 't50') { for (let a = 1; a <= 28; a++) for (let b = a + 1; b <= 28; b++) for (let c = b + 1; c <= 28; c++) for (const war of ['', 'boki']) defs.push({ w: [a, b, c], poz: 1, czekaj: 1, war, limit: 9 }); }
else for (const cel of ['x1x', 'xx1']) for (let a = 1; a <= 30; a++) for (let b = a + 1; b <= 30; b++) for (const w of [[a, b], ...Array.from({ length: 30 - b }, (_, i) => [a, b, b + 1 + i])]) defs.push({ w, cel: [cel], cz: 1, limit: 9 });
for (const def of defs) {
  const M = E.liczModel(C, B, E.modDef(def)), s = M.gry.map(g => g.s), n = s.length, L = def.limit;
  if (n < 100) continue;
  for (let i = 1; i < n; i++) { const k = kat(s[i - 1], L); baza[k] = baza[k] || [0, 0]; baza[k][0] += s[i] <= 5; baza[k][1]++; }
  const t = M.teraz; if (!t || !t.gra || !KS.includes(t.s) || t.bez) continue;
  const X = kat(s[n - 1], L), nx = []; for (let i = 1; i < n; i++) if (kat(s[i - 1], L) === X) nx.push(s[i]);
  kand.push({ nazwa: M.nazwa, def, krok: t.s, n, lost: s.filter(x => x > L).length, k13: s.filter(x => x <= 3).length, X, nn: nx.length, h5: nx.filter(x => x <= 5).length, nr: t.nr });
}
console.log(JSON.stringify({ tabela: T, n: C.length, baza, kand }));
