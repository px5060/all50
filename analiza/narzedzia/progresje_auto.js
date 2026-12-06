// ZESZYT — automatyczne progresje po końcu strony (prośba użytkownika, 06.12.2026: „gdy kończy się strona w zeszycie, niech z automatu
// wyszukuje modele progresji A i B dla T50 i T60 dla modeli, które są na pierwszej stronie po zakończeniu cyklu, oraz po 3 modele na LOST
// na 1 kroku po LOST z najwyższym odsetkiem wygranych na krokach 1–3”).
// Strona = T50 połówka karty (L / P), T60 strona 30 wierszy. Gdy skończy się strona (ostatni Nr strony ma kod), dla NOWEJ strony:
//   A  — 8 kroków: największa grupa układów, które teraz są na pierwszej próbie po grze i razem dają 8 wierszy, w historii były naraz na pierwszej
//        próbie ≥ 5 razy i nigdy wszystkie nie dostały triggera (= nigdy wszystkie 8 wierszy puste); wybór: najwięcej (układy × razy naraz)
//        — zeszyt_po_grze.js zestawy --wierszy 8 --grupa;
//   B  — 6 kroków: zestaw 2–3 takich układów dający 6 wierszy, najczęściej naraz, progresja ani razu nie przegrała — zestawy --wierszy 6;
//   L1–L3 — układy po LOST-cie, gra po nim na k1 (pusta trójka już była, żaden krok nie rozegrany), najwięcej gier wygranych na k1–k3 — polost1.
//        WYŁĄCZONE od 06.12.2026 (prośba użytkownika: „są gorsze od tego, co znajduje Claude w sesji — na razie zaprzestań”); liczy je tylko
//        z flagą --z-l. Bez niej stare automatyczne L tej tabeli i tak znikają przy przeliczeniu strony (jak każde stare auto).
// Cel: T50 środek (x1x), T60 xx1 (jak dotychczasowe progresje od Claude). Wynik → progresje.json (repo kodów) → ZESZYT (przytrzymanie karty).
// Stan automatu w progresje.json → auto: {t50|t60: {strona, od, do, kiedy}} — liczy, gdy kody doszły do „do” (koniec strony) albo przy pierwszym razie.
// Stare wpisy tej tabeli: poprzednie automatyczne i te, których wszystkie kroki są już rozegrane, znikają.
// Użycie: node progresje_auto.js [--stan …/kody/stan.json] [--plik …/kody/progresje.json] [--zapisz] [--wymus] [--kody-do t50:15684,t60:13290]
//   [--z-l]  (L1–L3 po LOST-cie — domyślnie wyłączone)
//   (uruchamia go akcja GitHuba w repo kodów po każdej wysyłce stan.json — .github/workflows/progresje.yml)
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path'), { execFileSync } = require('child_process');
const A = process.argv.slice(2), opt = (k, d) => { const i = A.indexOf('--' + k); return i < 0 ? d : A[i + 1]; }, flaga = k => A.includes('--' + k);
const D = process.env.PX5060 || path.join(__dirname, '..', '..', '..', 'px5060');
const STAN = opt('stan', path.join(D, 'kody', 'stan.json')), PLIK = opt('plik', path.join(D, 'kody', 'progresje.json'));
const NARZ = path.join(__dirname, 'zeszyt_po_grze.js'), CUT = Object.fromEntries(String(opt('kody-do', '')).split(',').filter(Boolean).map(x => x.split(':')));
const d = JSON.parse(fs.readFileSync(STAN, 'utf8'));
let prog = {}; try { prog = JSON.parse(fs.readFileSync(PLIK, 'utf8')) || {}; } catch (e) {}
if (!Array.isArray(prog.progresje)) prog.progresje = [];
prog.opis = prog.opis || 'Progresje od Claude dla ZESZYTU (przytrzymanie karty w ZESZYCIE pokazuje / chowa). kroki: Nr kodów po kolei; modele: zagrane = Nr kroków już zagranych bez trafienia, dalej = Nr kolejnych kroków.';
prog.auto = prog.auto || {};
const TAB = { t50: { silnik: 'silnik.js', cel: 'x1x', args: [] }, t60: { silnik: 'silnik60.js', cel: 'xx1', args: ['--t60', '--cel', 'xx1'] } };
const pc = (a, b) => b ? `${a}/${b} (${Math.round(100 * a / b)}%)` : '—';
const zm = [];

