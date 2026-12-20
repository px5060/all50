"""Sprzątanie modeli 🟣 fioletowych i 🔴 czerwonych po WIN (prośba użytkownika, 12.2026): model z telefonu (MOJE GRY S / S+ / LOST, BANK,
ZESZYT T50 / T60), którego ostatnia ocena ma pole „fiolet” albo „czerwony”, a pierwsza gra zamknięta po tej ocenie (po Nr kody_do) to WIN —
zrobił swoje (fioletowy: wskazany krok zagrał; czerwony: pierwszy WIN po LOST-cie) → usunąć z MOJE / ZESZYTU.
Zasada MOJE „nic nie usuwa się samo” — tylko na prośbę użytkownika. --zapisz zmienia stan.json w repo kody tak jak drugie urządzenie
(telefon łączy przy synchronizacji: usunięte z list, dodane wpisy dziennika) i dopisuje do dziennika modeli (moje_v1_dz) wpis usunięcia z polem
„cl” (opis) → w MOJE 📅 TYDZIEŃ → 🗑 USUNIĘTE model jest podświetlony (MOJE 1.82.1+). Potem commit i push w repo kody (najpierw git pull --rebase).
Liczy się gra zamknięta po ocenie i po dodaniu modelu do telefonu (ostatni wpis „dodany” w dzienniku modeli — model usunięty i dodany
ponownie liczy się od nowa). Model, którego gra skończyła się LOST-em albo jeszcze trwa — zostaje (wypisany).
Użycie: python3 po_win.py [--stan ../px5060/kody/stan.json] [--kody ../px5060/kody] [--tylko fiolet|czerwony] [--zapisz]"""
import argparse, json, os, subprocess, sys, time
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import szukaj as S, ocena as O

TU = os.path.dirname(os.path.abspath(__file__))
PFX = {'S': '_szukaj_v1_', 'S+': '_szukajp_v1_', 'L': '_szbust_v1_'}
ZK = {'t50': ('zeszyt_v1_modele', 'zeszyt_v1_model'), 't60': ('zeszyt_v1_modele60', 'zeszyt_v1_model60')}
PL = timezone(timedelta(hours=1))
jl = lambda s, d: O.jl(s, d)
dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'))   # jak JSON.stringify w appce


