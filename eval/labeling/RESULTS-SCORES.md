# Enkóder-pontszámok a címkézéshez – mérési jegyzőkönyv

*Állapot: **a pontozás lefutott (2026-11-25, Kaggle, GPU), kézi címkék még nincsenek.** Ez a [`LABELING_GUIDE.md`](LABELING_GUIDE.md) 1–2. lépése: könyvek, szegmensek, öt enkóder mondatonkénti pontszámai a validation és test könyveken. Az alábbiak **hihetőségi** vizsgálatok, nem pontosságmérés; a pontosságot a 250 gold szegmens kézi címkéi mérik majd (3–6. lépés).*

## Kérdés

1. Működik-e a címkéző folyamat végponttól végpontig (letöltés, szegmentálás a plugin szabályaival, pontozás), és reprodukálja-e a korábbi méréseket?
2. Kézi címkék nélkül mit lehet megállapítani a modellekről: egyeznek-e egymással, hihetőek-e a könyvek profiljai, mérnek-e a dimenziók különböző dolgokat?
3. Mennyire térnek el az eredmények a korábbi, 16 Moby Dick-részletes méréstől ([`RESULTS-SENT.md`](../literary-tone/RESULTS-SENT.md), a `literary-tone-eval` ágon)?

## Adatok

- **Könyvek** ([`books.py`](books.py)): 30 Gutenberg-könyv + a saját Moby Dick EPUB, mindegyik szerzője (és fordítója) 1956 előtt halt meg, így az EU-ban is közkincs. A letöltés után **mind a 31 cím egyezett** a várttal (a Gutenberg-azonosítókat emlékezetből írtuk, ezért ellenőrizzük).
- **Felosztás könyvenként** (egy szerző csak egy részben):
  - train: 22 könyv;
  - validation: Frankenstein, Silas Marner, The Scarlet Pimpernel;
  - test: Moby Dick, The Hound of the Baskervilles, The Phantom of the Opera, Three Men in a Boat, Anne of Green Gables.
  - A test eredetileg a The Adventures of Sherlock Holmes-t tartalmazta a Three Men és az Anne helyett; a csere (2026-11-25, még a pontozás előtt) azért történt, hogy a test ne csak sötét és feszült könyvekből álljon, hanem komikus és meleg hangulatúból is. A Holmes kimaradt (második Conan Doyle; a trainben a szerző mindkét részben szerepelne).
- **Szegmentálás** ([`segment.py`](segment.py)): az `epub.rs` Python-másolata. **A Moby Dicken pontosan egyezik a pluginnal:** 347 szegmens, 215 845 szó, medián 689, min 102, max 1021.
  - A modell bemenetéből kimaradnak a címsorok (egy fejezetcím elárulhatja a hangulatot), a képaláírások és a lábjegyzetjelek; a Gutenberg-licenc, a tartalomjegyzék és az index szegmensei nem kerülnek be.
  - Train könyvenként 120 egyenletesen kiválasztott szegmens; validation és test: minden szegmens, ebből 250 a gold set (100 validation, 150 test, könyvenként egyenlően: 33–34, illetve 30).
  - Összesen 3187 szegmens: train 2098, validation 322, test 767 ([`data/segments.jsonl`](data/segments.jsonl), befagyasztva; [`data/books.json`](data/books.json)).

## Modellek

| Rövid név | Modell (rögzített revízió: [`../common/encoders.py`](../common/encoders.py)) | Kimenet → séma |
|---|---|---|
| pert | `edsi-umd/PERT-EmoPair` | V, A |
| emolit | `lrei/roberta-large-emolit` | T (tension proxy), 38 érzelem → tagek |
| litbert_base | `susurofu/literary-bert-en-base` | V (1–10, ordinális) |
| litbert_large | `susurofu/literary-bert-en-large` | V (1–10, ordinális) |
| fiction_seq | `fpianz/sentiment-fiction-seq` | V = p(pos) − p(neg) |

