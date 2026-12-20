# SESJA OCEN — tylko ocena i wyszukiwanie modeli

Sesja, w której użytkownik prosi wyłącznie o **ocenę modeli** („oceń moje modele”, „oceń dwa modele w zeszycie”, „oceń ponownie P…”)
albo o **wyszukanie modeli** („wyszukaj modele T60, które grają na następnym wierszu, krok k4”, „daj dwa modele do MOJE 50 i 60 do gry teraz”).
Wynik idzie do telefonu: `oceny.json` w prywatnym repo z kodami → MOJE → 🔍 OCENY. Reszta zasad (kryteria, jak liczą appki, pułapki):
`analiza/PROJEKT.md` — w razie wątpliwości on rozstrzyga.

## Start sesji

1. Repo w sesji: `px5060/all50` (to) i **`px5060/kody`** (prywatne: `add_repo` z dostępem **push** — bez niego nie ma stanu telefonu
   ani wysyłki ocen). Repo z pulami i ZESZYT są publiczne — ściąga je `pobierz.sh`.
2. `bash analiza/narzedzia/pobierz.sh` → `../px5060/` (pule SZUKAJ / S+ / LOST, silniki ZESZYTU, `kody/stan.json`). Jeśli `kody` jest sklonowane
   gdzie indziej: `ln -s <ścieżka>/kody ../px5060/kody` albo `--stan … --kody …` przy narzędziach.
3. `pip install numba numpy` (gdy brak).
4. `python3 analiza/narzedzia/moje_stan.py ../px5060/kody/stan.json` — Nr T50 / T60 i poprawki kodów (⚠ → nie opierać się na starych wynikach).
5. `python3 analiza/narzedzia/ocena.py wyczysc` — sprzątanie ocen; jeśli coś wypadło — commit i push w `kody` (niżej).
   Potem `ocena.py nieaktualne --zapisz` — oceny modeli po LOST-cie / SZUKAJ LOST, w których zmienił się stan „po LOST-cie” (po WIN model wraca
   do TERAZ / BANK, nowy LOST daje sugestię LOST), liczone od nowa; jeśli coś zmienił — commit i push w `kody`.
6. `python3 analiza/narzedzia/pule.py` — przy „← do odświeżenia” (≥ 200 nowych kodów) jedno zdanie: pule do odświeżenia w sesji głównej (PROJEKT.md).

**Przed każdą prośbą:** `git -C ../px5060/kody pull -q --rebase` — telefon zapisuje `stan.json` na bieżąco (nowe kody, nowe modele, decyzje).

## Prośba → co zrobić

Narzędzia z katalogu repo all50: `python3 analiza/narzedzia/<plik>` (w tabeli skrót — sama nazwa); domyślnie biorą `../px5060/kody/stan.json`.

