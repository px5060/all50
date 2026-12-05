"""OPIEKUN — jeden krótki przegląd telefonu (stan.json z MOJE), żeby nie przeglądać wszystkich zakładek (prośba użytkownika, 05.12):
co grać na najbliższych wierszach — MOJE (S / S+ / L / RAZEM), BANK +3 / +5, ZESZYT T50 / T60 — zebrane po Nr meczu (ile modeli
i ile zł na jednym meczu), zakłady warunkowe, duże kroki (k7+), LOST w toku, poprawki kodów, oceny do zrobienia, pule do odświeżenia.
Liczy silnikami aplikacji (szukaj.py, zeszyt.js); krok i Nr zakładu MOJE bierze z telefonu (pole `modele`), gdy telefon go podaje.
Niczego nie zapisuje. Agent (analiza/OPIEKUN.md) uruchamia go po sprzątaniu i ocenie nowych modeli.
Użycie: python3 opiekun.py [--stan ../px5060/kody/stan.json] [--wiersze 10] [--kody ../px5060/kody]"""
import argparse, json, os, re, subprocess, sys, tempfile
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import szukaj as S
import ocena as O
import moje_stan as MS

TU = os.path.dirname(os.path.abspath(__file__))
ST = S.ST


def zl(k):
    """stawka kroku: K8 8 · 8 · 16 … 512 zł, dalej (BANK, ZESZYT k9+) × 2"""
    return ST[k - 1] if k <= 8 else 512 * 2 ** (k - 8)


def silnik(m, X, tabela, cel):
    """krok teraz, zakład ustawiony (Nr) albo warunkowy (Nr, jeśli …) na 1–2 najbliższych kodach, cykle do banku"""
    app_m = m
    r = S.analiza(app_m, X, tabela, cel, mc=0)
    ev = []; res = S.run(app_m, X, S.TPOS[cel], S.ALPH[tabela], ev=ev)
    Mc = [k if w else 99 for _, w, k in ev if w or k == 8]
    return r, res[0] == 'PEND', Mc