- A literary-bert ordinális fejét **saját kóddal** valósítottuk meg (`trust_remote_code` nélkül, hogy a modell repójából ne fusson kód). A base modellen a pontszám **pontosan egyezik** a repó saját osztályáéval (4 mondat, pl. 2,0342 vs. 2,0342).
- **Ellenőrzés a SENT-tel** (helyben, CPU-n): 8 Moby Dick-mondaton a PERT és az EmoLit **legfeljebb 0,00001-gyel** tér el a SENT-ben rögzített értékektől ([`data/sanity.json`](data/sanity.json)).
- **Megfigyelt sajátosságok** (a modellekből jönnek, nem a kódunkból):
  - **literary-bert:** a felső küszöbök a tanítás során extrém nagyra nőttek (a 7–9. logit kb. −10²²), így a 8–10. szint elérhetetlen, a pontszám gyakorlatilag 1–8 között mozog. A rangsort nem érinti.
  - **sentiment-fiction-seq:** túlmagabiztos, egyes mondatok gyakran ±0,9 fölötti értéket kapnak (pl. „Call me Ishmael.” +0,998, „It was a grey, quiet morning.” −0,902). A bemenet helyes (a kártya szerint egy mondat; a „seq” csak a tanítóadat-felosztás neve). A kártya maga írja, hogy mondatszintre a sima sentiment-fiction „may be preferable”. A rangalapú összesítéseket és a Spearmant alig érinti.

## Futtatás

- [`labeling.ipynb`](labeling.ipynb) a Kaggle-on (GPU, a pontos típus nincs rögzítve), `RUN = ["gold", "evaltest"]`; helyben a letöltés, a szegmentálás és a SENT-ellenőrzés is lefutott.
- Környezet a Kaggle-on: torch 2.11.0+cu130, transformers 5.20.2 (helyben: 2.14.1, 4.57.6). A Kaggle-on futtatott 2a (SENT-ellenőrzés) és 2b (új modellek sorrendje) cella kimenetét nem rögzítettük; a pontszámok forrása így a helyi ellenőrzésen és a hiánytalan futáson alapul.
- **Lefedettség:** mind az 5 modell mind az 1089 validation + test szegmenst pontozta (38 392 mondat), hiány és duplikátum nélkül. Csonkolt mondat: pert 20 (256 tokenes korlát), literary-bert 5–5, emolit és fiction_seq 1–1.

| Modell | s / szegmens (GPU) | Betöltés (s) | Csúcs RSS (MB) |
|---|---|---|---|
| pert | 0,83–0,84 | 5–6 | ~5200 |
| emolit | 0,38–0,39 | 1 | ~5200 |
| litbert_base | 0,11 | 1,5 | ~5200 |
| litbert_large | 0,38–0,39 | 4 | ~5200 |
| fiction_seq | 0,38–0,39 | 1 | ~5200 |

Összesen kb. **2,1 s / szegmens mind az öt modellel**, az 1089 szegmens kb. 40 perc (gold 9 perc, a többi 31 perc). Ugyanez a laptop CPU-ján kb. 40 s / szegmens, azaz kb. 12–15 óra lett volna. A pontszámok: `data/scores/<modell>.csv` (mondatonként) és `.json` (futási adatok); méretük miatt nincsenek a gitben.

## Módszer

- **Összesítés** (a [`LABELING_GUIDE.md`](LABELING_GUIDE.md) §5 szerint előre rögzítve, a SENT legjobbjai): V = p10, A = p90, T = high (a modell felső kvartilisébe eső mondatok szóaránya); a kvartilis-határok mind az 1089 szegmens mondataiból. Ez a **C1** kombináció (pert V/A, emolit T és tagek). Összevetésül a sima, szóhosszal súlyozott átlag is.
- **Tagek:** EmoLit-érzelmek → tag ideiglenes táblázattal ([`explore.py`](explore.py) `TAG_MAP`); egy tag akkor aktív, ha a szegmens pontszáma a tag összes pontszámának felső negyedébe esik, legfeljebb 3 szegmensenként.
- **Könyvprofilok:** z-pontszámok (0 = átlag, +1 = egy szórással fölötte), könyvenkénti átlag.
- **Összevetés a SENT-tel** ([`compare_moby16.py`](compare_moby16.py)): a SENT 16 részlete mind a Moby Dickben van; mindegyiket ahhoz a szegmenshez rendeltük, amely a részlet kezdetét tartalmazza (16/16 megtalálva), és ugyanazokkal az ideiglenes címkékkel ([`data/moby16_vat.csv`](data/moby16_vat.csv), egy, nem független annotátor) számoltunk Spearman ρ-t.

