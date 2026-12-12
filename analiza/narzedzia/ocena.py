"""Ocena jednego modelu (prośba użytkownika: przy każdej analizie modelu na życzenie te same kroki, a wynik trafia do MOJE → OCENY).
  1. Stan teraz — krok, stawka, najbliższy zakład.
  2. Historia (kryterium użytkownika) — wygrana do k8 (ZESZYT: do limitu) od obecnego kroku i w 3 krokach, obie połowy historii.
  3. Uczciwa szansa — kalibracja.json (czy historia przewidywała na kodach, których wybór nie znał) + jak łatwo o taki wynik przypadkiem.
  4. Symulacja — Monte Carlo przyszłych kodów (SZUKAJ) / plan wierszy (ZESZYT): wygrana, LOST, koszt, czas.
  5. Nakładanie — czy model gra na tych samych wierszach co modele w MOJE (podwójna stawka na jeden mecz).
  Sposób gry (SZUKAJ, prośba użytkownika): prosta progresja (TERAZ / LOST po LOST-cie) czy BANK +3 / +5 — jak w MOJE (bankOf, skala 9 pkt banku),
  sugestia w polu `gra` (MOJE: ＋ Do MOJE / LOST / BANK, przy Twoim modelu Przenieś do BANK / TERAZ).
  6. Werdykt (GRAĆ / OBSERWUJ / NIE GRAĆ) i czym się kierowałem. SZUKAJ: skala 9 pkt z aplikacji (pkt9.js) jako czynnik, nie wyrok —
     ważona wg sytuacji (od k3 liczy się seria od obecnego kroku); --werdykt X --powod "…" = wyważenie Claude w okolicznościach modelu.
Rodzaj (prośba użytkownika): model, którego telefon nie ma = propozycja Claude (w MOJE: „＋ Dodaj do MOJE” / „Usuń analizę”); model, który
użytkownik sam dodał do MOJE / ZESZYTU = ocena jego modelu („Zostaw w MOJE” / „Usuń z MOJE”). Rozpoznaje stan.json, --rodzaj wymusza.
Użycie:  python3 ocena.py S+ t60 xx1 2496 [--stan ../px5060/kody/stan.json] [--zapisz]
         python3 ocena.py zeszyt t50 19,20,28 --limit 10 [--poz 1] [--czekaj 1] [--bok] [--zapisz]
         python3 ocena.py zeszyt t60 6,11,18 --cel x1x --limit 10 [--czekaj 1] [--zapisz]
         python3 ocena.py nowe [--zapisz]   modele z telefonu (MOJE GRY, BANK, ZESZYT), których jeszcze nie oceniałem — tylko je
                                            (prośba użytkownika: raz ocenionego modelu nie oceniać znowu; ponownie tylko na prośbę)
         python3 ocena.py nieaktualne [--zapisz]   start sesji: oceny modeli po LOST-cie / SZUKAJ LOST, w których zmienił się stan „po LOST-cie”
         python3 ocena.py lista            oceny w oceny.json i ich stan (decyzja z telefonu albo samo: „nie ma go już” / „dodany poza OCENAMI”)
         python3 ocena.py wyczysc [--dni 14]  start sesji: usuwa oceny modeli, których nie ma w telefonie (decyzja starsza niż N dni
                                           albo Twój model usunięty poza OCENAMI); ocena modelu w telefonie zostaje (znaczek 🔍, `nowe` go pomija)
--zapisz: dopisuje / podmienia ocenę w oceny.json w repo z kodami (MOJE → OCENY); potem commit i push (git pull --rebase przed)."""
import argparse, json, math, os, random, re, subprocess, sys, tempfile
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import szukaj as S

TU = os.path.dirname(os.path.abspath(__file__))
NF = {'S': 5, 'S+': 7, 'L': 5}
PFX = {'S': '_szukaj_v1_', 'S+': '_szukajp_v1_', 'L': '_szbust_v1_'}
CEL60 = {'2/3xx': ['2', '3'], '1xx': ['1'], '1-3xx': ['1', '2', '3'], 'x1x': ['x1x'], 'xx1': ['xx1']}
CELN = {','.join(v): k for k, v in CEL60.items()}   # ['1'] → '1xx'
ILE_UKLADOW = {'t50': 3276 * 4, 't60': (435 + 4060) * 4}   # ZESZYT: przeszukiwane układy (do „szansy przypadku”)


def jl(s, d):
    try:
        v = json.loads(s)
        return v if v is not None else d
    except Exception:
        return d


def ogon(w, r, q):
    """P(co najmniej w wygranych z r | szansa q) — jak łatwo o taki wynik przypadkiem"""
    return sum(math.comb(r, i) * q ** i * (1 - q) ** (r - i) for i in range(w, r + 1)) if r else 1.0


def pct(a, b):
    return f'{a}/{b} ({100 * a / b:.0f}%)' if b else '—'


def kalibracja():
    p = os.path.join(TU, '..', 'kalibracja.json')
    return json.load(open(p)) if os.path.exists(p) else {}


def moje_modele(stan, tabela):
    """modele z list MOJE GRY (S / S+ / L) i BANK z telefonu: (app, cel, id, m)"""
    St = stan.get('storage', {}); out = []
    for app, pf in PFX.items():
        for cel in ('x1x', 'xx1'):
            for g in jl(St.get(f'{tabela}{pf}moje_{cel}', '[]'), []):
                if isinstance(g, dict) and isinstance(g.get('m'), list):
                    out.append((app, cel, g.get('id', '?'), g['m'][:NF[app]]))
    for b in jl(St.get('moje_v1_bank', '[]'), []):
        if isinstance(b, dict) and b.get('t') == tabela and isinstance(b.get('m'), list) and b.get('a') in NF:
            out.append((b['a'], b['tg'], (b.get('id') or '?') + ' BANK', b['m'][:NF[b['a']]]))
    seen = set(); res = []
    for x in out:
        key = (x[0], x[1], json.dumps(x[3]))
        if key not in seen:
            seen.add(key); res.append(x)
    return res


def zaklady(m, X, tabela, cel):
    ev = []; res = S.run(m, X, S.TPOS[cel], S.ALPH[tabela], ev=ev)
    return ev, res


