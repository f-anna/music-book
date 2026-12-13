# Zenei motor – hangolási jegyzőkönyv

*2026-12-06. A [`zene-terv.md`](zene-terv.md) 3. lépéséhez: a `packages/music-engine` hangzási
döntései, az indoklásuk, és a fülre hangolás során kért változtatások.*

**Kód:** [`theory.ts`](../packages/music-engine/src/theory.ts) (hangnemek, akkordok),
[`mapping.ts`](../packages/music-engine/src/mapping.ts) (hangulat → paraméterek, tiszta függvény),
[`engine.ts`](../packages/music-engine/src/engine.ts) (Tone.js hangok és időzítés).
**Meghallgatás:** `npm run dev -w music-engine` (a repó gyökeréből): V/A/T csúszkák, presetek és a
motor aktuális állapota a böngészőben (az Edge ugyanazt a motort használja, mint a WebView2).

## 1. Alapelvek

- **Ambient alap, feszült és mozgalmas részeknél cinematic irányba** (a terv 1. fejezete). A zene
  háttérben szól olvasás közben: nincs dallam- vagy ütemközpont, a váltások lassúak.
- **Egy alaphang (D) mindenhol.** A valence a hangnemet (dúr / dór / moll) váltja ugyanazon a
  tonikán, így a hangulatváltás színezés, nem hangnemugrás.
- **Ami a zene része, az a zene hangjaiból jöjjön.** A külön, saját karakterű hangforrások
  (sziszegő zaj, lebegő szinuszok) kilógtak; ami bevált, az a meglévő hangszerek viselkedését
  változtatja, vagy a tempóhoz igazodik (lásd 4. fejezet, 3–5. és 7. pont).
- **Ami ismétlődik, az a tempóhoz igazodik, de másodpercben is korlátos.** Az akkordváltás és az
  osztinátó sebessége kb. állandó másodpercben, hogy lassú tempón ne legyen állóvíz, gyorson ne
  legyen hajszolt.
- **A küszöbök a címkék rácsán vannak.** A hangulat 1–5-ös címkékből jön (A, T = (x − 1) / 4,
  azaz 0 / 0,25 / 0,5 / 0,75 / 1; V = (x − 3) / 2), ezért a diszkrét szinteket címkeszintekben adjuk
  meg (pl. „T ≥ 4”), és a küszöb két szint felénél van (T ≥ 4 → 0,625). Így minden címke
  egyértelműen egy szinthez tartozik; ha a küszöb pont egy címkeértékre esne, a hiszterézis miatt az
  előző állapot döntene (lásd 4. fejezet, 14. pont). A csúszkák továbbra is folytonosak.
- **Az, hogy egy réteg melyik szinttől szól, a címkék tényleges eloszlásából jön** (4. fejezet,
  16. pont): a Qwen a szegmensek 37%-át T4-re teszi, az arousalt szinte csak 2–4-re, ezért a
  tetőpont-rétegek T5-től szólnak. Egy rögzített táblázat minden könyvre (nem könyvenkénti
  percentilis), így a nyugodt könyv nyugodt marad. Ellenőrzés: [`layer_shares.py`](../eval/labeling/layer_shares.py).
- **Simítás:** a folytonos paraméterek 8 s alatt követik a hangulatot (`rampTo`); a diszkrétek
  (hangnem, sűrűség, disszonancia, pulzus, pedál, osztinátó) a következő akkordváltáskor váltanak,
  kis hiszterézissel (±0,05) a küszöbök körül.

## 2. Rétegek

| Réteg | Hangzás | Mikor szól | Mire való |
|---|---|---|---|
| Pad | 3 enyhén elhangolt háromszöghullám, lowpass (−24 dB/okt) + lassú szűrősöprés (~14 s), zengető | mindig | a harmónia, az akkordok |
| Arpeggio – harang | FM, rövid, harangszerű, 1 oktávval az akkord fölött | moll és dór | mozgás, a ritmus sűrűsége |
| Arpeggio – zenedoboz | polifon FM: fémes „ping”, utána tiszta, lecsengő hang, 2 oktávval fölötte | dúr | vidám, világos szín |
| Drone | mély D (D1), FM, 220 Hz-es lowpass | T ≥ 3 | a feszültség alapja |
| Morajlás | barna zaj, 80–450 Hz-es lassú szűrősöprés | T ≥ 3 | mély, alig hallható háttérnyomás |
| Magas pedál | magas D (D5) a pad akkordjában, a pad hangján | T5 | függőben tartott feszültség |
| Osztinátó | mély, tompított fűrész (szűrőburkolóval), D–D–D–E♭ | T5 | a legfeszültebb részek hajtóereje |
| Pulzus | rövid, puha membránütés (mély D) | (A + T) / 2 ≥ 4, pl. A4 T4 | szívverés |