```bash
python3 explore.py          # könyvprofilok, korrelációk, szélsők, pozíció, valence-modellek → data/scores/explore.md
python3 compare_moby16.py   # összevetés a SENT 16 részletével
```

## Eredmények

### A valence-modellek egyezése (Spearman, 1089 szegmens)

| | litbert_base | litbert_large | fiction_seq |
|---|---|---|---|
| pert (átlag) | +0,90 | +0,90 | +0,89 |
| pert (p10) | +0,81 | +0,79 | +0,88 |
| litbert_base (átlag / p10) | – | +0,95 / +0,89 | +0,86 / +0,83 |

A négy valence-modell erősen egyezik; a literary-bert base és large szinte felcserélhető (+0,95). A p10-en nagyobb az eltérés (0,79–0,89).

### Könyvprofilok (C1, átlagos z-pontszám; a leggyakoribb tagek a szegmensek %-ában)

| Könyv | Rész | n | V (p10) | A | T | Leggyakoribb tagek |
|---|---|---|---|---|---|---|
| baskervilles | test | 80 | +0,04 | −0,30 | −0,32 | fear 22%, mysterious 15%, chaos 15%, ominous 12% |
| greengables | test | 140 | −0,34 | −0,24 | −0,27 | cheerful 31%, melancholic 24%, triumph 22%, calm 21% |
| moby | test | 335 | +0,60 | −0,04 | +0,08 | mysterious 25%, solemn 21%, contemplative 18%, anger 17% |
| phantom | test | 121 | −0,35 | +0,45 | +0,26 | fear 33%, ominous 27%, chaos 26%, mysterious 22% |
| threemen | test | 91 | −0,15 | +0,01 | −0,13 | humorous 40%, anger 33%, cheerful 22%, calm 21% |
| frankenstein | validation | 107 | −0,96 | +0,41 | +0,22 | tender 38%, grief 37%, melancholic 35%, calm 29% |
| pimpernel | validation | 114 | −0,20 | +0,43 | +0,18 | humorous 38%, cheerful 28%, tender 24%, fear 22% |
| silasmarner | validation | 101 | +0,24 | −0,77 | −0,25 | tender 34%, melancholic 24%, solemn 23%, calm 21% |

### Könyvsorrend valence szerint: átlag vs. p10

| Modell, összesítés | Legpozitívabb … legnegatívabb |
|---|---|
| pert, átlag | **greengables +0,38**, moby +0,15, threemen +0,05, silasmarner +0,01, pimpernel −0,10, baskervilles −0,17, phantom −0,22, frankenstein −0,53 |
| pert, p10 | **moby +0,60**, silasmarner +0,24, baskervilles +0,04, threemen −0,15, pimpernel −0,20, **greengables −0,34**, phantom −0,35, frankenstein −0,96 |
| litbert_base, átlag | greengables +0,36, silasmarner +0,10, threemen +0,03, pimpernel 0,00, moby −0,01, baskervilles −0,11, frankenstein −0,20, phantom −0,25 |
| litbert_base, p10 | moby +0,31, baskervilles +0,21, silasmarner +0,13, threemen −0,03, greengables −0,11, phantom −0,14, pimpernel −0,29, frankenstein −0,61 |

Átlaggal a sorrend hihető (az Anne of Green Gables a legpozitívabb, a Frankenstein és a Phantom a legnegatívabb); **a p10 a Moby Dicket teszi a legpozitívabb, az Anne-t az egyik legnegatívabb könyvvé**, mindkét modellnél.

### A dimenziók korrelációja (Spearman)

| | V | A | T |
|---|---|---|---|
| V | +1,00 | −0,49 | −0,46 |
| A | −0,49 | +1,00 | +0,68 |
| T | −0,46 | +0,68 | +1,00 |

Könyveken belül (a könyvenkénti ρ átlaga): V–A −0,52 (−0,66…−0,32), V–T −0,49 (−0,66…−0,19), **A–T +0,62** (+0,45…+0,81).