def mc_szukaj(m, X, tabela, cel, k, n=2000, seed=7):
    """Monte Carlo: przyszłe kody losowane z częstości kodów w historii (kody bez pamięci), model gra dalej od obecnego stanu do końca cyklu"""
    alph, tp = S.ALPH[tabela], S.TPOS[cel]; rnd = random.Random(seed)
    freq = [sum(1 for c in X if c == a) for a in alph]
    _, res = zaklady(m, X, tabela, cel); N = len(X)
    wyn = []
    for _ in range(n):
        F = rnd.choices(alph, weights=freq, k=600); XS = X + F; bs = k - 1; koszt = 0; koniec = None
        if res[0] == 'PEND':
            bp = res[2]; koszt += S.ST[bs]; w = XS[bp][tp] == '1'
            if w:
                koniec = (bs + 1, bp - N + 1)
            elif bs == 7:
                koniec = (9, bp - N + 1)
            else:
                state = (0, 0, 0, bs + 1, bp + 1)
        else:
            state = res[1]
        if koniec is None:
            ev = []; S.run(m, XS, tp, alph, state=state, ev=ev)
            for bp, w, krok in ev:
                koszt += S.ST[krok - 1]
                if w:
                    koniec = (krok, bp - N + 1); break
                if krok == 8:
                    koniec = (9, bp - N + 1); break
        wyn.append((koniec or (0, None), koszt))
    return wyn


PKT9_MAX = {'boot med > 0': 2, 'P(straty) < 0,35': 1, '5 okresów': 2, 'LOST przy K7': 2, '40%: 0 LOST, +': 1, '0 LOST K8': 1}


def pkt9(app, tabela, ev, N):
    """skala „pkt z 9” z aplikacji SZUKAJ (kod aplikacji przez pkt9.js) na zamkniętych cyklach modelu; None = za mało zakładów (< 20)"""
    repo = (S.REPO[app] + ('' if '{}' in S.REPO[app] else '{}')).format(tabela[1:])
    cyc = [[krok if w else 9, bp] for bp, w, krok in ev if w or krok == 8]
    out = subprocess.run(['node', os.path.join(TU, 'pkt9.js'), repo], input=json.dumps({'N': N, 'cyc': cyc}), capture_output=True, text=True)
    return json.loads(out.stdout) if out.returncode == 0 and out.stdout.strip() else None


def bank_stan(M, bs, ph, w):
    """BANK +w jak w MOJE (bankOf, od 1.69.0 z limitem): bank gra w każdym cyklu modelu tylko jego pierwsze w zakładów; WIN modelu w oknie = WIN banku
    na kroku (przeniesione kroki + krok modelu), inaczej bank przegrywa okno i gra dalej w następnym cyklu — do limitu (+3 k9 1024 zł, +5 k10 2048 zł);
    przegrany krok limitu = LOST banku, od następnego cyklu modelu bank od k1.
    M = krok WIN modelu w każdym zamkniętym cyklu (99 = LOST), bs = przegrane zakłady bieżącego cyklu, ph = 2: zakład ustawiony"""
    lim = 9 if w == 3 else 10; carry, ser, lost = 0, [], 0
    for m in M:
        if m <= w:
            ser.append(carry + m); carry = 0
        else:
            carry += w
            if carry >= lim:
                lost += 1; carry = 0
    bust = bs >= w and carry + w >= lim   # w tym cyklu bank przegrał już krok limitu — LOST teraz, od k1 po końcu cyklu modelu
    okno = bs < w; ws = carry + 1 if okno else 1 if bust else carry + w + 1; nxt = carry + bs + 1 if okno else ws; otw = carry + bs if okno else 0 if bust else carry + w
    eq = lambda x: sum(1 for m in M if m == x); gt = lambda x: sum(1 for m in M if m > x)
    surv, cum, p = 1.0, 0.0, []
    for i in range(3 if w == 3 else 2):   # szanse z historii: najbliższe okno (w bieżącym cyklu — tylko cykle, w których model też przegrał bs), potem kolejne
        war = i == 0 and okno; base = gt(bs) if war else len(M)
        if not base or ws + i * w > lim:   # okna tylko do limitu banku
            break
        pw = 0
        for x in range(bs + 1 if war else 1, w + 1):
            cum += surv * eq(x) / base; pw += eq(x) / base
        surv *= 1 - pw; p.append(cum)
    return {'w': w, 'nxt': nxt, 'stawka': S.ST[nxt - 1] if nxt <= 8 else 512 * 2 ** (nxt - 8), 'teraz': okno and ph == 2, 'okno': okno, 'ws': ws, 'we': ws + w - 1,
            'maxk': max(ser + [otw] + ([lim] if lost or bust else [])), 'lost': lost, 'bust': bust, 'lim': lim, 'first': sum(1 for x in ser if x <= w) / (len(ser) + lost) if ser or lost else 0,
            'p1': p[0] if p else None, 'p2': p[1] if len(p) > 1 else None, 'serii': len(ser) + lost, 'carry': carry, 'do8': sum(1 for x in ser if x <= 8)}   # serii: WIN-y i LOST-y banku