## 3. Leképezés tengelyenként

### Valence (−1…1): sötét ↔ világos, hideg ↔ meleg

| Paraméter | Érték | Miért |
|---|---|---|
| Hangnem | < −0,3 moll (aeol), −0,3…0,3 dór, > 0,3 dúr (ión) | a dúr–moll a legismertebb érzelmi jelölő; a dór átmenet |
| Akkordfelrakás | moll/dór: alap, kvint, szeptim, decima; dúr: alap, kvint, oktáv, decima | a dúr szeptimakkord álmodozó, lebegő volt, nem vidám |
| Akkordmenetek | hangnemenként 2, 8 akkordonként váltakozva (pl. dúr: I–IV–vi–V, I–V–vi–IV) | az egyhangúság ellen |
| Fényesség (pad szűrő) | 400 → 2000 Hz | negatívnál sötétebb, tompább |
| Zengetés | 50% → 30% (pozitív tartományban) | pozitívnál közelebbi, melegebb |
| Pad felfutás | pozitívnál legfeljebb a felére rövidül | kevésbé „úszó” |
| Arpeggio szünetek | 25% → 5% | pozitívnál folyamatosabb, dallamszerűbb |
| Tempó | +0…12 BPM (pozitív tartományban) | a vidám ritkán ilyen lassú |
| Arpeggio hangszín | dúrban zenedoboz, egyébként harang | a zenedoboz vidám; sötét közegben horror-klisé lenne |

### Arousal (0…1): nyugodt ↔ mozgalmas

| Paraméter | Érték | Miért |
|---|---|---|
| Tempó | 56 → 112 BPM | a tempó a legerősebb aktivitásjelző |
| Arpeggio sűrűség | félek → negyedek → nyolcadok → tizenhatodok (A1–2 / A3 / A4 / A5) | mozgalmasság |
| Pad felfutás | 4 → 1 s | lassú felfutás = nyugalom |
| Pulzus | (A + T) / 2 ≥ 4: félhangok, ≥ 4,5: negyedek (legfeljebb ~112 / perc) | szívverés; a nyolcadok túl gyorsak voltak |
| Morajlás söprése | 0,03 → 0,4 Hz | nyugodt jelenetben szinte mozdulatlan, akcióban élénkebb |

### Tension (0…1): biztonság ↔ fenyegetés

| Paraméter | Érték | Miért |
|---|---|---|
| Drone | T ≥ 3: −34 → −10 dB | mély alapnyomás |
| Morajlás | T ≥ 3: −48 → −34 dB | halk, mély háttér |
| Disszonancia | T4: + tritónusz; T5: + kis nóna | a feszültség harmóniai jele |
| Magas pedál | T5 | függőben tartott magas hang, a pad hangján |
| Osztinátó | T5: nyolcadok (87 BPM fölött negyedek), kb. 2 hang/s | a filmzenék klasszikus feszültségépítője; a félhangos szomszéd (E♭) a nyugtalanság |
| Pulzus | az A és T átlagán, lásd az arousalnál | feszültség és mozgás együtt; a lassú tetőponton (A2 T5) nincs |

### Időzítés

- **Akkordhossz:** kb. 5 s, egész ütemekre kerekítve (56 BPM-en 1 ütem, 112 BPM-en 2 ütem).
- **Váltás:** a folytonos paraméterek 8 s-os rámpával, a diszkrétek az akkordváltáskor.
- **Indítás és megállítás:** 3 s-os felúsztatás, 2 s-os leúsztatás.

## 4. Hangolási napló: a kért változtatások