| Prośba | Kroki |
|---|---|
| „Oceń moje modele”, „oceń nowe”, „oceń dwa modele w zeszycie” | `ocena.py nowe` (które są nieocenione) → `ocena.py nowe --zapisz` → wysyłka. Raz oceniony model nie jest oceniany znowu. |
| „Oceń ponownie P…” / konkretny model | `ocena.py S+ t60 xx1 2496 --zapisz`; ZESZYT: `ocena.py zeszyt t50 19,20,28 --limit 10 [--bok] [--czekaj 2] [--poz 0\|2]`, T60: `ocena.py zeszyt t60 6,11,18 --cel x1x --limit 10` → wysyłka. |
| „Wyszukaj modele T60 / T50, które grają na następnym wierszu, krok k4” | `teraz.py t60 --kroki 4` (`--za 3` = jeden z 3 najbliższych wierszy, `--cel xx1`) → kandydaci → `ocena.py` dla 4–8 → do telefonu **najwyżej 2 z GRAĆ** → wysyłka. |
| „Daj modele do gry teraz” (bez kroku) | `teraz.py t50 --kroki 1-5` i `teraz.py t60 --kroki 1-5` → jak wyżej, osobno T50 i T60. |
| „Zaproponuj modele” (też czekające na start) | `propozycje.py --stan ../px5060/kody/stan.json --kroki 2-5` (SZUKAJ + ZESZYT) → ocena → najwyżej 2 GRAĆ na grupę (MOJE T50, MOJE T60, ZESZYT T50, ZESZYT T60). |
| **„Modele fioletowe”** (🟣) | `fioletowe.py` (wszystkie 4 grupy; albo `fioletowe.py S60 Z60`) → pokaż wybór → `fioletowe.py … --zapisz` → wysyłka. Zasady niżej (🟣 MODELE FIOLETOWE). |
| **„Modele czerwone”** (🔴) | `czerwone.py` (S50 i S60; albo `czerwone.py S60`) → pokaż wybór → `czerwone.py … --zapisz` → wysyłka. Zasady niżej (🔴 MODELE CZERWONE). |
| „Usuń czerwone / fioletowe, które wygrały” | `po_win.py` (lista: co do usunięcia, co zostaje) → `po_win.py --zapisz` → commit i push `stan.json` w `kody` (`git pull --rebase` przed). Usuwa z MOJE / ZESZYTU modele 🟣 / 🔴, których pierwsza gra po ocenie i po dodaniu do telefonu skończyła się WIN; w MOJE 📅 TYDZIEŃ → 🗑 USUNIĘTE są podświetlone (wpis dziennika z polem `cl`). Tylko na prośbę użytkownika. |
| „Wyszukaj w ZESZYCIE” | `node analiza/narzedzia/zeszyt_skan.js ../px5060/kody/stan.json ../px5060/kody/stan.json 6 20 0 3` (GRA teraz / CZEKA) → `ocena.py zeszyt …` → najwyżej 2 GRAĆ. |
| „Co z ocenami?”, „czy zdecydowałem?” | `ocena.py lista` (stan każdej oceny: decyzja z telefonu albo samo — „nie ma go już” / „dodany poza OCENAMI”). |
| Szczegóły jednego modelu (plan kroków, Nr) | `model.py "<model>" --stan ../px5060/kody/stan.json` (np. `"S+ 2496 t60 x1x"`, `"Z50 XX+ 1·2·14 +bok k10"` — format jak w PROJEKT.md). |

Wybór kandydatów do telefonu (z `teraz.py` / `propozycje.py`):
- **główne kryterium**: wygrana od obecnego kroku do k8 (ZESZYT: do limitu) w historii, ≥ 20 przypadków; przy równym % (zaokrąglonym) — wygrana w 3 krokach;
- **bez duplikatów**: z grupy „≈ P…” (≥ 60% wspólnych zakładów) tylko jeden; bez modeli „W TELEFONIE” i „już oceniony”;
- **„ten sam Nr co …”** (model z MOJE gra na tym samym wierszu) = podwójna stawka na jeden mecz — wybrać innego albo wyraźnie to napisać;
- nie wybierać po najniższej stracie; koszt do limitu tylko jako fakt;
- werdykt liczy `ocena.py` (GRAĆ: historia ≥ 95% przy ≥ 20 i w 3 krokach ≥ zwykłej szansy, bez nakładania / kolizji; OBSERWUJ: ≥ 85% przy ≥ 10).
  Do telefonu tylko GRAĆ; resztę wymienić w jednej linii.

**🔎 Wyszukaj najlepsze**: w `oceny.json` są też oceny z polem `auto: "najlepsze"` („🔎 Najlepsze k1–k3 / k4–k6”) — liczy je zadanie GitHuba
w repo `kody`, gdy użytkownik naciśnie przycisk w MOJE → OCENY (PROJEKT.md → Wyszukaj najlepsze). Sesja ich nie rusza; `ocena.py lista` oznacza je 🔎.
Prośba w rozmowie „wyszukaj najlepsze” = `python3 analiza/narzedzia/najlepsze.py --zapisz` + wysyłka (niżej).

## 🔴 MODELE CZERWONE (prośba użytkownika, 12.2026)

Gdy użytkownik pisze **„modele czerwone”** (też „poszukaj czerwonych”, „czerwone na T60”) — to jest to wyszukiwanie:
`python3 analiza/narzedzia/czerwone.py [S50 S60] [--kroki 1-3] [--do-kroku 5] [--max-lost 2] [--top 3] [--cel x1x|xx1] [--zapisz]` (S = pule SZUKAJ / S+ / LOST).
Na grupę **3 najlepsze** modele, które:
1. spełniają **kryteria appki** (min. cykli, LOST wg przedziałów; LOST — też min. LOST-ów) i mają **najwyżej 2 LOST-y** w całej historii (`--max-lost 2`);
2. są **teraz po LOST-cie** (ostatni zamknięty cykl = LOST, od niego bez WIN) i stoją na **k1–k3** (`--kroki 1-3`, domyślnie — jak fioletowe);
   **„czerwone na pierwszym kroku”** = tylko k1 (`--kroki 1`);