def sposob_gry(k, stawka, zaklad, w8, r8, po_lost, s9, b9, B, M):
    """prośba użytkownika: po ocenie — lepiej prosta progresja (TERAZ; model po LOST — zakładka LOST) czy BANK, a BANK tylko wtedy, gdy ma jako model
    wyraźnie lepsze szanse niż prosta progresja: w całej historii seria banku (WIN-y i LOST-y banku) kończy się WIN do k8 (stawka ≤ 512 zł) częściej
    niż cykl prostej progresji — o ≥ 2 pp przy ≥ 30 seriach (bank ma limit: +3 k9 1024 zł, +5 k10 2048 zł), skala 9 pkt banku ≥ 7 i nie niższa niż
    prostej, a bank nie jest teraz w środku serii (krok banku ≤ k5). Inaczej prosta progresja. To samo liczy MOJE przy znaczku sposobu gry (1.78.0)."""
    tz = 'LOST' if po_lost else 'TERAZ'; wiersze = []; kd = sum(S.ST[k - 1:8]); pw = sum(1 for x in M if x <= 8); pr = pw / len(M)
    wiersze.append(f'prosta progresja ({"zakładka LOST — model jest po LOST" if po_lost else "TERAZ"}): k{k} {stawka} zł · {zaklad} · do k8 {pct(w8, r8)} · '
                   f'skala {s9 if s9 is not None else "—"}/9 · koszt do k8 najwyżej {kd} zł · cały model: WIN do k8 w {pw}/{len(M)} cykli ({pr:.1%})')
    for b in B:
        st = 'gra teraz' if b['teraz'] else f'okno k{b["ws"]}–k{b["we"]} trwa' if b['okno'] else ('LOST banku w tym cyklu, ' if b['bust'] else '') + f'czeka na WIN modelu, potem okno k{b["ws"]}–k{b["we"]}'
        wiersze.append(f'BANK +{b["w"]}: {st} · k{b["nxt"]} {b["stawka"]} zł' + (f' (przeniesione z historii {b["carry"]} kroków)' if b['carry'] else '')
                       + (f' · w tym oknie {b["p1"]:.0%}' if b['p1'] is not None else '') + (f', w 2 oknach {b["p2"]:.0%}' if b['p2'] is not None else '')
                       + f' · {b["first"]:.0%} serii wygranych w 1. oknie · najdłuższa seria k{b["maxk"]} · LOST banku (k{b["lim"]}): {b["lost"]}'
                       + f' · cały model: WIN do k8 w {b["do8"]}/{b["serii"]} serii ({b["do8"] / b["serii"]:.1%}, {100 * (b["do8"] / b["serii"] - pr):+.1f} pp wobec prostej)'
                       + f' · skala {b9[b["w"]] if b9[b["w"]] is not None else "—"}/9')
    s9_ = s9 if s9 is not None else -1; zysk = lambda b: b['do8'] / b['serii'] - pr if b['serii'] else -1
    zb = sorted(B, key=lambda b: (-zysk(b), b['w']))[0]; pz = b9[zb['w']]; dz = zysk(zb)   # bank z większą przewagą szans nad prostą
    if dz >= 0.02 and zb['serii'] >= 30 and pz is not None and pz >= 7 and pz >= s9_ and zb['nxt'] <= 5:
        z = {'zalecana': 'BANK', 'bank': zb['w'], 'po_lost': po_lost,
             'tx': f'BANK +{zb["w"]} — lepsze szanse jako model: WIN do k8 w {zb["do8"] / zb["serii"]:.1%} serii banku wobec {pr:.1%} cykli prostej '
                   f'({100 * dz:+.1f} pp), skala {pz}/9 wobec {s9 if s9 is not None else "—"}/9; teraz k{zb["nxt"]} {zb["stawka"]} zł'}
    else:
        bb = max(B, key=zysk); pw_ = (f'bank nie ma lepszych szans jako model: WIN do k8 w serii banku +3 {B[0]["do8"] / max(1, B[0]["serii"]):.1%}, '
                                     f'+5 {B[1]["do8"] / max(1, B[1]["serii"]):.1%} wobec {pr:.1%} cykli prostej' if zysk(bb) < 0.02 or bb['serii'] < 30
                                     else f'przewaga banku +{bb["w"]} ({100 * zysk(bb):+.1f} pp) bez potwierdzenia w skali (+3 {b9[3]}/9, +5 {b9[5]}/9; prosta {s9}/9)' if (b9[bb['w']] or -1) < max(7, s9_)
                                     else f'bank +{bb["w"]} jest teraz w środku serii (k{bb["nxt"]} {bb["stawka"]} zł — przeniesione przegrane z historii)')
        z = {'zalecana': tz, 'bank': None, 'po_lost': po_lost, 'tx': f'prosta progresja ({tz}) — {pw_}; limit k8, koszt najwyżej {kd} zł'}
    z['pp'] = {str(b['w']): round(100 * zysk(b), 1) if b['serii'] >= 30 else None for b in B}   # przewaga banku jako modelu (pp) — znaczek w MOJE
    wiersze.append(f'➜ sugestia: {z["tx"]}' + (f' · limit banku: k{zb["lim"]} ({512 * 2 ** (zb["lim"] - 8)} zł), przegrany = LOST banku' if z['zalecana'] == 'BANK' else ''))
    return z, wiersze


def spr9(K):
    """sprawdzenie skali 9 pkt (kalibracja_pkt9.py → SKALA9 w kalibracja.json): jak trafiały potem modele z ≥ 7 i ≤ 4 pkt"""
    G = {g['pkt']: g for g in (K.get('SKALA9') or {}).get('grupy', []) if g['grupa'] == 'wszystkie modele pul'}
    if '≥ 7' not in G or '≤ 4' not in G:
        return []
    d = G.get('≥ 7 − ≤ 4', {})
    return [f"sprawdzenie (kalibracja): po wyborze modele z ≥ 7 pkt trafiały × {G['≥ 7']['wzgledem']:.2f}, z ≤ 4 pkt × {G['≤ 4']['wzgledem']:.2f} modeli tej samej tabeli i celu"
            + (f" — słaby sygnał (szansa, że ≥ 7 lepsze, ok. {d['szansa_lepsze']:.0%}; jeden okres)" if d else '')]


def zid(t, md):
    """id oceny modelu ZESZYTU — to samo przy ocenie i przy szukaniu nieocenionych"""
    return f'Z|{t}|{".".join(map(str, sorted(md["w"])))}|{md.get("poz", "")}|{md["czekaj"]}|{md.get("war", "")}|{md.get("cel", "")}|{md["limit"]}'


def modele_telefonu(stan):
    """modele z telefonu, które ocena.py umie ocenić → [(id oceny, nazwa, argumenty)]: listy MOJE GRY (S / S+ / L) i BANK z numerem P,
    ZESZYT T50 / T60 (RAZEM i modele spoza puli „N…” pomija)"""
    out = []
    for t in ('t50', 't60'):
        for app, cel, mid, m in moje_modele(stan, t):
            nr = str(mid).split()[0]
            if re.match(r'^P\d+$', nr):
                out.append((f'{app}|{t}|{cel}|{nr}', f'{app}{t[1:]} {cel} {nr}', dict(app=app, tabela=t, cel_lub_wiersze=cel, nr=nr[1:], m=m)))
    St = stan.get('storage', {})
    for z in jl(St.get('zeszyt_v1_modele', '[]'), []):
        if isinstance(z, dict) and isinstance(z.get('w'), list) and len(z['w']) == 3:
            md = {'w': sorted(z['w']), 'poz': z.get('poz', 1), 'czekaj': z.get('czekaj', 1), 'war': z.get('war') or '', 'limit': z.get('limit', 9)}
            out.append((zid('t50', md), f'ZESZYT T50 {"·".join(map(str, md["w"]))}{" +bok" if md["war"] else ""} k{md["limit"]}', dict(app='zeszyt', tabela='t50', cel_lub_wiersze=','.join(map(str, md['w'])),
                                                                                                       poz=md['poz'], czekaj=md['czekaj'], bok=md['war'] == 'boki', limit=md['limit'])))
    for z in jl(St.get('zeszyt_v1_modele60', '[]'), []):
        cn = CELN.get(','.join(z.get('cel') or [])) if isinstance(z, dict) else None
        if cn and isinstance(z.get('w'), list):
            md = {'w': sorted(z['w']), 'cel': cn, 'czekaj': z.get('cz', 1), 'limit': z.get('limit', 9)}
            out.append((zid('t60', md), f'ZESZYT T60 {cn} {"·".join(map(str, md["w"]))} k{md["limit"]}', dict(app='zeszyt', tabela='t60', cel_lub_wiersze=','.join(map(str, md['w'])),
                                                                                                          cel=cn, czekaj=md['czekaj'], limit=md['limit'])))
    return out