### Feszültség a könyvön belül (T átlagos z-pontszáma ötödönként)

| Könyv | 1. | 2. | 3. | 4. | 5. |
|---|---|---|---|---|---|
| baskervilles | −0,66 | −0,58 | −0,11 | −0,07 | −0,21 |
| greengables | −0,38 | −0,09 | −0,25 | −0,35 | −0,29 |
| moby | +0,10 | +0,04 | −0,12 | −0,24 | **+0,61** |
| phantom | −0,26 | +0,21 | **+0,80** | +0,10 | +0,44 |
| threemen | +0,13 | −0,27 | +0,21 | −0,13 | −0,59 |
| frankenstein | −0,73 | +0,38 | −0,27 | +0,73 | **+1,00** |
| pimpernel | −0,09 | −0,14 | −0,01 | +0,33 | **+0,78** |
| silasmarner | −0,49 | −0,03 | −0,45 | −0,11 | −0,18 |

### Szélsőséges szegmensek (kivonat; a teljes lista: `data/scores/explore.md`)

- **Legalacsonyabb arousal:** a Moby Dick bálnaosztályozó fejezetei (`moby-0087`, `moby-0089`) és a Phantom függeléke az Operaházról (`phantom-0124`, `-0125`): leíró, ismeretterjesztő próza. Hihető.
- **Legmagasabb arousal:** a csónakos üldözés a Moby Dickben (`moby-0175`, „Haul in—haul in!”), a Phantom katasztrófája (`phantom-0061`), Anne kirohanása Mrs. Lynde ellen (`greengables-0031`). Hihető.
- **Legalacsonyabb valence:** Frankenstein a koporsónál (`frankenstein-0086`), Justine pere (`-0040`), Anne búcsúzása (`greengables-0077`). Hihető.
- **Legmagasabb tension:** Ahab monológja a halálról (`moby-0292`), Starbuck a főárbócnál (`moby-0106`), Starbuck a muskétával (`moby-0308`): komor, vészjósló, de részben inkább ünnepélyes, mint feszült. **Hibás:** a matrózok mulatozása (`moby-0109`, „SICILIAN SAILOR”) is az első öt között van, suspense/triumph/cheerful tagekkel.
- **Legalacsonyabb tension:** a Baskervilles újságcikke Sir Charles haláláról (`baskervilles-0010`) és a kandalló melletti zárójelenet (`-0080`), Frankenstein családi háttere (`-0013`, `-0014`). Többnyire hihető.

### Összevetés a SENT-tel (16 Moby Dick-részlet, ugyanazok az ideiglenes címkék; zárójelben a SENT)

| Modell | Dim | átlag | p10 | p90 | −low | high |
|---|---|---|---|---|---|---|
| pert | valence | +0,47 (+0,50) | +0,66 (+0,43) | +0,02 (+0,05) | **+0,88** (+0,73) | +0,09 (+0,30) |
| litbert_base | valence | +0,28 | +0,52 | +0,10 | +0,40 | +0,14 |
| litbert_large | valence | +0,34 | +0,75 | +0,02 | +0,51 | +0,08 |
| fiction_seq | valence | +0,52 | +0,61 | +0,17 | +0,57 | +0,13 |
| pert | arousal | +0,74 (+0,62) | +0,59 (+0,31) | +0,79 (+0,83) | +0,52 (+0,24) | +0,82 (+0,71) |
| emolit | tension | +0,73 (+0,57) | +0,09 (+0,18) | +0,79 (+0,57) | +0,51 (+0,39) | +0,73 (+0,67) |

16 részletnél a ρ bizonytalansága kb. ±0,3, így a ±0,1–0,2-es eltérések zajnak tekintendők.

## Értékelés