| # | Visszajelzés | Ok | Változtatás |
|---|---|---|---|
| 1 | Mindent minimumra véve egy hang változatlanul túl sokáig szól. | Egy akkord 2 ütem volt (56 BPM-en kb. 8,6 s), 4 s-os felfutással. | Az akkordváltás másodpercalapú (kb. 4–6 s, egész ütemekre kerekítve); lassú szűrősöprés a padon (~14 s-os ciklus), hogy a kitartott akkord is mozogjon. |
| 2 | Max arousalnál a „szívdobogás” kellemetlenül gyors. | A pulzus felső szintje nyolcad volt 112 BPM-en (224 ütés/perc). | Legfeljebb negyedek (~112 / perc), az alsó szint félhangok; rövidebb, 4 dB-lel halkabb ütés. |
| 3 | Max tension mellett (a többi minimumon) egy „sziszegő” hang kilóg. | Rózsaszín zaj, magasra nyúló (150–1700 Hz), gyors (1,5 Hz) szűrősöpréssel, −24 dB-en. | Barna zaj, mély szűrő (80–450 Hz), legfeljebb −34 dB, a söprés sebessége az arousalt követi. Mellé új réteg: a „shimmer” (lásd 4–6.). |
| 4 | A shimmer túl átható. | D6-on (~1175 Hz) szólt. | Egy oktávval lejjebb (D5); az elhangolás 6 → 10 cent, hogy a lebegés tempója megmaradjon. |
| 5 | A shimmer lebegése túl gyors. | Kb. 2 lebegés / s. | Elhangolás 10 → 5 cent (~1 lebegés / s). |
| 6 | A shimmer olyan, mint egy vasúti átjáró jelzője: más a tempója, nem keveredik. | Saját tempójú lebegés, tiszta szinuszok. | Háromszöghullám, lowpass, a tempóhoz szinkronizált tremolo (félhangonként egy hullám), halkabb (legfeljebb −32 dB). |
| 7 | Most állandó „pittyegést” hallok max tensionnél, kellemetlen. | A tremolo a hangot ütemes ki-be kapcsolássá tette; a külön hangforrás mindenképp idegen maradt. | **A shimmer törölve.** Helyette tension ≥ 0,6-nál a pad akkordjába kerül egy magas D (D5): a pad hangszínén, akkordváltáskor jön és megy, nincs saját lüktetése. |
| 8 | A max tension jó, de nem elég: kell még egy kis feszültség. | A legmagasabb szinten nem volt ritmikus, előre hajtó elem. | **Mély osztinátó** (D–D–D–E♭ nyolcadokban, tompított fűrész) tension ≥ 0,75-nél, akkordváltáskor kapcsol. |
| 9 | Az osztinátó jó, de max arousalnál túl gyors. | Mindig nyolcadokban szólt (112 BPM-en ~3,7 hang/s). | 84 BPM fölött negyedekben: kb. 1,9–2,8 hang/s bármely tempón; akkordváltáskor dől el, mintázat közben nem vált. |
| 10 | A „calm, bright” nyugodt, de inkább éteri, mint vidám. | Dúr szeptimakkord (álmodozó), sok zengetés, lassú felfutás, ritkás, harangszerű arpeggio, 56 BPM. | Dúrban szeptim helyett oktáv; pozitív valence-nél szárazabb zengetés (50 → 30%), rövidebb felfutás, kevesebb arpeggio-szünet (25 → 5%), +12 BPM. |
| 11 | Próbáljunk világosabb, zenedobozszerű arpeggio-hangot. | – | **Zenedoboz** (polifon FM, fémes „ping”, 1,4 s lecsengés, 2 oktávval az akkord fölött), csak dúrban; mollban és dórban a harang marad (sötét közegben a zenedoboz horror-klisé). |
| 12 | Az akkordok (pad) lehetnének halkabbak és puhábbak a többi hanghoz képest. | Fűrészhullám, a szűrő 3000 Hz-ig nyílt, −22 dB. | −26 dB, fényesség 400–2000 Hz (500–3000 helyett), meredekebb szűrő (−24 dB/okt). |
| 13 | Próbáljunk háromszöghullámot. | A fűrész még így is zümmögős. | **A pad háromszöghullám** (3 enyhén elhangolt hang), −24 dB (a kevesebb felharmonikus azonos szinten halkabbnak hangzik). |
| 14 | (A címkékhez igazítás, nem fülre hangolás.) | A küszöbök a csúszkákhoz készültek, és több pont egy címkeértékre esett (pl. T4 = 0,75 = az osztinátó küszöbe; A3 = 84 BPM = az osztinátó osztásváltása). Ott a ±0,05-ös hiszterézis miatt nem a címke, hanem az előző állapot döntött. | Minden diszkrét küszöb két címkeszint közé került (`fromLevel()` a `mapping.ts`-ben), az osztásváltás 87 BPM-re (84 és 90 közé). A címkeszintenkénti eredmény változatlan (a pulzus képlete egyszerűbb: `max(A, T)`); a 125 címkekombináción egyik diszkrét eredmény sem függ az előző állapottól. |
| 15 | Az appban (Baskervilles) a címlap furcsán feszült. | A címlapnak nincs szegmense, így nincs címkéje, és a zene a kezdő semleges hangulaton szól (`NEUTRAL_MOOD`: A 0,3, T 0,2). A T 0,2 a T2-küszöb (0,125) fölött van, ezért szólt a drone és a morajlás. | A semleges hangulat a címkerácsra került: V3, A2, T1 (0 / 0,25 / 0), azaz csak a pad és az arpeggio szól. A fejezetek feszültsége a címkékből jön (a Baskervilles 1. fejezete már V4 A4 T3: pulzus és tritónusz); ez az 5. fejezet 1. pontja, egyelőre marad. |
| 16 | (A címkék eloszlásához igazítás, nem fülre hangolás; 5. fejezet, 1. pont.) | A rétegek a névleges 1–5-ös skálán kapcsoltak, de a Qwen címkéi ferdék (409 címkézett szegmens: T4 37%, A 2–4 97%). A régi táblázattal a pedál, az osztinátó és a kis nóna a szegmensek 45%-ában (Baskervilles 80%) szólt, a pulzus 56%-ban (82%), a drone 87%-ban (100%), a tizenhatod-arpeggio 45%-ban: elvesztették a hatásukat. | Minden réteg egy szinttel feljebb, a kívánt gyakoriság szerint ([`layer_shares.py`](../eval/labeling/layer_shares.py)): drone és morajlás T3-tól (59%, Baskervilles 92%, Anne 26%), tritónusz T4 (45%), kis nóna, magas pedál és osztinátó csak T5 (9%, Baskervilles 13%, Anne 0%), arpeggio A1–2 / A3 / A4 / A5 (tizenhatod 3%). A pulzus az A és a T átlagán: (A + T) / 2 ≥ 4 félhangok (35%, Baskervilles 63%), ≥ 4,5 negyedek (10%). Ez a tervezett ~25% fölött van, de a következő lépcső (10%) már a T5-tel esne egybe; az egész címkék közt nincs köztes érték (lásd 5. fejezet, 1. pont). A folytonos paraméterek (tempó, drone-hangerő) nem változtak. Egy rögzített táblázat minden könyvre. A 125 címkekombináción továbbra sem függ diszkrét eredmény az előző állapottól. Dev oldal: új preset („climax, slow”, V2 A2 T5). |