def w_telefonie(wpis, stan):
    """czy model z oceny jest w telefonie (listy MOJE GRY, BANK, ZESZYT) — wtedy to ocena modelu użytkownika"""
    St = stan.get('storage', {})
    if wpis['gdzie'] == 'ZESZYT':
        L = jl(St.get('zeszyt_v1_modele' if wpis['tabela'] == 't50' else 'zeszyt_v1_modele60', '[]'), [])
        if wpis['tabela'] == 't50':
            return any(m.get('w') == wpis['w'] and m.get('limit') == wpis['limit'] and m.get('poz', 1) == wpis['poz'] and m.get('czekaj', 1) == wpis['czekaj'] and (m.get('war') or '') == wpis['war'] for m in L if isinstance(m, dict))
        return any(m.get('w') == wpis['w'] and m.get('limit') == wpis['limit'] and m.get('cel') == wpis['cel'] and m.get('cz', 1) == wpis['cz'] for m in L if isinstance(m, dict))
    sp = json.dumps(wpis['m'][:NF[wpis['app']]])
    return any(x[0] == wpis['app'] and x[1] == wpis['cel'] and json.dumps(x[3]) == sp for x in moje_modele(stan, wpis['tabela']))


def stan_oceny(o, stan, dec):
    """stan oceny jak w MOJE (ocStan): (decyzja z telefonu | None, model w telefonie?, opis) — bez decyzji: Twój model, którego już nie ma
    w telefonie → „nie ma go już” (samo), propozycja, której model jest już w telefonie → „dodany poza OCENAMI” (samo), inaczej czeka"""
    z = dec.get(f"{o['id']}|{o['data']}"); w = w_telefonie(o, stan)
    if z:
        return z, w, f"telefon: {z['d']} {datetime.fromtimestamp(z['t'] / 1000).strftime('%d.%m %H:%M')}"
    if o.get('rodzaj', 'propozycja') == 'moj':
        return None, w, 'czeka na decyzję' if w else 'nie ma go już w telefonie (samo)'
    return None, w, 'dodany poza OCENAMI (samo)' if w else 'czeka na decyzję'