1. **A folyamat megbízható.** A szegmentálás egyezik a pluginnal, a 31 könyv helyes, a PERT/EmoLit reprodukálja a SENT-et, a literary-bert saját megvalósítása egyezik a repóéval, a pontozás hiánytalan. A Kaggle GPU-ja kb. 17-szer gyorsabb a laptopnál.
2. **A Moby Dicken az új mérés megerősíti a SENT-et.** Ugyanazokon a részleteken ugyanazokkal a címkékkel nagyjából ugyanazok (néhol jobbak) a ρ-k. Az új valence-modellek itt nem jobbak a PERT-nél.
3. **A könyvek között viszont a Moby Dicken választott összesítések gyengébbek:**
   - **Valence, p10:** a Moby Dicken jó (+0,66), a könyvek között fordított sorrendet ad. A p10 azt méri, *van-e* a szegmensben néhány nagyon negatív mondat; ez a párbeszédes, érzelmileg hullámzó könyveket (Anne, 65% párbeszéd) bünteti, a leíró prózát (Moby Dick) jutalmazza. Az átlaggal a sorrend hihető. Ugyanez a literary-bertnél is, tehát az összesítésből jön, nem egy modellből.
   - **Tension (EmoLit):** a Moby Dicken +0,73, de lényegében **érzelmi intenzitást** mér (fear, nervousness, anger szavak), nem feszültséget. A Baskervilles, egy feszültségre épülő regény, az egyik legnyugodtabb könyv lett, és a tetőpontja (5. ötöd) sem emelkedik; a feszültsége a cselekményből jön, nem érzelmi szavakból. A mulatozó matrózok jelenete az öt legfeszültebb között van.
4. **Az arousal és a tension nagyrészt ugyanazt méri** (könyveken belül +0,62), és mindkettő a negatív valence-szel jár együtt (kb. −0,5). A C1 így közelítőleg két független dimenziót ad, nem hármat; a zenei leképezésnek viszont épp a „nyugodt, de feszült” és a „zajos, de biztonságos” helyzetek szétválasztására lenne szüksége.
5. **Ami működik:** a feszültség a könyvek vége felé nő (Frankenstein −0,73 → +1,00, Pimpernel → +0,78, Moby Dick → +0,61), a leíró és az akciós szakaszok arousalja jól elválik, a tagek nagyjából illenek a könyvekhez (Phantom: fear/ominous, Frankenstein: grief/melancholic, Three Men: humorous 40%).
6. **Ami nem:** az irónia szó szerint (Three Men: 33% „anger” a komikus zsörtölődésből); a fear-családba tartozó tagek (fear, ominous, suspense, chaos) a közös EmoLit-érzelmek miatt nem válnak el; nem történeti háttéranyag (a Phantom függeléke) is bekerült a szegmensek közé (gold set-be nem).
7. **Következmény:** a modellek érzelmi szavakat ismernek fel, nem a jelenet hangulatát. A korábbi kísérletek ugyanezt mutatták egy könyvön, most nyolcon látszik. Várhatóan a valence és az arousal használható, a tension gyenge lesz a kézi címkékhez mérve.

## Bizonytalanságok

- **Nincs pontosságmérés.** A könyvprofilok hihetősége saját várakozásokon alapul (a könyvek ismert hangulatán); a gold set kézi címkéi döntenek.
- **A SENT-összevetés** egy könyv, 16 részlet, egy annotátor ideiglenes címkéi; a szegmens nem ugyanaz a szöveg, mint a SENT-részlet; az összesítéseket ugyanezen az adaton választottuk (illesztés).
- **A tag-leképezés** saját, kézzel írt, ideiglenes táblázat; a tagek eloszlását nagyrészt a felső negyedes szabály határozza meg.
- **A Kaggle-cellák (2a, 2b) kimenete** nincs rögzítve; a Kaggle eltérő torch/transformers verzióval futott.

## Következő lépések

- **Kézi címkék** a 250 gold szegmensre (vak lap, véletlen sorrendben), V/A/T és egy domináns hangulatcsoport; a tag-lista csökkentése (16 → 5–7 zeneileg eltérő csoport) a címkézés előtt eldöntendő.
- **Kiértékelés:** C1–C4 a kézi címkékhez mérve, **az átlagot és a p10-et is** jelentve; a ChatGPT/Claude ellenőrzés referenciaként.
- **Tension:** ha a kézi címkékhez mérve is gyenge, más forrás kell (más modell, külön suspense-jel, vagy több kézi címke).
- **3. fázis** (a train könyvek pontozása) csak a nyertes kombináció modelljeivel.