def dzien(St, t, nr):
    """dzień wpisania kodu Nr (dziennik kodów MOJE) albo ''"""
    for e in jl(St.get('moje_v1_codelog_' + t, '[]'), []):
        if isinstance(e, dict) and e.get('n') == nr and e.get('t'):
            return datetime.fromtimestamp(e['t'] / 1000, PL).strftime('%d.%m')
    return ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stan', default=os.path.join(S.katalog(), 'kody', 'stan.json')); ap.add_argument('--kody')
    ap.add_argument('--tylko', choices=['fiolet', 'czerwony']); ap.add_argument('--zapisz', action='store_true')
    a = ap.parse_args(); kody = a.kody or os.path.dirname(a.stan)
    raw = open(a.stan).read(); st = json.loads(raw); St = st['storage']
    oc = {}   # id oceny → najnowsza ocena z polem fiolet / czerwony
    for o in jl(open(os.path.join(kody, 'oceny.json')).read(), {}).get('oceny', []):
        if (o.get('fiolet') and a.tylko != 'czerwony') or (o.get('czerwony') and a.tylko != 'fiolet'):
            if o['id'] not in oc or str(o.get('data', '')) >= str(oc[o['id']].get('data', '')): oc[o['id']] = o
    tel = O.modele_telefonu(st); F = jl(St.get('moje_v1_dzdef', '{}'), {}); usun, zost = [], []
    dodN = {}   # uid → Nr przy ostatnim dodaniu do listy (dziennik modeli)
    for e in sorted(jl(St.get('moje_v1_dz', '[]'), []), key=lambda e: e.get('ts', 0)):
        if isinstance(e, dict) and e.get('z') == 'd' and e.get('u'): dodN[e['u']] = e.get('n') or 0
    rodz = lambda o: ('🟣 model fioletowy', 'fio') if o.get('fiolet') else ('🔴 model czerwony', 'czr')
    # SZUKAJ / S+ / LOST (MOJE GRY i BANK)
    for t in ('t50', 't60'):
        X = None
        for app, cel, mid, m in O.moje_modele(st, t):
            i = f'{app}|{t}|{cel}|{str(mid).split()[0]}'; o = oc.get(i)
            if not o: continue
            ids = str(mid).split()[0]
            u = next((u for u, d in F.items() if d.get('k') == 'S' and (d.get('t'), d.get('a'), d.get('tg'), (str(d.get('id', '')).split() or [''])[0]) == (t, app, cel, ids)), None)
            X = X or S.kody(a.stan, t); T0 = max(o['kody_do'][t], dodN.get(u, 0)); ev, _ = O.zaklady(m, X, t, cel)
            kon = next(((bp + 1, w, k) for bp, w, k in ev if bp + 1 > T0 and (w or k == 8)), None); r, _ = rodz(o)
            nz = f'{app}{t[1:]} {cel} {str(mid).split()[0]}{" (BANK)" if "BANK" in str(mid) else ""}'
            if kon and kon[1]:
                usun.append(dict(rodzaj='S', t=t, app=app, cel=cel, id=ids, u=u, nazwa=nz, nr=kon[0], k=kon[2], dz=dzien(St, t, kon[0]),
                                 cl=f"{r} — usunięty przez Claude po {'pierwszym ' if o.get('czerwony') and not o.get('fiolet') else ''}WIN k{kon[2]} Nr {kon[0]:,}".replace(',', ' ')))
            else:
                zost.append(f"{r[:1]} {nz}: {'LOST Nr ' + str(kon[0]) if kon else 'gra po ocenie jeszcze trwa'}")
    # ZESZYT
    Q = {'t50': [], 't60': []}; zo = {}
    for i, naz, kw in tel:
        if kw.get('app') == 'zeszyt' and i in oc:
            t = kw['tabela']; L = jl(St.get(ZK[t][0], '[]'), []); o = oc[i]
            for m in L:
                if O.zid(t, {'w': sorted(m['w']), 'poz': m.get('poz', 1) if t == 't50' else '', 'czekaj': m.get('czekaj', 1) if t == 't50' else m.get('cz', 1),
                             'war': (m.get('war') or '') if t == 't50' else '', 'cel': '' if t == 't50' else O.CELN.get(','.join(m.get('cel') or []), ''), 'limit': m.get('limit', 9)}) == i:
                    Q[t].append({'id': m['id'], 'T0': max(o['kody_do'][t], dodN.get(f"Z~{t}~{m['id']}", 0))}); zo[m['id']] = (t, naz, o)
    if Q['t50'] or Q['t60']:
        R = json.loads(subprocess.run(['node', os.path.join(TU, 'po_win_zeszyt.js'), a.stan], input=json.dumps(Q), capture_output=True, text=True, check=True).stdout)
        for zid_, (t, naz, o) in zo.items():
            g = R.get(zid_); r, _ = rodz(o)
            if g and g['win']:
                usun.append(dict(rodzaj='Z', t=t, id=zid_, u=f'Z~{t}~{zid_}', nazwa=naz, nr=g['nr'], k=g['s'], dz=dzien(St, t, g['nr']) if g['nr'] else '',
                                 cl=f"{r} — usunięty przez Claude po WIN k{g['s']}" + (f" Nr {g['nr']:,}".replace(',', ' ') if g['nr'] else '')))
            else:
                zost.append(f"{r[:1]} {naz}: {('LOST' + (' Nr ' + str(g['nr']) if g['nr'] else '')) if g else 'gra po ocenie jeszcze trwa'}")
    print(f"stan {st.get('zapisano', '?')} · do usunięcia (WIN po wskazaniu): {len(usun)}")
    for x in usun:
        print(f"  🗑 {x['nazwa']} · WIN k{x['k']}" + (f" Nr {x['nr']}" if x['nr'] else '') + (f" ({x['dz']})" if x['dz'] else ''))
    print(f'zostają: {len(zost)}'); [print('    ' + z) for z in zost]
    if not a.zapisz or not usun:
        return
    assert json.dumps(st, ensure_ascii=False, indent=1) == raw.rstrip('\n'), 'format stan.json inny niż zakładany — nie zapisuję'
    E = jl(St.get('moje_v1_dz', '[]'), []); now = int(time.time() * 1000); N = {t: st[t]['n'] for t in ('t50', 't60')}
    for j, x in enumerate(usun):
        if x['rodzaj'] == 'S':
            k = f"{x['t']}{PFX[x['app']]}moje_{x['cel']}"; L = jl(St.get(k, '[]'), [])
            St[k] = dump([g for g in L if not (isinstance(g, dict) and (str(g.get('id', '')).split() or [''])[0] == x['id'])])
            B = jl(St.get('moje_v1_bank', '[]'), [])
            St['moje_v1_bank'] = dump([b for b in B if not (isinstance(b, dict) and (b.get('t'), b.get('a'), b.get('tg'), (str(b.get('id', '')).split() or [''])[0]) == (x['t'], x['app'], x['cel'], x['id']))])
        else:
            k, ks = ZK[x['t']]; St[k] = dump([m for m in jl(St.get(k, '[]'), []) if m.get('id') != x['id']])
            if St.get(ks): St[ks] = ','.join(v for v in St[ks].split(',') if v and v != x['id'])
        if x['u']:
            ost = [e for e in E if e.get('u') == x['u']]
            if not (ost and ost[-1].get('z') == 'u'): E.append({'u': x['u'], 'z': 'u', 'ts': now + j, 'n': N[x['t']], 'cl': x['cl']})
        else:
            print('  (brak uid w dzienniku modeli dla', x['nazwa'], '— usunięty bez wpisu w raporcie)')
    St['moje_v1_dz'] = dump(E)
    open(a.stan, 'w').write(json.dumps(st, ensure_ascii=False, indent=1))
    print(f'zapisano {a.stan} — teraz commit i push w repo kody')


if __name__ == '__main__':
    main()