def ocena_szukaj(a, stan, K):
    tabela, cel, nr, app = a.tabela, a.cel, int(str(a.nr).lstrip('Pp')), a.app
    X = S.kody(a.stan, tabela); m = getattr(a, 'm', None) or S.model(app, tabela, cel, nr); tp = S.TPOS[cel]   # model z telefonu ma pierwszeństwo
    p = sum(c[tp] == '1' for c in X) / len(X); p500 = sum(c[tp] == '1' for c in X[-500:]) / 500
    r = S.analiza(m, X, tabela, cel, do_k=8, okno=3); k = r['k']
    ev, res = zaklady(m, X, tabela, cel); hh = sum(1 for e in ev if e[1]); bh = len(ev)
    w8, r8 = r['od_kroku']; w3, _ = r['w_oknie']
    n0 = (K.get('SZUKAJ') or {}).get('n0', 1e9); h = (hh + n0 * p) / (bh + n0)
    s8, s3 = 1 - (1 - h) ** max(0, 9 - k), 1 - (1 - h) ** max(0, min(3, 9 - k)); q8 = 1 - (1 - p) ** max(0, 9 - k); q3 = 1 - (1 - p) ** max(0, min(3, 9 - k))
    tail = ogon(w8, r8, q8)
    MC = mc_szukaj(m, X, tabela, cel, k); n = len(MC)
    win8 = sum(1 for (st, _), _ in MC if 1 <= st <= 8) / n; win3 = sum(1 for (st, _), _ in MC if 1 <= st <= min(k + 2, 8)) / n
    lost = sum(1 for (st, _), _ in MC if st == 9) / n
    koszty = sorted(c for _, c in MC); wiersze = sorted(rw for (st, rw), _ in MC if rw)
    # nakładanie z modelami w MOJE (ta sama tabela i cel): ile zakładów tego modelu wypadało na tych samych wierszach
    A = {e[0] for e in ev}; nakl = []
    for app2, cel2, id2, m2 in moje_modele(stan, tabela):
        if cel2 != cel or (app2 == app and json.dumps(m2) == json.dumps(m[:NF[app]])):
            continue
        ev2, res2 = zaklady(m2, X, tabela, cel)
        B = {e[0] for e in ev2}; wsp = len(A & B) / len(A) if A else 0
        teraz = res2[0] == 'PEND' and r.get('zaklad', '').startswith('zakład ustawiony') and f'Nr {res2[2] + 1}' in r.get('zaklad', '')
        nakl.append((wsp, f'{app2}{tabela[1:]} {id2}', teraz))
    nakl.sort(reverse=True)
    naz = f'{app}{tabela[1:]} {cel} P{nr}'
    hist_ok = r8 >= 20 and w8 / r8 >= 0.95; max_n = nakl[0][0] if nakl else 0
    glowne = hist_ok and (w3 / r8 if r8 else 0) >= q3 and max_n < 0.3
    # skala 9 pkt z SZUKAJ (cały model) — czynnik, nie wyrok (prośba użytkownika): waży wg sytuacji. Na k1–k2 seria ≈ cały model, więc skala
    # liczy się w pełni; od k3 liczy się seria od obecnego kroku — „mocna” = 100% (≥ 30), obie połowy ≥ 95%, wygranych dopiero na k8 ≤ 1,5 × zwykle
    P9 = pkt9(app, tabela, ev, len(X)); s9 = P9['score'] if P9 else None
    bank = any(isinstance(b, dict) and (b.get('t'), b.get('a'), b.get('tg'), str(b.get('id', '')).split()[0]) == (tabela, app, cel, f'P{nr}') for b in jl(stan.get('storage', {}).get('moje_v1_bank', '[]'), []))
    styk = sum(1 for _, w, krok in ev if w and krok == 8) if k <= 8 else 0
    styk_zw = (1 - p) ** (8 - k) * p / (1 - (1 - p) ** (9 - k)) if k <= 8 else 1   # zwykły udział wygranych na k8 wśród wygranych od kroku k
    pol_ok = all(b and a_ / b >= 0.95 for a_, b in r['polowy'])
    mocna = r8 >= 30 and w8 == r8 and pol_ok and styk <= 1.5 * styk_zw * w8
    if k > 8:
        werdykt = 'NIE GRAĆ'
    elif glowne:
        werdykt = 'GRAĆ' if s9 is None or s9 >= 7 or (s9 >= 5 and (k >= 3 or mocna)) or (k >= 3 and mocna) else 'OBSERWUJ'
    elif r8 >= 10 and w8 / r8 >= 0.85:
        werdykt = 'OBSERWUJ'
    else:
        werdykt = 'NIE GRAĆ'
    if s9 is None:
        waga = 'skala 9 pkt: za mało zakładów (< 20) — bez niej'
    elif s9 >= 7:
        waga = f'skala 9 pkt {s9}/9 — zgodna z historią'
    else:
        brak = ', '.join(x for x, v in P9['pts'].items() if v < PKT9_MAX.get(x, v))
        na_k8 = f'dopiero na k8 wygrał {styk} z {w8} ({styk / w8:.0%}, zwykle ok. {styk_zw:.0%})' if w8 else ''
        waga = f'skala 9 pkt {s9}/9 (brak: {brak}) — '
        if not glowne:
            waga += 'Twoje kryterium i tak niespełnione'
        elif werdykt == 'GRAĆ':
            waga += f'mimo to GRAĆ: na k{k} liczy się seria od tego kroku — {pct(w8, r8)}' + (f', {na_k8}' if na_k8 else '')
        elif k < 3:
            waga += f'na k{k} seria to prawie cały model, więc skala waży w pełni → OBSERWUJ'
        else:
            slabe = [x for x, z in ((f'od k{k} tylko {r8} przypadków (< 30)', r8 < 30), (f'od k{k} {pct(w8, r8)}, nie 100%', w8 < r8),
                                    ('jedna z połów historii < 95%', not pol_ok), (na_k8 + ' — słabość skali widać też w tej serii', styk > 1.5 * styk_zw * w8)) if z]
            waga += 'seria od tego kroku jej nie przeważa: ' + '; '.join(slabe) + ' → OBSERWUJ'
    # sposób gry (prośba użytkownika): prosta progresja (TERAZ / LOST) czy BANK +3 / +5 — liczone jak w MOJE
    Mc = [krok if w_ else 99 for _, w_, krok in ev if w_ or krok == 8]
    BS = [bank_stan(Mc, k - 1, 2 if res[0] == 'PEND' else 0, w_) for w_ in (3, 5)] if k <= 8 and Mc else []
    gra, sg = sposob_gry(k, r['stawka'], r.get('zaklad', ''), w8, r8, bool(r['po_lost_teraz']), s9, {3: P9 and P9['b3'], 5: P9 and P9['b5']}, BS, Mc) if BS else (None, [])
    if getattr(a, 'werdykt', None):   # wyważenie Claude w okolicznościach modelu (powód w „Czym się kierowałem”)
        waga += f' · werdykt Claude: {a.werdykt} (zamiast {werdykt}) — {a.powod or "bez powodu"}'; werdykt = a.werdykt
    # gry po LOST (prośba użytkownika): ile gier tuż po LOST-cie i jak się skończyły; po WIN po LOST-cie model wraca do puli (TERAZ / BANK)
    cz = [(krok if w_ else 9, bp + 1) for bp, w_, krok in ev if w_ or krok == 8]   # zamknięte cykle: (krok WIN albo 9 = LOST, Nr)
    po = [(cz[i - 1][1], cz[i]) for i in range(1, len(cz)) if cz[i - 1][0] == 9]   # gra tuż po LOST-cie: (Nr LOST-u, wynik)
    gpl = []
    if app == 'L' or r['po_lost_teraz']:
        wk = sorted(x[1][0] for x in po if x[1][0] <= 8)
        gpl = [f'LOST-ów w historii: {len(r["lost_nr"])} · gier tuż po LOST-cie (zakończonych): {len(po)} — WIN {len(wk)}'
               + (f' (' + ', '.join(f'k{q} ×{wk.count(q)}' for q in sorted(set(wk))) + ')' if wk else '') + f', LOST od razu po LOST-cie {len(po) - len(wk)}',
               'ostatnie: ' + ' · '.join(f'LOST Nr {l} → ' + (f'W{x[0]} Nr {x[1]}' if x[0] <= 8 else f'LOST Nr {x[1]}') for l, x in po[-4:]) if po else 'ostatnie: —']
        if r['po_lost_teraz']:
            gpl.append(f'teraz: gra tuż po LOST-cie z Nr {r["lost_nr"][-1]} — k{k} {r["stawka"]} zł · {r.get("zaklad", "")}')
        elif po and cz[-1][0] <= 8 and len(cz) >= 2 and cz[-2][0] == 9:
            gpl.append(f'teraz: po LOST-cie z Nr {cz[-2][1]} była już wygrana W{cz[-1][0]} na Nr {cz[-1][1]} — model wrócił do puli (TERAZ / BANK)')
        else:
            gpl.append(f'teraz: ostatni cykl to WIN, nie LOST' + (f' (ostatni LOST Nr {r["lost_nr"][-1]})' if r['lost_nr'] else ''))
        if app == 'L':
            gpl.append('uczciwie: test appki SZUKAJ LOST T60 (wybór na 65% kodów, sprawdzenie na 35%) — LOST od razu po LOST-cie w 5,4% cykli, tyle co zwykły LOST')
    sek = [
        ('Stan teraz', [f'k{k} {r["stawka"]} zł · {r.get("zaklad", "")}', f'cykli {r["cykle"]}, WIN {r["win"]}, LOST {len(r["lost_nr"])}' + (f' (ost. Nr {r["lost_nr"][-1]})' if r['lost_nr'] else ''),
                        f'ostatnie cykle: {" ".join(r["ost10"][-6:])}' + (' · teraz po LOST-cie' if r['po_lost_teraz'] else '')]),
        ('Historia (Twoje kryterium)', [f'wygrana k{k}→k8: {pct(w8, r8)}', f'w 3 krokach (k{r["okno"][0]}–k{r["okno"][1]}): {pct(w3, r8)}',
                                       f'połowy historii: {pct(*r["polowy"][0])} · {pct(*r["polowy"][1])}']),
        ('Uczciwa szansa', [f'zwykła częstość celu {cel}: {p:.1%} (ostatnie 500 kodów {p500:.1%})',
                            f'szansa do k8 ≈ {s8:.0%}, w 3 krokach ≈ {s3:.0%} — trafialność zakładu modelu {hh}/{bh} ({hh / bh:.1%}) ściągnięta do zwykłej (n0 = {n0:g})',
                            f'taki wynik historii przypadkiem: ok. 1 na {1 / tail:,.0f} modeli — pula SZUKAJ to miliony sprawdzonych układów'.replace(',', ' ') if tail > 0 else 'taki wynik przypadkiem: bardzo rzadko',
                            'sprawdzenie (kalibracja): modele z historią 100% trafiały potem tak jak zwykła częstość (× ' + str(next((g['wzgledem_zwyklej'] for g in (K.get('SZUKAJ') or {}).get('grupy', []) if g['historia'] == '100%'), '?')) + ')']),
        ('Symulacja (2000 losowań przyszłych kodów)', [f'wygrana do k8: {win8:.0%}, w 3 krokach: {win3:.0%}, LOST: {lost:.0%}',
                                                       f'koszt do rozstrzygnięcia: mediana {koszty[n // 2]} zł, w 90% przypadków ≤ {koszty[int(n * 0.9)]} zł' + (f', najwyżej {koszty[-1]} zł' if koszty else ''),
                                                       f'czas: mediana {wiersze[len(wiersze) // 2]} wierszy, w 90% ≤ {wiersze[int(len(wiersze) * 0.9)]} wierszy' if wiersze else 'czas: —']),
        *([('Sposób gry: prosta progresja czy BANK', sg)] if sg else []),
        *([('Gry po LOST', gpl)] if gpl else []),
        ('Nakładanie z MOJE', [f'{x[1]}: {x[0]:.0%} zakładów na tych samych wierszach' + (' · ten sam najbliższy Nr!' if x[2] else '') for x in nakl[:3]] or ['brak modeli w MOJE na tym celu']),
        ('Skala 9 pkt (jak w SZUKAJ — cały model)', [f'{s9}/9 → w SZUKAJ {P9["v"]} (GRAĆ od 7, OBSERWUJ 5–6)',
                                                     'punkty: ' + ', '.join(f'{x} {v}/{PKT9_MAX.get(x, v)}' for x, v in P9['pts'].items()),
                                                     f'losowanie zakładów (5000×): mediana {P9["bootMed"]:.0f} zł, strata w {P9["bootP"]:.0%} losowań · LOST przy K7: {P9["k7"]} · okresów na plus {P9["okresy"]}/5',
                                                     f'jako BANK (osobna skala w SZUKAJ): +3 {P9["b3"]}/9 · +5 {P9["b5"]}/9' + (' — model jest w BANK' if bank else '')] + spr9(K)
                                                    if P9 else ['za mało zakładów (< 20)']),
        ('Czym się kierowałem', [f'historia do k8 {"≥" if hist_ok else "<"} 95% przy ≥ 20 przypadkach' + (f', w 3 krokach {"≥" if r8 and w3 / r8 >= q3 else "<"} zwykłej szansy ({q3:.0%})'),
                                 'nakładanie z MOJE ' + (f'{max_n:.0%}' if nakl else 'brak') + (' (≥ 30% = podwójna stawka)' if max_n >= 0.3 else ''), waga,
                                 'uczciwie: historia nie przewiduje przyszłości (kalibracja) — szansa realna ≈ jak każdego modelu na tym kroku']),
    ]
    krotko = f'{naz}: k{k} {r["stawka"]} zł · historia do k8 {pct(w8, r8)} · w 3 krokach {pct(w3, r8)} · uczciwie ≈ {s8:.0%} · LOST w symulacji {lost:.0%}' + (f' · 9 pkt {s9}/9' if P9 else '') \
        + (f' · gra: {"BANK +" + str(gra["bank"]) if gra["zalecana"] == "BANK" else gra["zalecana"]}' if gra else '')
    wpis = {'id': f'{app}|{tabela}|{cel}|P{nr}', 'gdzie': 'MOJE', 'tabela': tabela, 'app': app, 'cel': cel, 'model': f'P{nr}', 'm': m[:NF[app]],
            'nazwa': naz, 'krok': k, 'stawka': r['stawka'], 'zaklad': r.get('zaklad', ''), 'werdykt': werdykt, 'krotko': krotko,
            'gra': gra, 'po_lost': bool(r['po_lost_teraz']), 'liczby': {'w8': w8, 'r8': r8, 'w3': w3, 'szansa8': round(s8, 3), 'szansa3': round(s3, 3), 'mc_win8': round(win8, 3), 'mc_lost': round(lost, 3), 'nakladanie': round(max_n, 3), 'pkt9': s9}}
    return wpis, sek