3. mają **≥ 20 przypadków** od obecnego kroku;
4. ułożone wg **wygranej od obecnego kroku do k5** w całej historii (na k1 = „k1–k5”), potem k1–k5 całego modelu;
5. cel: **T50 x1x, T60 xx1** (prośba użytkownika: „dla T60 z układu xx1, nie x1x”; `--cel` zmienia);
6. między sobą różne gry (ten sam model w S i S+ — raz, S+; nakładanie < 30%); nakładanie z modelami użytkownika tylko wypisane („ten sam Nr co …”).

**Różnica z 🟣 fioletowymi**: fioletowe — dowolny ostatni cykl (np. W7) i warunek, że po takim kroku następny cykl **zawsze** zamykał się do k5,
wybór wg k1–k3; czerwone — **tylko po LOST-cie** i tylko wygrana do k5 (przy 1–2 LOST-ach nie ma sensu liczyć, co było po LOST-cie).
**„… na pierwszym kroku”** (fioletowe i czerwone) = `--kroki 1`; bez tego — k1–k3 (fioletowe i czerwone).

`--zapisz` = `ocena.py` dla wybranych + pole **`czerwony`** (opis wyboru) w `oceny.json` → w telefonie **na czerwono**: MOJE → OCENY (linijka i karta:
ramka, tło, 🔴, opis). Sugestia gry zwykle 🟥 LOST (po LOST-cie). Ocenę już dodaną można oznaczyć bez ponownej oceny — dopisać pole `czerwony`.
W odpowiedzi tabelka na grupę: model · krok · od kroku do k5 · k1–k5 · do k8 · Nr / „zwykle za …” · werdykt; na końcu jedno zdanie uczciwie:
realnie do k5 od k1 ok. 82%, od k2 ok. 79% (jak każdy model); świeży LOST obniża skalę 9 pkt, więc zwykle wychodzi OBSERWUJ.

## 🟣 MODELE FIOLETOWE (prośba użytkownika, 12.2026)

Gdy użytkownik pisze **„modele fioletowe”** (też „poszukaj fioletowych”, „fioletowe na T50 / zeszyt T60”) — to jest to wyszukiwanie:
`python3 analiza/narzedzia/fioletowe.py [S50 S60 Z50 Z60] [--kroki 1-3] [--top 3] [--zapisz]` (S = pule SZUKAJ / S+ / LOST, Z = ZESZYT; bez grup — wszystkie 4).
Na grupę **3 najlepsze** modele, które:
1. są **teraz na k1, k2 albo k3 i ten krok jest już wyznaczony** (SZUKAJ: zakład ustawiony; ZESZYT: gra otwarta, Nr kroku znany) — `--kroki 1-3`
   (domyślnie; `--kroki 1` = tylko k1);
2. mają **≥ 100 cykli / gier**;
3. **po kroku, na którym skończył się ich ostatni cykl** (W1–W8 albo LOST), następny cykl **zawsze zamykał się do k5**
   (min. 8 przypadków po W1–W4, 5 po W5–W8 / LOST); gdy takich mniej niż 3 — dobiera łagodniej (≥ 85%) i mówi o tym;
4. ułożone wg **wygranych na k1–k3 w całej historii**;
5. **nakładanie z modelami użytkownika (MOJE, ZESZYT) nie ma znaczenia** — użytkownik sam wybiera w OCENY (np. 2 z 3); tylko między sobą
   różne gry (SZUKAJ nakładanie < 30%, ZESZYT bez wspólnego wiersza przy tym samym celu).

