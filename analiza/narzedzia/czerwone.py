"""🔴 MODELE CZERWONE (prośba użytkownika, 12.2026): „modele czerwone” = to wyszukiwanie. Na grupę (S50, S60 = pule SZUKAJ / S+ / LOST;
cel: T50 x1x, T60 xx1 — prośba użytkownika „dla T60 z układu xx1, nie x1x”; --cel zmienia) najlepsze 3 modele, które:
  1. spełniają kryteria appki (min. cykli, LOST wg przedziałów; LOST — też min. LOST-ów) i mają najwyżej 2 LOST-y w całej historii
     (--max-lost 2, prośba użytkownika: przy 1–2 LOST-ach historia „po LOST-cie” nic nie mówi, liczy się tylko wygrana do k5),
  2. są teraz PO LOST-cie (ostatni zamknięty cykl = LOST, od niego bez WIN) i stoją na k1–k3 (--kroki, domyślnie 1-3 — prośba użytkownika: jak fioletowe;
     „czerwone na pierwszym kroku” = --kroki 1),
  3. mają ≥ 20 przypadków od obecnego kroku,
  4. ułożone wg wygranej od obecnego kroku do k5 w całej historii (--do-kroku 5; na k1 to „k1–k5”), potem k1–k5 całego modelu,
  5. między sobą różne gry: ten sam model w S i S+ — raz (S+), nakładanie zakładów < 30%;
     nakładanie z modelami użytkownika tylko wypisane („ten sam Nr co …”), wybiera użytkownik w OCENY.
--zapisz: ocena.py dla wybranych + pole „czerwony” (opis wyboru) → oceny.json; MOJE → OCENY pokazuje je na czerwono (🔴, ramka).
Potem commit i push w repo kody (SESJA_OCEN.md → Wysyłka).
Uczciwie (do odpowiedzi): po LOST-cie model wygrywa do k5 tak samo jak każdy na tym kroku (realnie od k1 ok. 82%, od k2 ok. 79%) —
wysoki % w historii to szczęśliwa historia modelu, nie reguła; świeży LOST obniża skalę 9 pkt, więc zwykle wychodzi OBSERWUJ.
Różnica z 🟣 fioletowymi (fioletowe.py): tam dowolny ostatni cykl (W1–W8 / LOST) i warunek „po takim kroku następny cykl zawsze do k5”, wybór
wg k1–k3; tu tylko po LOST-cie i tylko wygrana do k5 (LOST-ów za mało, żeby liczyć, co było po nich).
Użycie: python3 czerwone.py [S50 S60] [--stan ../px5060/kody/stan.json] [--kroki 1-3] [--do-kroku 5] [--max-lost 2] [--top 3] [--cel x1x|xx1] [--zapisz]"""
import argparse, json, os, sys
from argparse import Namespace
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import szukaj as S, ocena as O
from propozycje import skan, limit_lost

CEL = {'t50': 'x1x', 't60': 'xx1'}


