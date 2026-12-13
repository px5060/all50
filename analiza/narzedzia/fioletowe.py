"""🟣 MODELE FIOLETOWE (prośba użytkownika, 12.2026): „modele fioletowe” = to wyszukiwanie. Na grupę (S50, S60 = pule SZUKAJ / S+ / LOST;
Z50, Z60 = ZESZYT) najlepsze 3 modele, które:
  1. są teraz na k1–k3 (--kroki, domyślnie 1-3) i ten krok jest już wyznaczony (SZUKAJ: „zakład ustawiony”; ZESZYT: gra otwarta, Nr kroku znany),
  2. mają ≥ 100 cykli / gier,
  3. po kroku, na którym skończył się ich ostatni cykl (W1–W8 albo LOST), następny cykl ZAWSZE zamykał się do k5
     (min. 8 przypadków po W1–W4, 5 po W5–W8 / LOST); gdy takich za mało — łagodniej: ≥ 85% (mówi o tym),
  4. ułożone wg wygranych na k1–k3 w całej historii,
  5. bez podwójnej stawki: SZUKAJ — nakładanie z MOJE i między sobą < 30%; ZESZYT — bez wspólnego wiersza z Twoimi modelami ZESZYTU
     i między sobą (ten sam cel), bez kolizji z MOJE (ocena.py).
--zapisz: ocena.py dla wybranych + pole „fiolet” (opis wyboru) → oceny.json; MOJE (OCENY, kafelki, tabelka MOJE MODELE) i ZESZYT pokazują je
na fioletowo. Potem commit i push w repo kody (SESJA_OCEN.md → Wysyłka).
Uczciwie (do odpowiedzi): następny cykl zamyka się do k5 tak samo często po każdym kroku (SZUKAJ ok. 87%, ZESZYT ok. 81%) — „zawsze do k5”
to szczęśliwa historia modelu, nie reguła; realnie w 3 krokach ok. 64%.
Użycie: python3 fioletowe.py [S50 S60 Z50 Z60] [--stan ../px5060/kody/stan.json] [--kroki 1-3] [--top 3] [--zapisz]"""
import argparse, json, os, subprocess, sys
from argparse import Namespace
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import szukaj as S, ocena as O

TU = os.path.dirname(os.path.abspath(__file__))
lab = lambda k: 'LOST' if k == 9 else f'W{k}'
mn = lambda X: 8 if X <= 4 else 5


def cykle(m, X, t, cel):
    ev = []; res = S.run(m, X, S.TPOS[cel], S.ALPH[t], ev=ev); c = []
    for bp, w, k in ev:
        if w: c.append(k)
        elif k == 8: c.append(9)
    return c, res


def szukaj_grupa(t, st, a):
    X = S.kody(a.stan, t); seen = set(); K = []; baza = {}
    for app, repo in (('S', f'szukaj{t[1:]}'), ('S+', f'szukaj{t[1:]}plus'), ('L', f'szukajbust{t[1:]}')):
        for cel in ('x1x',) if t == 't50' else ('x1x', 'xx1'):
            f = os.path.join(S.katalog(), repo, 'szukaj', f'pool_{t}_{cel}.json')
            if not os.path.exists(f): print('  brak', f); continue
            P = json.load(open(f))
            for nr, m in zip(P.get('nr') or range(1, len(P['pool']) + 1), P['pool']):
                key = (cel, json.dumps(m[:5] if len(m) == 5 or (len(m) == 7 and m[5] == 1 and not m[6]) else m))
                if key in seen: continue
                seen.add(key); c, res = cykle(m, X, t, cel)
                if len(c) < 100: continue
                for i in range(1, len(c)): b = baza.setdefault(c[i - 1], [0, 0]); b[0] += c[i] <= 5; b[1] += 1
                if res[0] != 'PEND' or res[3] + 1 not in a.K: continue   # zakład ustawiony na kroku z --kroki (domyślnie k1–k3)
                x = c[-1]; nx = [c[i] for i in range(1, len(c)) if c[i - 1] == x]
                K.append(dict(app=app, cel=cel, nr=nr, m=m, n=len(c), krok=res[3] + 1, lost=c.count(9), k13=sum(v <= 3 for v in c), X=x, nn=len(nx), h5=sum(v <= 5 for v in nx), zak=res[2] + 1))
    moje = [(f'{a_}{t[1:]} {i}', c_, {e[0] for e in O.zaklady(m_, X, t, c_)[0]}) for a_, c_, i, m_ in O.moje_modele(st, t)]
    wyb = []
    for prog, opis in ((1.0, 'zawsze do k5'), (0.85, 'łagodniej: ≥ 85% do k5')):
        for k in sorted([k for k in K if k['nn'] >= mn(k['X']) and k['h5'] >= prog * k['nn']], key=lambda k: (-k['k13'] / k['n'], -k['nn'])):
            if len(wyb) >= a.top: break
            if any(w['app'] == k['app'] and w['nr'] == k['nr'] and w['cel'] == k['cel'] for w in wyb): continue
            A = {e[0] for e in O.zaklady(k['m'], X, t, k['cel'])[0]}
            if any(c_ == k['cel'] and A and len(A & B) / len(A) >= 0.3 for _, c_, B in moje): continue
            if any(w['cel'] == k['cel'] and A and len(A & w['A']) / len(A) >= 0.3 for w in wyb): continue
            k['A'] = A; k['opis'] = opis; wyb.append(k)
    return X, baza, len(K), wyb