`--zapisz` = `ocena.py` dla wybranych + pole **`fiolet`** (opis wyboru) w `oceny.json` → w telefonie **na fioletowo**: MOJE → OCENY (ramka, 🟣),
po dodaniu kafelki w MOJE i tabelka MOJE MODELE (ramka, tło, fioletowy numer), ZESZYT (lista modeli: ramka, tło, 🟣), karty ZESZYTU w ZAKŁADACH.
Stare modele fioletowe, które już zagrały (krok minął), można zdjąć: usuń pole `fiolet` z ich ocen w `oceny.json` (albo całe oceny — na prośbę).
W odpowiedzi tabelka na grupę: model · krok i Nr · k1–k3 · ostatni cykl → do k5 · LOST · werdykt; na końcu jedno zdanie uczciwie:
następny cykl zamyka się do k5 tak samo często po każdym kroku (SZUKAJ ok. 87%, ZESZYT ok. 81% — narzędzie to wypisuje), więc „zawsze do k5”
to szczęśliwa historia modelu, nie reguła; realnie w 3 krokach ok. 64%.

## Wysyłka do telefonu

`--zapisz` dopisuje / podmienia ocenę w `../px5060/kody/oceny.json` (rodzaj sam: model, którego telefon nie ma = propozycja, model z telefonu = Twój model).
```
cd ../px5060/kody && git add oceny.json && git commit -m "oceny.json: …" && git pull --rebase && git push origin main
```
W telefonie: MOJE → 🔍 OCENY (pasek „📥 Od Claude” na TERAZ). Propozycja: **＋ Dodaj do MOJE / ZESZYTU** albo **Usuń analizę**;
Twój model: **Zostaw w MOJE** albo **Usuń z MOJE**. ZESZYT pokazuje ocenę przy modelu tylko do odczytu; znaczek 🔍 przy kartach w MOJE.
Gdy ocen nie widać — MOJE → KODY → „🔍 Sprawdź propozycje i oceny od Claude”.

## Jak odpowiadać

Po polsku, krótko („daj modele, analizę zachowaj dla siebie”), formą neutralną. Przy każdym modelu jedna–trzy linie:

> **S+ P… x1x — GRAĆ** · **Nr … · k4 · 32 zł** · do k8 w/r (%) · w 3 krokach w/r (%) · cykli …, LOST … · nakładanie z MOJE …

Model SZUKAJ: przy każdym oznacz **sposób gry** (🟧 TERAZ / 🟥 LOST / 🏦 BANK +3 / +5) i **czy bank ma przewagę** (pp z oceny, pole `gra.pp`);
dopisz **sugestię sposobu gry** z oceny (prosta progresja TERAZ / LOST po LOST-cie / BANK +3 / +5 — krok i stawka banku teraz);
w telefonie wybór ＋ Do MOJE / ＋ Do LOST / ＋ Do BANK (Twój model: Przenieś do BANK / TERAZ).
Sugestia **LOST tylko po LOST-cie** (albo BANK, jeśli uzasadniony); po WIN po LOST-cie model — też SZUKAJ LOST — wraca do puli: TERAZ albo BANK.
Przy modelu L / po LOST-cie podać: ile gier tuż po LOST-cie w historii i jak się skończyły (sekcja „Gry po LOST”).

ZESZYT: werdykt · krok, stawka, Nr · plan kroków (Nr do limitu) · historia do limitu i w 3 krokach · kolizje z MOJE.
Na końcu: gdzie zdecydować (MOJE → OCENY) i jedno zdanie uczciwie: historia nie przewiduje przyszłości (kalibracja) — realna szansa jak
każdego modelu na tym kroku. Bez wykładu.

## Czego ta sesja nie robi

- Nie zmienia appek (MOJE, SZUKAJ, ZESZYT, RAZEM) ani pul — prośba o zmianę appki: jedno zdanie, że to sesja główna (PROJEKT.md / repo appki).
- Nie przenosi zakładów ani kwot ze `stan.json` do tego (publicznego) repo; w PR-ach publicznych repo — bez numerów modeli użytkownika.
- Tokenu GitHub nie używa ani nie powtarza (jest tylko w telefonie). Zakładów nie ustawia.
- PR (np. poprawka narzędzia) scalany dopiero po słowie „scal”. `oceny.json` w `kody` — commit prosto na `main` (z niego czyta telefon).

## Na start nowej sesji (tekst dla użytkownika)

Sesja z repo `px5060/all50` i `px5060/kody`, pierwsza wiadomość, np.:
„**Sesja ocen** — przeczytaj analiza/SESJA_OCEN.md. Oceń moje nowe modele.” albo „**Sesja ocen** — wyszukaj modele T60 na następny wiersz, k4.”