**Tanulságok:**
- **A feszültséget nem érdemes új, saját karakterű hangforrással adni** (zaj, lebegő szinusz). Ami
  bevált: a meglévő hangszerek viselkedésének változása (disszonancia, magas pedál a padban) és a
  tempóhoz kötött ritmikus elem (osztinátó).
- **A sebességek felső korlátja kell:** ami a tempóval együtt gyorsul (pulzus, osztinátó), az
  max arousalnál hajszolttá válik. Megoldás: a tempótól függő osztásváltás, hogy a másodpercenkénti
  hangszám korlátos maradjon.
- **A vidám nem csak dúr:** a hangszín, a zengetés, a tempó és a ritmus folyamatossága legalább
  annyit számít, mint a hangnem.

## 5. Nyitott kérdések, következő hangolás

1. **A címkék eloszlásához igazítás: az (a) változat kész** (4. fejezet, 16. pont). Ami hátra van:
   - **meghallgatás az appban** (Baskervilles 9. és 14. fejezet, Anne): elég-e a kontraszt a T4-es
     részeken, ahol most csak a drone és a tritónusz szól (a pulzus A4-nél);
   - **folytonos címkék:** egész címkék mellett a T4 tömege nem bontható tovább (a pulzus 35% vagy
     10%, köztes érték nincs). A `llama-server` `logprobs`-ából a V/A/T várható értéke (pl. T 3,6 vagy
     4,4) folytonos skálát adna; ehhez a `qwen_score.py`-t és az importot kell bővíteni, a prompt nem
     változik. Utána a küszöbök a kívánt gyakoriságokból számolhatók;
   - **több teljes könyv címkézése** (`QWEN_RUN = ["evaltest"]`): most csak a Baskervilles és az
     Anne teljes, a többi könyvből a gold szegmensek vannak, ezért a gyakoriságok tájékoztató
     jellegűek.
2. **Negatív valence-nél a háromszög-pad nagyon sötét lehet** (a szűrő 400–1000 Hz). Ha mollban
   nem hallatszanak az akkordok, a szűrő alsó határát kell emelni.
3. **A zenedoboz–harang váltás** valence 0,3 körül hirtelen lehet; ha zavar, a kettő keverése
   (crossfade) jöhet.
4. **A zenedoboz regisztere** (2 oktávval az akkord fölött) és hangereje (−22 dB) még nincs
   véglegesítve.
5. **A morajlás** még szól (tension ≥ 0,2), de a hangolás során háttérbe került; ha nem tesz hozzá
   semmit, kivehető.
6. **A tagek** még nem hatnak a zenére (a terv szerint a továbbfejlesztésben).
7. **CPU-terhelés:** nincs mérve a több új hanggal (polifon zenedoboz, osztinátó).