def szukaj_grupa(t, cel, st, a):
    X = S.kody(a.stan, t); N = len(X); K = []; ile = 0
    nr_tel = {}   # najbliższe zakłady modeli z telefonu — ten sam Nr = ten sam mecz
    for app, c, mid, m in O.moje_modele(st, t):
        r = S.run(m, X, S.TPOS[c], S.ALPH[t])
        if r[0] == 'PEND' and c == cel:
            nr_tel.setdefault(r[2] + 1, []).append(f'{app}{t[1:]} {str(mid).split()[0]}')
    for app in ('S+', 'S', 'L'):
        f = os.path.join(S.katalog(), (S.REPO[app] + ('' if '{}' in S.REPO[app] else '{}')).format(t[1:]), 'szukaj', f'pool_{t}_{cel}.json')
        if not os.path.exists(f): print('  brak', f); continue
        P = json.load(open(f)); OUT = skan(P['pool'], X, t, cel); NR = P.get('nr') or range(1, len(P['pool']) + 1)
        for i, o in enumerate(OUT):
            cyk = int(o[:9].sum()); lost = int(o[8]); lim = limit_lost(cyk, P['rules']); k = int(o[9]) + 1
            if cyk < P['minCyc'] or lim is None or lost > lim or (app == 'L' and lost < P.get('minBust', 0)) or lost > a.max_lost:
                continue
            if not o[11] or k not in a.K:   # po LOST-cie, na kroku z --kroki
                continue
            ile += 1; r = int(o[k - 1:9].sum()); w = int(o[k - 1:a.do_k].sum())
            if r < 20:
                continue
            m = S.model(app, t, cel, NR[i])
            K.append(dict(app=app, cel=cel, nr=NR[i], m=m, k=k, w=w, r=r, w15=int(o[:a.do_k].sum()), cyk=cyk, lost=lost, w8=int(o[k - 1:8].sum()),
                          sp=json.dumps(list(m[1:5]) + [m[5] if len(m) > 5 else 1, m[6] if len(m) > 6 else ''])))
    K.sort(key=lambda x: (-round(x['w'] / x['r'], 3), -x['w15'] / x['cyk'], -x['r'], ['S+', 'S', 'L'].index(x['app'])))
    seen = set(); K = [x for x in K if not (x['sp'] in seen or seen.add(x['sp']))]   # ten sam model w S i S+ — raz (S+)
    wyb = []
    for x in K:
        if len(wyb) >= a.top: break
        ev, res = O.zaklady(x['m'], X, t, cel); A = {e[0] for e in ev}
        if any(A and len(A & w['A']) / len(A) >= 0.3 for w in wyb): continue
        x['A'] = A; x['zak'] = res[2] + 1 if res[0] == 'PEND' else None; x['tel'] = nr_tel.get(x['zak'], []) if x['zak'] else []
        wyb.append(x)
    return N, ile, wyb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('grupy', nargs='*', default=['S50', 'S60']); ap.add_argument('--stan', default=os.path.join(S.katalog(), 'kody', 'stan.json'))
    ap.add_argument('--top', type=int, default=3); ap.add_argument('--kroki', default='1-3'); ap.add_argument('--do-kroku', dest='do_k', type=int, default=5)
    ap.add_argument('--cel'); ap.add_argument('--max-lost', dest='max_lost', type=int, default=2); ap.add_argument('--zapisz', action='store_true')
    a = ap.parse_args(); x, _, y = a.kroki.partition('-'); a.K = set(range(int(x), int(y or x) + 1)); st = json.load(open(a.stan)); Kal = O.kalibracja(); W = []
    for g in a.grupy:
        t = 't' + g[1:]; cel = a.cel or CEL[t]
        N, ile, wyb = szukaj_grupa(t, cel, st, a)
        print(f"\n🔴 SZUKAJ {t.upper()} {cel} (kody do Nr {N}) · po LOST-cie na k{min(a.K)}–k{max(a.K)}, ≤ {a.max_lost} LOST, w kryteriach appki: {ile} · najlepsze wg wygranej od kroku do k{a.do_k}:")
        for k in wyb:
            print(f"   {k['app']}{t[1:]} {cel} P{k['nr']} · k{k['k']} · od k{k['k']} do k{a.do_k} {k['w']}/{k['r']} ({100 * k['w'] / k['r']:.1f}%) · k1–k{a.do_k} {k['w15']}/{k['cyk']}"
                  f" ({100 * k['w15'] / k['cyk']:.1f}%) · do k8 {k['w8']}/{k['r']} · LOST {k['lost']}" + (f" · zakład Nr {k['zak']}" if k['zak'] else '')
                  + (f" · ten sam Nr co {', '.join(k['tel'])}" if k['tel'] else ''))
            if not a.zapisz: continue
            na = Namespace(app=k['app'], tabela=t, cel_lub_wiersze=cel, nr=str(k['nr']), stan=a.stan, kody=os.path.dirname(a.stan), limit=None, poz=1, czekaj=1,
                           bok=False, cel=None, zapisz=False, rodzaj='propozycja', dni=14, werdykt=None, powod=None, m=None)
            w = O.ocen(na, st, Kal, cicho=True)
            w['czerwony'] = (f"🔴 model czerwony: po LOST-cie, k{k['k']} · od k{k['k']} do k{a.do_k} {k['w']}/{k['r']} ({100 * k['w'] / k['r']:.0f}%)"
                             f" · k1–k{a.do_k} {100 * k['w15'] / k['cyk']:.0f}%")
            print(f"      → {w['werdykt']}"); W.append(w)
        if len(wyb) < a.top: print(f'   (tylko {len(wyb)} spełnia kryteria)')
    if W:
        O.zapisz(os.path.join(os.path.dirname(a.stan), 'oceny.json'), W)


if __name__ == '__main__':
    main()