def ocena_zeszyt(a, stan, K):
    t = a.tabela; w = sorted(int(x) for x in a.nr.replace('·', ',').split(','))
    if t == 't50':
        md = {'w': w, 'poz': a.poz, 'czekaj': a.czekaj, 'war': 'boki' if a.bok else '', 'limit': a.limit or 9}; grupa = 'ZESZYT T50'
    else:
        md = {'w': w, 'cel': a.cel or 'x1x', 'czekaj': a.czekaj, 'limit': a.limit or 9}; grupa = 'ZESZYT T60'
    f = os.path.join(tempfile.gettempdir(), 'ocena_model.json'); json.dump({grupa: [md]}, open(f, 'w'))
    out = subprocess.run(['node', os.path.join(TU, 'zeszyt.js'), f, a.stan, a.stan], capture_output=True, text=True, env={**os.environ, 'JSON_OUT': '1'})
    d = json.loads(out.stdout.strip().splitlines()[-1]); s = d['s']; L = d['Lim']; k = d['k'] if d['gra'] else 1; p = d['p']
    reach = [x for x in s if x >= k]; w8 = sum(1 for x in reach if x <= L); r8 = len(reach); w3 = sum(1 for x in reach if x <= min(k + 2, L))
    h1, h2 = s[:len(s) // 2], s[len(s) // 2:]
    pol = [pct(sum(1 for x in hh if k <= x <= L), sum(1 for x in hh if x >= k)) for hh in (h1, h2)]
    hh, bh = len(s), sum(s); n0 = (K.get('ZESZYT') or {}).get('n0', 3000); hz = (hh + n0 * p) / (bh + n0)
    s8, s3 = 1 - (1 - hz) ** max(0, L - k + 1), 1 - (1 - hz) ** max(0, min(3, L - k + 1)); q = 1 - (1 - p) ** max(0, L - k + 1); q3 = 1 - (1 - p) ** max(0, min(3, L - k + 1))
    tail = ogon(w8, r8, q); plan = d['planNr']; koszt = sum(x['stawka'] for x in plan)
    # nakładanie: najbliższe wiersze planu a najbliższe zakłady modeli z MOJE (ta sama tabela)
    X = S.kody(a.stan, t); kolizje = []
    nr_planu = {x['nr'] for x in plan[:3]}
    for app2, cel2, id2, m2 in moje_modele(stan, t):
        r2 = S.analiza(m2, X, t, cel2)
        z = r2.get('zaklad', '')
        if z.startswith('zakład ustawiony'):
            nr2 = int(z.split('Nr ')[1].split()[0].replace('\xa0', '')) if 'Nr ' in z else 0
            if nr2 in nr_planu:
                kolizje.append(f'{app2}{t[1:]} {cel2} {id2}: zakład na Nr {nr2} — ten sam wiersz co krok ZESZYTU')
    naz = d['nazwa']; hist_ok = r8 >= 20 and w8 / r8 >= 0.95
    werdykt = 'NIE GRAĆ' if k > L else 'GRAĆ' if hist_ok and (w3 / r8 if r8 else 0) >= q3 and not kolizje else 'OBSERWUJ' if r8 >= 10 and w8 / r8 >= 0.85 else 'NIE GRAĆ'
    sek = [
        ('Stan teraz', [d['teraz'], f'gier {d["gier"]}, LOST {d["lost"]}' + (f' (Nr {", ".join(map(str, d["lostNr"]))})' if d['lostNr'] else ''), f'ostatnie gry: {" ".join(d["ost10"][-6:])}']),
        ('Historia (Twoje kryterium)', [f'wygrana k{k}→k{L}: {pct(w8, r8)}', f'w 3 krokach (k{k}–k{min(k + 2, L)}): {pct(w3, r8)}', f'połowy historii: {pol[0]} · {pol[1]}']),
        ('Uczciwa szansa', [f'zwykła częstość celu: {p:.1%}', f'szansa do k{L} ≈ {s8:.0%}, w 3 krokach ≈ {s3:.0%} — trafialność wiersza {hh}/{bh} ({hh / bh:.1%}) ściągnięta do zwykłej (n0 = {n0:g})',
                            f'taki wynik przypadkiem: ok. 1 na {1 / tail:,.0f} układów (w ZESZYCIE ok. {ILE_UKLADOW[t]:,} układów)'.replace(',', ' ') if tail > 0 else 'taki wynik przypadkiem: bardzo rzadko',
                            'sprawdzenie (kalibracja): układy z historią 100% trafiały potem jak zwykła częstość (× ' + str(next((g['wzgledem_zwyklej'] for g in (K.get('ZESZYT') or {}).get('grupy', []) if g['historia'] == '100%'), '?')) + ')']),
        ('Plan i koszt (zamiast losowania — każdy krok to jeden wiersz)', [', '.join(f'k{x["k"]} Nr {x["nr"]}' for x in plan[:4]) + (f' … k{plan[-1]["k"]} Nr {plan[-1]["nr"]}' if len(plan) > 4 else ''),
                                                                         f'koszt do limitu {koszt} zł; ostatni krok najpóźniej na Nr {plan[-1]["nr"]} (za {plan[-1]["nr"] - d["nKodow"]} wierszy)' if plan else 'plan: czeka na start',
                                                                         f'LOST (pudło na wszystkich krokach do k{L}): ≈ {(1 - hz) ** max(0, L - k + 1):.0%}']),
        ('Nakładanie z MOJE', kolizje or ['najbliższe 3 wiersze planu nie pokrywają się z zakładami modeli w MOJE']),
        ('Czym się kierowałem', [f'historia do k{L} {"≥" if hist_ok else "<"} 95% przy ≥ 20 przypadkach' + (f', w 3 krokach {"≥" if r8 and w3 / r8 >= q3 else "<"} zwykłej szansy ({q3:.0%})'),
                                 'kolizje z MOJE: ' + ('są' if kolizje else 'brak'), 'uczciwie: historia nie przewiduje przyszłości (kalibracja) — szansa realna ≈ jak każdego układu na tym kroku']),
    ]
    krotko = f'{naz}: {d["teraz"].split(" — ")[0]} · historia do k{L} {pct(w8, r8)} · w 3 krokach {pct(w3, r8)} · uczciwie ≈ {s8:.0%}'
    idw = '.'.join(map(str, w))
    wpis = {'id': zid(t, md), 'gdzie': 'ZESZYT', 'tabela': t, 'w': w,
            **({'poz': md['poz'], 'czekaj': md['czekaj'], 'war': md['war'], 'limit': md['limit']} if t == 't50' else {'cel': CEL60[md['cel']], 'cz': md['czekaj'], 'limit': md['limit']}),
            'nazwa': f'{grupa} {naz}', 'krok': k, 'stawka': plan[0]['stawka'] if plan else 8, 'zaklad': d['teraz'], 'werdykt': werdykt, 'krotko': krotko,
            'liczby': {'w8': w8, 'r8': r8, 'w3': w3, 'szansa8': round(s8, 3), 'szansa3': round(s3, 3), 'koszt': koszt}}
    return wpis, sek


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('app'); ap.add_argument('tabela', nargs='?'); ap.add_argument('cel_lub_wiersze', nargs='?'); ap.add_argument('nr', nargs='?')
    ap.add_argument('--stan', default=os.path.join(S.katalog(), 'kody', 'stan.json')); ap.add_argument('--kody', default=os.path.join(S.katalog(), 'kody'))
    ap.add_argument('--limit', type=int); ap.add_argument('--poz', type=int, default=1); ap.add_argument('--czekaj', type=int, default=1)
    ap.add_argument('--bok', action='store_true'); ap.add_argument('--cel'); ap.add_argument('--zapisz', action='store_true')
    ap.add_argument('--rodzaj', choices=['propozycja', 'moj']); ap.add_argument('--dni', type=int, default=14)
    ap.add_argument('--werdykt', choices=['GRAĆ', 'OBSERWUJ', 'NIE GRAĆ']); ap.add_argument('--powod')   # SZUKAJ: werdykt Claude w okolicznościach modelu
    a = ap.parse_args(); stan = json.load(open(a.stan)); K = kalibracja()
    po = os.path.join(a.kody, 'oceny.json'); dec = jl(stan.get('storage', {}).get('moje_v1_ocdec', '{}'), {})
    if a.app in ('lista', 'wyczysc'):
        d = jl(open(po).read(), {}) if os.path.exists(po) else {}; L = d.get('oceny', [])
        if a.app == 'lista':
            print(f"oceny.json: {len(L)} · decyzje z telefonu (stan.json {stan.get('zapisano', '?')})")
            for o in L:
                print(f"  {o['data'][:16]} · {o.get('rodzaj', 'propozycja'):10}{' 🔎' if o.get('auto') else ''} · {o['nazwa']} · {o['werdykt']} · {stan_oceny(o, stan, dec)[2]}")
            return
        # sprzątanie (start sesji): ocena zostaje, dopóki model jest w telefonie (znaczek 🔍 przy modelu, `nowe` go nie ocenia drugi raz)
        # i dopóki propozycja czeka; wypada: model poza telefonem z decyzją starszą niż --dni, Twój model, którego już nie ma (bez decyzji)
        gr = datetime.now().timestamp() * 1000 - a.dni * 86400000; L2, U = [], []
        for o in L:
            z, w, op = stan_oceny(o, stan, dec)
            (U if not w and (z['t'] < gr if z else o.get('rodzaj', 'propozycja') == 'moj') else L2).append((o, op))
        for o, op in U:
            print(f"  − {o['nazwa']} · {o['werdykt']} · {op}")
        d['oceny'] = [o for o, _ in L2]
        if U:
            json.dump(d, open(po, 'w'), ensure_ascii=False, indent=1)
        print(f'oceny.json: {len(L)} → {len(L2)} (usunięto {len(U)}: modeli nie ma w telefonie — decyzja starsza niż {a.dni} dni albo usunięty poza OCENAMI)'
              + ('' if U else ' — bez zmian, nic do zapisania')); return
    if a.app == 'nieaktualne':
        # prośba użytkownika: model po LOST-cie i model SZUKAJ LOST — ocena nieaktualna, gdy zmienił się stan „po LOST-cie” (po WIN model wraca
        # do puli: TERAZ / BANK; nowy LOST: LOST / BANK); takie oceny liczę od nowa (--zapisz), żeby telefon nie podpowiadał LOST bez LOST-u
        L = (jl(open(po).read(), {}) if os.path.exists(po) else {}).get('oceny', []); N = []
        for o in L:
            g = o.get('gra') or {}
            if o['gdzie'] != 'MOJE' or o.get('app') not in NF or not (o['app'] == 'L' or g.get('po_lost')) or o.get('auto'):   # auto: „Wyszukaj najlepsze” (najlepsze.py)
                continue
            z, w, _ = stan_oceny(o, stan, dec)
            if z and not w:   # decyzja zapadła, modelu nie ma w telefonie — sprząta `wyczysc`
                continue
            bylo = o.get('po_lost', g.get('po_lost') if 'po_lost' in g else any('teraz po LOST-cie' in x for sk in o.get('sekcje', []) for x in sk['wiersze']))
            X = S.kody(a.stan, o['tabela']); teraz = bool(S.analiza(o['m'], X, o['tabela'], o['cel'])['po_lost_teraz'])
            if bool(bylo) != teraz:
                N.append(o); print(f"  {o['nazwa']} · {o['werdykt']} · ocena: {'po LOST-cie' if bylo else 'nie po LOST-cie'} → teraz: {'po LOST-cie' if teraz else 'nie po LOST-cie'}")
        print(f'nieaktualne oceny (stan po LOST-cie się zmienił): {len(N)}')
        if a.zapisz and N:
            W = []
            for o in N:
                b = argparse.Namespace(**{**vars(a), 'app': o['app'], 'tabela': o['tabela'], 'cel_lub_wiersze': o['cel'], 'nr': o['model'][1:], 'cel': None, 'm': o['m']})
                W.append(ocen(b, stan, K, cicho=True)); print(f"  ✓ {W[-1]['nazwa']} — {W[-1]['werdykt']} · {W[-1]['krotko'].split(': ', 1)[-1]}")
            zapisz(po, W)
        return
    if a.app == 'nowe':
        ocenione = {o['id'] for o in (jl(open(po).read(), {}) if os.path.exists(po) else {}).get('oceny', [])}
        T = modele_telefonu(stan); N = [x for x in T if x[0] not in ocenione]
        print(f'modele w telefonie: {len(T)} · ocenione już: {len(T) - len(N)} · do oceny: {len(N)}')
        for _, naz, _ in N:
            print(f'  {naz}')
        if a.zapisz and N:
            W = []
            for _, naz, kw in N:
                b = argparse.Namespace(**{**vars(a), 'nr': None, 'cel': None, 'limit': None, 'poz': 1, 'czekaj': 1, 'bok': False, 'm': None, **kw})
                W.append(ocen(b, stan, K, cicho=True)); print(f"  ✓ {W[-1]['nazwa']} — {W[-1]['werdykt']} · {W[-1]['krotko'].split(': ', 1)[-1]}")
            zapisz(po, W)
        return
    wpis = ocen(a, stan, K)
    if a.zapisz:
        zapisz(po, [wpis])


def ocen(a, stan, K, cicho=False):
    if a.app.lower() == 'zeszyt':
        a.nr = a.cel_lub_wiersze; wpis, sek = ocena_zeszyt(a, stan, K)
    else:
        a.cel = a.cel_lub_wiersze; wpis, sek = ocena_szukaj(a, stan, K)
    wpis['rodzaj'] = a.rodzaj or ('moj' if w_telefonie(wpis, stan) else 'propozycja')
    wpis['data'] = datetime.now().astimezone().isoformat(timespec='minutes'); wpis['kody_do'] = {'t50': stan['t50']['n'], 't60': stan['t60']['n']}
    wpis['sekcje'] = [{'tytul': t, 'wiersze': w} for t, w in sek]
    if not cicho:
        print(f"\n{wpis['nazwa']} — {wpis['werdykt']} · {'Twój model (Zostaw / Usuń z MOJE)' if wpis['rodzaj'] == 'moj' else 'propozycja (Dodaj / Usuń analizę)'} (kody do Nr T50 {wpis['kody_do']['t50']} / T60 {wpis['kody_do']['t60']})")
        for t, w in sek:
            print(f'  {t}:'); [print(f'    {x}') for x in w]
    return wpis


def zapisz(p, W):
    """oceny → oceny.json (ta sama ocena modelu podmieniona — w telefonie znowu czeka na decyzję)"""
    d = jl(open(p).read(), {}) if os.path.exists(p) else {}; ids = {w['id'] for w in W}
    L = [x for x in d.get('oceny', []) if x.get('id') not in ids] + W
    d.update({'opis': 'Oceny modeli od Claude (ocena.py) — MOJE → OCENY.', 'zapisano': W[-1]['data'], 'oceny': L[-200:]})   # inne pola (najlepsze) zostają
    json.dump(d, open(p, 'w'), ensure_ascii=False, indent=1)
    print(f'\nzapisano {p} ({len(L)} ocen) — teraz commit i push do repo z kodami')


if __name__ == '__main__':
    main()