def zeszyt_grupa(t, st, a):
    out = subprocess.run(['node', os.path.join(TU, 'fioletowe_zeszyt.js'), t, a.stan, '', ','.join(map(str, a.K))], capture_output=True, text=True)
    d = json.loads(out.stdout.strip().splitlines()[-1]); baza = {int(k): v for k, v in d['baza'].items()}
    twoje = [m for m in O.jl(st.get('storage', {}).get('zeszyt_v1_modele' + ('60' if t == 't60' else ''), '[]'), []) if isinstance(m, dict) and isinstance(m.get('w'), list)]
    cel = lambda df: (df.get('cel') or ['x1x'])[0]
    wyb = []
    for prog, opis in ((1.0, 'zawsze do k5'), (0.85, 'łagodniej: ≥ 85% do k5')):
        for k in sorted([k for k in d['kand'] if k['nn'] >= mn(k['X']) and k['h5'] >= prog * k['nn']], key=lambda k: (-k['k13'] / k['n'], -k['nn'])):
            if len(wyb) >= a.top: break
            w = set(k['def']['w'])
            if any(x['nazwa'] == k['nazwa'] for x in wyb): continue
            if any(w & set(m['w']) and (t == 't50' or (m.get('cel') or ['?'])[0] == cel(k['def'])) for m in twoje): continue
            if any(w & set(x['def']['w']) and cel(x['def']) == cel(k['def']) for x in wyb): continue
            k['opis'] = opis; wyb.append(k)
    return d['n'], baza, len(d['kand']), wyb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('grupy', nargs='*', default=['S50', 'S60', 'Z50', 'Z60']); ap.add_argument('--stan', default=os.path.join(S.katalog(), 'kody', 'stan.json'))
    ap.add_argument('--top', type=int, default=3); ap.add_argument('--kroki', default='1-3'); ap.add_argument('--zapisz', action='store_true')
    a = ap.parse_args(); x, _, y = a.kroki.partition('-'); a.K = set(range(int(x), int(y or x) + 1)); st = json.load(open(a.stan)); Kal = O.kalibracja(); W = []
    for g in a.grupy:
        t = 't' + g[1:]; zesz = g[0] == 'Z'
        n, baza, ile, wyb = (zeszyt_grupa if zesz else szukaj_grupa)(t, st, a)
        n = n if zesz else len(n)
        tot = [sum(v[0] for v in baza.values()), sum(v[1] for v in baza.values())]
        print(f"\n🟣 {'ZESZYT' if zesz else 'SZUKAJ'} {t.upper()} (kody do Nr {n}) · wyznaczony k{min(a.K)}–k{max(a.K)}, ≥ 100 cykli: {ile} · następny cykl do k5 po dowolnym kroku: {100 * tot[0] / max(tot[1], 1):.1f}%")
        for k in wyb:
            nm = k['nazwa'] if zesz else f"{k['app']}{t[1:]} {k['cel']} P{k['nr']}"
            print(f"   {nm} · k{k['krok']} Nr {k['nr'] if zesz else k['zak']} · k1–k3 {k['k13']}/{k['n']} ({100 * k['k13'] / k['n']:.0f}%) · ostatni {lab(k['X'])} → do k5 {k['h5']}/{k['nn']} · LOST {k['lost']} · {k['opis']}")
            if not a.zapisz: continue
            if zesz:
                df = k['def']; na = Namespace(app='zeszyt', tabela=t, cel_lub_wiersze=','.join(map(str, df['w'])), nr=None, stan=a.stan, kody=os.path.dirname(a.stan),
                                              limit=df['limit'], poz=df.get('poz', 1), czekaj=df.get('czekaj', df.get('cz', 1)), bok=df.get('war') == 'boki',
                                              cel=(df.get('cel') or [None])[0], zapisz=False, rodzaj='propozycja', dni=14, werdykt=None, powod=None, m=None)
            else:
                na = Namespace(app=k['app'], tabela=t, cel_lub_wiersze=k['cel'], nr=str(k['nr']), stan=a.stan, kody=os.path.dirname(a.stan), limit=None, poz=1, czekaj=1,
                               bok=False, cel=None, zapisz=False, rodzaj='propozycja', dni=14, werdykt=None, powod=None, m=None)
            w = O.ocen(na, st, Kal, cicho=True)
            w['fiolet'] = f"🟣 model fioletowy: k{k['krok']} już wyznaczony · ostatni cykl {lab(k['X'])} → następny do k5 {k['h5']}/{k['nn']} · k1–k3 {100 * k['k13'] / k['n']:.0f}%"
            print(f"      → {w['werdykt']}"); W.append(w)
        if len(wyb) < a.top: print(f'   (tylko {len(wyb)} spełnia kryteria)')
    if W:
        O.zapisz(os.path.join(os.path.dirname(a.stan), 'oceny.json'), W)


if __name__ == '__main__':
    main()