def banki(Mc, k, pend):
    """BANK +3 / +5 jak MOJE (ocena.bank_stan): krok i stawka banku, gdy okno banku trwa (zakład modelu jest zakładem banku)"""
    out = []
    for w in (3, 5):
        b = O.bank_stan(Mc, k - 1, 2 if pend else 0, w) if Mc and k <= 8 else None
        if b and b['okno']:
            out.append(f"+{w} k{b['nxt']} {b['stawka']} zł")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stan', default=os.path.join(S.katalog(), 'kody', 'stan.json'))
    ap.add_argument('--kody', default=os.path.join(S.katalog(), 'kody'))
    ap.add_argument('--wiersze', type=int, default=10, help='ile najbliższych wierszy (Nr) pokazać')
    a = ap.parse_args()
    d = json.load(open(a.stan)); St = d.get('storage', {})
    N = {t: d[t]['n'] for t in ('t50', 't60')}; X = {t: S.kody(a.stan, t) for t in ('t50', 't60')}
    H = a.wiersze
    zap = d.get('zapisano', '')
    try:
        ile = (datetime.now(timezone.utc) - datetime.fromisoformat(zap.replace('Z', '+00:00'))).total_seconds() / 3600
        kiedy = datetime.fromisoformat(zap.replace('Z', '+00:00')).astimezone(ZoneInfo('Europe/Warsaw')).strftime('%d.%m %H:%M') + (f' ({ile:.0f} h temu)' if ile >= 1 else '')
    except Exception:
        kiedy = zap or '?'
    print(f"OPIEKUN · T50 Nr {N['t50']} · T60 Nr {N['t60']} · zapis z telefonu {kiedy}")

    gra = {'t50': {}, 't60': {}}      # Nr → [(opis, zł)]
    war = {'t50': [], 't60': []}      # zakłady warunkowe
    duze, lost_toku, czeka_bank = [], [], []

    def dodaj(t, nr, opis, kwota):
        if nr and N[t] < nr <= N[t] + H:
            gra[t].setdefault(nr, []).append((opis, kwota))
            return True
        return False

    # --- MOJE: listy S / S+ / L, RAZEM (z telefonu: krok, faza, Nr zakładu), BANK
    po = os.path.join(a.kody, 'oceny.json')
    oc = O.jl(open(po).read(), {}).get('oceny', []) if os.path.exists(po) else []
    WER = {o['id']: o['werdykt'] for o in oc}
    ZN = {'GRAĆ': '', 'OBSERWUJ': ' 🔍OBSERWUJ', 'NIE GRAĆ': ' 🔍NIE GRAĆ'}
    nie_grac = []

    def wer(oid, opis):
        w = WER.get(oid)
        if w == 'NIE GRAĆ':
            nie_grac.append(opis)
        return ZN.get(w, '') if w else ' 🔍brak oceny'

    w_moje = set()
    for m in d.get('modele', []):
        t, app, cel, naz = m.get('tabela'), m.get('app'), m.get('cel'), m.get('nazwa')
        k = m.get('krok') or 1; nr = m.get('zaklad_nr')
        mm = m.get('m') if isinstance(m.get('m'), list) and app in O.NF else None
        if mm:
            w_moje.add((t, app, cel, json.dumps(mm[:O.NF[app]])))
        bk = []
        r = None
        if mm:
            r, pend, Mc = silnik(mm[:O.NF[app]], X[t], t, cel)
            if m.get('bank'):
                bk = banki(Mc, k, pend or bool(nr))
        if m.get('bank'):
            opis = f"🏦 {naz} (model k{k}): BANK " + (' / '.join(bk) if bk else '— okno banku przegrane, czeka na nowy cykl')
            kwota = 0
        else:
            opis, kwota = f"{naz}: k{k} {zl(k)} zł", zl(k)
        if mm and re.match(r'^P\d+$', str(m.get('id'))):
            opis += wer(f"{app}|{t}|{cel}|{m['id']}", f"{naz}: k{k}")
        if nr:
            dodaj(t, nr, opis, kwota)
        elif r and 'jeśli' in r.get('zaklad', ''):
            nrs = [int(x) for x in re.findall(r'Nr (\d+), jeśli', r['zaklad'])]
            if any(N[t] < x <= N[t] + H for x in nrs):
                war[t].append(f"{opis} · {r['zaklad']}")
        if k >= 7 and not m.get('bank'):
            duze.append(f"{naz}: k{k} {zl(k)} zł{' (po LOST)' if m.get('lost') else ''}")
        if bk and any(int(re.search(r'k(\d+)', b).group(1)) >= 9 for b in bk):
            duze.append(f"🏦 {naz}: BANK {' / '.join(bk)}")
    # BANK — modele tylko w BANK (nie ma ich na listach MOJE)
    for b in O.jl(St.get('moje_v1_bank', '[]'), []):
        if not isinstance(b, dict) or b.get('a') not in O.NF or not isinstance(b.get('m'), list):
            continue
        t, app, cel, mm = b['t'], b['a'], b['tg'], b['m'][:O.NF[b['a']]]
        if (t, app, cel, json.dumps(mm)) in w_moje:
            continue
        r, pend, Mc = silnik(mm, X[t], t, cel)
        k = r['k']; bk = banki(Mc, k, pend)
        naz = f"🏦 {app}{t[1:]}·{cel}·{b.get('id')} (model k{k}): BANK "
        if not bk:
            czeka_bank.append(f"{app}{t[1:]} {b.get('id')}")
            continue
        opis = naz + ' / '.join(bk) + (wer(f"{app}|{t}|{cel}|{b.get('id')}", f"{app}{t[1:]} {b.get('id')} (BANK)") if re.match(r'^P\d+$', str(b.get('id'))) else '')
        m_nr = re.search(r'zakład ustawiony: Nr (\d+)', r.get('zaklad', ''))
        if m_nr:
            dodaj(t, int(m_nr.group(1)), opis, 0)
        elif 'jeśli' in r.get('zaklad', ''):
            nrs = [int(x) for x in re.findall(r'Nr (\d+), jeśli', r['zaklad'])]
            if any(N[t] < x <= N[t] + H for x in nrs):
                war[t].append(f"{opis} · {r['zaklad']}")
        if any(int(re.search(r'k(\d+)', x).group(1)) >= 9 for x in bk):
            duze.append(f"{opis}")

    # --- ZESZYT T50 / T60 (silniki ZESZYTU, jak w aplikacji)
    with tempfile.TemporaryDirectory() as tmp:
        mz = os.path.join(tmp, 'modele.json')
        subprocess.run([sys.executable, os.path.join(TU, 'moje_stan.py'), a.stan, '--modele-json', mz], capture_output=True, check=True)
        out = subprocess.run(['node', os.path.join(TU, 'zeszyt.js'), mz, a.stan, a.stan], capture_output=True, text=True,
                             env={**os.environ, 'JSON_OUT': '1', 'PX5060': S.katalog()}).stdout
    surowe = {'ZESZYT T50': O.jl(St.get('zeszyt_v1_modele', '[]'), []), 'ZESZYT T60': O.jl(St.get('zeszyt_v1_modele60', '[]'), [])}
    poz = {'ZESZYT T50': 0, 'ZESZYT T60': 0}
    for line in out.splitlines():
        z = json.loads(line); t = 't50' if z['grupa'] == 'ZESZYT T50' else 't60'
        naz = f"Z{t[1:]} {z['nazwa']}"
        zr = surowe[z['grupa']][poz[z['grupa']]] if poz[z['grupa']] < len(surowe[z['grupa']]) else {}; poz[z['grupa']] += 1
        try:   # id oceny jak w ocena.py (modele_telefonu / zid) — ta sama kolejność co listy ZESZYTU w telefonie
            md = ({'w': sorted(zr['w']), 'poz': zr.get('poz', 1), 'czekaj': zr.get('czekaj', 1), 'war': zr.get('war') or '', 'limit': zr.get('limit', 9)} if t == 't50'
                  else {'w': sorted(zr['w']), 'cel': O.CELN.get(','.join(zr.get('cel') or [])), 'czekaj': zr.get('cz', 1), 'limit': zr.get('limit', 9)})
            zid = O.zid(t, md)
        except Exception:
            zid = None
        if z['teraz'].startswith('LOST w toku'):
            lost_toku.append(f"{naz} ({re.sub(r'^LOST w toku \((.*?)\).*', r'\1', z['teraz'])})")
            continue
        if not z['planNr']:
            continue
        p0 = z['planNr'][0]
        if z['gra']:
            dodaj(t, p0['nr'], f"{naz}: k{p0['k']} {p0['stawka']} zł" + (wer(zid, f"{naz}: k{p0['k']}") if zid else ''), p0['stawka'])
            if p0['k'] >= 7 or p0['k'] >= z['Lim'] - 1:
                duze.append(f"{naz}: k{p0['k']} {p0['stawka']} zł (limit k{z['Lim']}, Nr {p0['nr']})")
        elif N[t] < p0['nr'] <= N[t] + H:
            war[t].append(f"{naz}: k1 8 zł · Nr {p0['nr']}, jeśli na Nr {', '.join(map(str, z['warunek']))} nie będzie trafienia")

    # --- wydruk
    suma, ile = 0, 0
    print(f"\n🟧 ZAGRAJ — najbliższe {H} wierszy")
    for t in ('t50', 't60'):
        if not gra[t]:
            print(f"  {t.upper()}: nic na Nr {N[t] + 1}–{N[t] + H}")
            continue
        print(f"  {t.upper()}")
        for nr in sorted(gra[t]):
            L = gra[t][nr]; kw = sum(x[1] for x in L); suma += kw; ile += len(L)
            raz = f" → razem {kw} zł{' + BANK' if any(x[1] == 0 for x in L) else ''}" if len(L) > 1 else ''
            uw = f"  ⚠ {len(L)} modele na jednym meczu" if len(L) > 1 else ''
            print(f"    Nr {nr} · " + ' · '.join(x[0] for x in L) + raz + uw)
    if war['t50'] or war['t60']:
        print("\n⏳ WARUNKOWO (zależy od najbliższych kodów)")
        for t in ('t50', 't60'):
            for x in war[t]:
                print(f"  {t.upper()} {x}")
    uwagi = []
    for z in d.get('zmiany', []):
        uwagi.append(f"poprawka kodu w tym zapisie: {MS.popr(z)} — wyniki modeli z tym Nr liczone już nowym kodem")
    if duze:
        uwagi.append('duże kroki: ' + ' · '.join(duze))
    if lost_toku:
        uwagi += [f'LOST w toku (nie grać do trafienia, potem nowy cykl): {x}' for x in lost_toku]
    po_lost = [m['nazwa'] for m in d.get('modele', []) if m.get('lost')]
    if po_lost:
        uwagi.append(f'po LOST-cie ({len(po_lost)}): ' + ', '.join(po_lost))
    if nie_grac:
        uwagi.append(f'grają teraz z oceną NIE GRAĆ ({len(nie_grac)}; decyzja Twoja — MOJE → OCENY / ZESZYT): ' + ', '.join(nie_grac))
    if czeka_bank:
        uwagi.append(f'BANK — okno przegrane, czekają na nowy cykl: ' + ', '.join(czeka_bank))
    if uwagi:
        print('\n⚠ UWAGA')
        for x in uwagi:
            print(f'  {x}')
    # --- oceny i pule
    ids = set(WER); T = O.modele_telefonu(d); nowe = [x[1] for x in T if x[0] not in ids]
    dec = O.jl(St.get('moje_v1_ocdec', '{}'), {})
    czeka = [o['nazwa'] for o in oc if O.stan_oceny(o, d, dec)[2] == 'czeka na decyzję']
    print(f"\n📋 OCENY: modeli z telefonu bez oceny {len(nowe)}{' (' + ', '.join(nowe[:6]) + (' …' if len(nowe) > 6 else '') + ')' if nowe else ''}"
          f" · czeka na Twoją decyzję w MOJE → OCENY: {len(czeka)}")
    stare = []
    for app, wz in (('S', 'szukaj{}'), ('S+', 'szukaj{}plus'), ('L', 'szukajbust{}')):
        for t in ('t50', 't60'):
            r = os.path.join(S.katalog(), wz.format(t[1:]), 'szukaj')
            for cel in (('x1x',) if t == 't50' else ('x1x', 'xx1')):
                p = os.path.join(r, f'pool_{t}_{cel}.json')
                if os.path.exists(p):
                    ile_k = N[t] - json.load(open(p))['seedN']
                    if ile_k >= 200:
                        stare.append((f'{app}{t[1:]} {cel}', ile_k))
    if stare:
        print(f"📦 PULE SZUKAJ: {len(stare)} do odświeżenia (+{max(x[1] for x in stare)} kodów od przeliczenia, prośba: co 200) — w sesji głównej")
    print(f"\n💰 Na Nr do {H} wierszy naprzód: {ile} zakładów, razem {suma} zł (bez stawek BANK i zakładów warunkowych)")


if __name__ == '__main__':
    main()