for (const t of ['t50', 't60']) {
  const T = TAB[t], E = vm.runInNewContext(fs.readFileSync(path.join(D, 'zeszyt', T.silnik), 'utf8') + '\n;({buildBook, partsOf});', {});
  let n = d[t].kody.length / 3; if (CUT[t] && +CUT[t] < n) n = +CUT[t];
  const B = E.buildBook(n + 150), kw = row => [...row.pre, ...(row.nr ? [row.nr] : []), ...row.dop];
  let str = null;   // strona z Nr n + 1 (pierwszy kod, którego jeszcze nie ma)
  for (let k = 0; k < B.cards.length && !str; k++) for (let p = 0; p < B.cards[k].parts.length && !str; p++) {
    const X = B.cards[k].parts[p].flatMap(kw); if (X.includes(n + 1)) str = { k, p, od: Math.min(...X), do: Math.max(...X) };
  }
  if (!str) { console.log(`${t}: nie znalazłem strony z Nr ${n + 1}`); continue; }
  const id = t === 't60' ? `${str.k}` : `${str.k}${str.p ? 'P' : 'L'}`, karta = t === 't60' ? `str. ${str.k}` : `${str.k} ${str.p ? 'P' : 'L'}`, st = prog.auto[t];
  if (st && st.strona === id && !flaga('wymus')) { console.log(`${t}: strona ${karta} już policzona (kody do Nr ${n}, koniec strony Nr ${str.do})`); continue; }
  const run = (...a) => JSON.parse(execFileSync('node', [NARZ, ...a, ...T.args, '--json', '--stan', STAN, ...(CUT[t] ? ['--kody-do', String(n)] : [])], { encoding: 'utf8', maxBuffer: 64 << 20 }).trim().split('\n').pop());
  const nowe = [], nr = x => ({ nr: x }), uk = U => U.map(w => w.join('·')).join(', ');
  const zA = run('zestawy', '--wierszy', '8', '--grupa', '--karta', id), zB = run('zestawy', '--wierszy', '6', '--top', '1', '--karta', id), zL = flaga('z-l') ? run('polost1', '--top', '3') : { modele: [] };   // L1–L3 wyłączone (06.12.2026)
  const gA = (zA.grupy || []).filter(g => g.naraz >= 5).sort((a, b) => b.uklady.length * b.naraz - a.uklady.length * a.naraz)[0];
  if (gA) nowe.push({ id: `${t}-${id}-A`, auto: 1, t, karta, nazwa: 'A', kolor: '#1a9b3a', cel: T.cel, kroki: gA.nr.flat().map(nr),
    opis: `auto po końcu strony · 8 kroków: ${gA.uklady.length} układów na 1. próbie po grze (${uk(gA.uklady)}); w historii naraz ${gA.naraz}×, ani razu wszystkie puste (wygrana na krokach ${gA.kroki.join(',')}); te 8 wierszy puste na ${pc(...gA.puste)} ${t === 't60' ? 'stron' : 'połów'}`, modele: [] });
  const zb = (zB.zestawy || []).find(z => !z.przeg);
  if (zb) nowe.push({ id: `${t}-${id}-B`, auto: 1, t, karta, nazwa: 'B', kolor: '#d62728', cel: T.cel, kroki: zb.nr.flat().map(nr),
    opis: `auto po końcu strony · 6 kroków: ${zb.uklady.length} układy (${uk(zb.uklady)}) naraz na 1. próbie po grze ${zb.naraz}×, progresja ani razu nie przegrała (wygrana na krokach ${zb.kroki.join(',')}); te 6 wierszy puste na ${pc(...zb.puste)} ${t === 't60' ? 'stron' : 'połów'}`, modele: [] });
  const teor = Math.round(100 * (1 - (1 - (t === 't60' ? 0.285 : 0.288)) ** 3));
  (zL.modele || []).forEach((m, i) => nowe.push({ id: `${t}-${id}-L${i + 1}`, auto: 1, t, karta: t === 't60' ? `str. ${m.k}` : `${m.k} ${m.p ? 'P' : 'L'}`, nazwa: `L${i + 1}`, kolor: ['#7a3fb0', '#9b59b6', '#5b2c86'][i], cel: T.cel, kroki: m.nr.map(nr),
    opis: `auto · po LOST-cie, gra na k1: ${m.w.join('·')} (limit k${zL.limit}) — gier ${m.gry}, LOST ${m.lost}, wygrane na k1–k3 ${pc(m.w13, m.gry)} (z samego przypadku ok. ${teor}%; najlepsze z ${zL.wszystkich} układów po LOST-cie na k1)`, modele: [] }));
  // stare wpisy tej tabeli: poprzednie automatyczne i rozegrane do końca
  const przed = prog.progresje.length;
  prog.progresje = prog.progresje.filter(P => P.t !== t || (!P.auto && (P.kroki || []).some(s => s.nr > n)));
  prog.progresje.push(...nowe); prog.progresje = prog.progresje.slice(-40);
  prog.auto[t] = { strona: id, od: str.od, do: str.do, kiedy: new Date().toISOString(), kody: n };
  zm.push(`${t.toUpperCase()} ${karta}: ${nowe.map(P => P.nazwa).join(', ') || 'nic nie znalazłem'}`);
  console.log(`${t}: strona ${karta} (Nr ${str.od}–${str.do}, kody do Nr ${n}) → ${nowe.length} progresji (usunięte stare: ${przed - (prog.progresje.length - nowe.length)})`);
  for (const P of nowe) console.log(`  ${P.nazwa}: ${P.kroki.map(s => s.nr).join(' · ')} — ${P.opis}`);
}
if (zm.length && flaga('zapisz')) { fs.writeFileSync(PLIK, JSON.stringify(prog, null, 1) + '\n'); console.log(`zapisano ${PLIK}`); }
if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, `opis=${zm.join(' · ')}\n`);
