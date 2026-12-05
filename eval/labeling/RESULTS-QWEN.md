# Qwen3-4B a gold szegmenseken – mérési jegyzőkönyv

*Állapot: **lefutott (2026-12-05, Kaggle, Tesla T4).** A plugin elemzője (Qwen3-4B-Instruct-2507, Q4_K_M GGUF, llama.cpp, a 4. prompt) ugyanazon a 250 gold szegmensen, amelyet az enkóderek pontoztak ([`RESULTS-SCORES.md`](RESULTS-SCORES.md)). Kézi címkék még nincsenek, ezért ez **hihetőségi és egyezési** vizsgálat, nem pontosságmérés.*

## Kérdés

1. Használható-e a Qwen3-4B a könyvek előre címkézésére (sebesség, hibák, a válaszok érvényessége)?
2. Kézi címkék nélkül hihetőek-e a kimenetei: a skálák kihasználása, a könyvprofilok, a feszültség íve a könyvön belül, a tagek?
3. Mennyire egyezik az enkóderekkel, és ott tér-e el tőlük, ahol azok bizonyítottan hibáztak (EmoLit tension: Baskervilles, irónia)?

A háttér: a Qwen3-4B az appban, a fejlesztői környezet mellett nem fér el a memóriában (lásd a `mood-analysis` ágat). A döntés (2026-12-05): a zenei munkához a könyveket **előre**, az appon kívül címkézzük a Qwennel, és az app a cache-ből olvas. Ehhez kellett tudni, hogy a Qwen kimenete jobb-e az enkóderekénél.

## Beállítás

- **Szegmensek:** a befagyasztott [`data/segments.jsonl`](data/segments.jsonl) 250 gold szegmense (validation: Frankenstein, Silas Marner, Scarlet Pimpernel; test: Moby Dick, Baskervilles, Phantom, Three Men in a Boat, Anne of Green Gables). A Kaggle a repóból vette; a fájl tartalma egyezik a helyivel (csak a sorvégek mások).
- **Bemenet:** a szegmens bekezdései szóközzel összefűzve, címsorok nélkül, azaz pontosan az, amit az enkóderek kaptak.
- **Kérés:** [`qwen_score.py`](qwen_score.py), ugyanaz, mint a plugin `LlamaCppAnalyzer`-é: a 4. prompt és séma, `temperature 0`, `max_tokens 300`, seed 42; érvénytelen válasznál seed 43, majd 44.
- **Szerver:** llama.cpp `llama-server`, CUDA 13.0, forrásból fordítva a [`labeling.ipynb`](labeling.ipynb) 3a celláiban (`GGML_CUDA_NO_VMM=ON`, `sm_75`), a 2026-12-05-i `main` ág (a pontos commit a notebook naplójában). `-c 3072` (az app 2048-a helyett: a leghosszabb gold szegmens 1469 szó), `-ngl 99`, egy GPU.
- **Modell:** `unsloth/Qwen3-4B-Instruct-2507-GGUF`, `Qwen3-4B-Instruct-2507-Q4_K_M.gguf`, ugyanaz a fájl, mint a laptopon.
- A GPU és a CPU 0 hőmérsékleten is adhat kissé eltérő választ; a laptopos mérésekkel ezért nem bitre azonos.

**Elemzés:** [`compare_qwen.ps1`](compare_qwen.ps1) (PowerShell, mert a gépen nem volt Python), a teljes kimenet `data/scores/compare_qwen.txt` (gitignore-olva, a szkripttel újra előállítható). Az enkóder-pontszámokat szegmensenként ugyanúgy összesíti, mint az [`../common/aggregate.py`](../common/aggregate.py) (szóhosszal súlyozott átlag, p10, p90, −low, high; a kvartilis-határok mind az 1089 pontozott szegmens mondataiból). Spearman ρ az 1–5 egész skálákon, holtversennyel (átlagrang).

## Eredmények

### Futás

| | |
|---|---|
| Értékelt szegmens | **249 / 250** |
| Újrapróbálás | 2 (pimpernel-0041, phantom-0111; mindkettő a 43-as seeddel érvényes lett) |
| Sikertelen | 1: **moby-0120** (295 szó, a 42. fejezet eleje: „HIST! Did you hear that noise, Cabaco?”). Mindhárom válasz megérkezett, de egyik sem ment át a validáláson; az ok a notebook naplójában van, a szerver naplójában nincs hiba. |
| Idő szegmensenként | **medián 2,5 s**, max 3,9 s (bemenet ~1700 token/s, kimenet ~45 token/s); a 250 szegmens kb. 10 perc. A laptop CPU-ján ugyanez 50–100 s / szegmens. |

### A skálák kihasználása (249 szegmens)

| | 1 | 2 | 3 | 4 | 5 | átlag | szórás |
|---|---|---|---|---|---|---|---|
| valence | 14 | 86 | 65 | 76 | 8 | 2,91 | 1,00 |
| arousal | **0** | 37 | 86 | 114 | 12 | 3,41 | 0,80 |
| tension | 21 | 57 | 37 | 106 | 28 | 3,25 | 1,17 |

- A valence és a tension az **egész skálát** használja; mindkettő kétpúpú (2 és 4 körül), a 3-as „semleges” ritkább.
- **Az arousal felfelé tolódott:** 1-es egyszer sem fordul elő, a 4-es a leggyakoribb. A „csendes, elmélkedő” (2) szakaszok is gyakran 3-at kapnak.

### A dimenziók korrelációja (Spearman)

| | összes | könyveken belül (átlag, terjedelem) | enkóderek (C1, [`RESULTS-SCORES.md`](RESULTS-SCORES.md)) |
|---|---|---|---|
| V–A | −0,29 | −0,23 (−0,45…+0,04) | −0,52 |
| V–T | −0,62 | −0,60 (−0,74…−0,41) | −0,49 |
| A–T | **+0,68** | **+0,60** (+0,33…+0,77) | +0,62 |

- A Qwennél a **valence és az arousal nagyrészt független** (az enkódereknél −0,52 volt).
- **Az arousal és a tension a Qwennél is erősen együtt jár** (+0,60 könyveken belül, ugyanannyi, mint az enkódereknél). Mivel két egészen különböző módszer adja ugyanezt, ez valószínűleg nagyrészt a szövegek tulajdonsága (a feszült jelenetek mozgalmasak is), nem csak a modell hibája.

### Könyvprofilok (átlag az 1–5 skálán; a leggyakoribb tagek a szegmensek %-ában)

| Könyv | Rész | n | V | A | T | Leggyakoribb tagek |
|---|---|---|---|---|---|---|
| frankenstein | validation | 34 | 2,62 | 3,82 | 3,71 | melancholic 71%, suspense 62%, grief 29%, contemplative 29% |
| silasmarner | validation | 33 | 2,91 | 3,03 | 2,85 | melancholic 64%, suspense 45%, tender 39%, contemplative 36% |
| pimpernel | validation | 33 | 2,88 | 3,52 | 3,52 | suspense 82%, mysterious 48%, melancholic 45%, tender 39% |
| moby | test | 29 | 3,00 | 3,52 | 3,38 | mysterious 83%, suspense 66%, melancholic 34%, contemplative 24% |
| baskervilles | test | 30 | 2,73 | 3,70 | **3,87** | suspense 93%, mysterious 90%, melancholic 40%, ominous 23% |
| phantom | test | 30 | 2,60 | 3,60 | 3,80 | suspense 77%, mysterious 67%, melancholic 47%, fear 33% |
| threemen | test | 30 | 3,20 | 3,00 | 2,50 | melancholic 50%, contemplative 47%, humorous 43%, mysterious 43% |
| greengables | test | 30 | **3,40** | 3,03 | 2,37 | melancholic 77%, tender 60%, contemplative 47%, suspense 33% |

- **Valence-sorrend:** Anne (3,40) > Three Men (3,20) > Moby Dick > Silas Marner > Pimpernel > Baskervilles > Frankenstein (2,62) ≈ Phantom (2,60). Hihető, és megegyezik azzal, amit a PERT **átlaga** adott (a p10 fordított sorrendet adott, lásd [`RESULTS-SCORES.md`](RESULTS-SCORES.md)).
- **Tension-sorrend:** **Baskervilles (3,87)** > Phantom (3,80) > Frankenstein (3,71) > Pimpernel (3,52) > Moby Dick (3,38) > Silas Marner (2,85) > Three Men (2,50) > Anne (2,37). Ez pontosan az a sorrend, amelyet az EmoLit nem adott meg: ott a Baskervilles az egyik legnyugodtabb könyv volt.

### Feszültség a könyvön belül (a T átlaga ötödönként; zárójelben a szegmensek száma)

| Könyv | 1. | 2. | 3. | 4. | 5. |
|---|---|---|---|---|---|
| frankenstein | 3,33 (6) | 3,13 (8) | 3,14 (7) | 4,43 (7) | **4,67** (6) |
| silasmarner | 2,83 (6) | 3,86 (7) | 2,13 (8) | 2,29 (7) | 3,40 (5) |
| pimpernel | 2,57 (7) | 3,29 (7) | 3,71 (7) | 3,83 (6) | **4,33** (6) |
| moby | 3,83 (6) | 2,80 (5) | 3,17 (6) | 3,14 (7) | **4,00** (5) |
| baskervilles | 3,20 (5) | 4,00 (7) | 4,00 (6) | 3,86 (7) | **4,20** (5) |
| phantom | 2,67 (6) | 4,00 (6) | 3,86 (7) | **4,67** (6) | 3,80 (5) |
| threemen | 3,00 (6) | 2,67 (6) | 2,14 (7) | 2,50 (6) | 2,20 (5) |
| greengables | 2,00 (6) | 2,33 (6) | 2,43 (7) | 2,33 (6) | 2,80 (5) |

- A feszültségre épülő könyvekben a T **a vége felé nő**: Frankenstein 3,3 → 4,7, Pimpernel 2,6 → 4,3, Baskervilles 3,2 → 4,2 (az EmoLitnél a Baskervilles vége nem emelkedett), a Phantom csúcsa a 4. ötödben van (4,7).
- A Silas Marnernél a 2. ötöd emelkedik ki (3,86); hogy ez melyik jelenet, a szegmensek elolvasásával ellenőrizendő. A komikus és a meleg könyv (Three Men, Anne) végig alacsony.
- Ötödönként csak 5–8 szegmens van, ezért ezek az átlagok zajosak (±0,4–0,5).

### Tagek

- Minden szegmens **pontosan 3** taget kapott (a séma 1–3-at enged): a modell mindig kitölti a maximumot.
- Gyakoriság (249 szegmens): suspense 154 (62%), melancholic 134 (54%), mysterious 116 (47%), tender 78, contemplative 69, fear 42, grief 37, cheerful 32, humorous 26, ominous 24, calm 13, solemn 12, anger 4, chaos 4, triumph 2, **violence 0**.
- **Három gyűjtőtag:** a suspense, a melancholic és a mysterious szinte minden könyvben az élen van; a „melancholic” még az Anne szegmenseinek 77%-ában és a Three Men 50%-ában is szerepel.
- A ritka tagek viszont jó helyen vannak: a humorous a Three Men 43%-ában (az EmoLit ott 33% „anger”-t adott), a tender az Anne-ben, a grief a Frankensteinben.

### Indoklások

- Medián 23 szó, max 62; **176 / 249 hosszabb a kért 20 szónál** (68 a 25-nél). A 400 karakteres séma-korlát miatt ez csak a kimeneti tokenek számát növeli (~85–95 token), a pontszámokat nem rontja.

### Egyezés az enkóderekkel (Spearman, 249 közös szegmens)

| Enkóder | Qwen-dimenzió | átlag | p10 | p90 | −low | high |
|---|---|---|---|---|---|---|
| pert V | valence | **0,67** | 0,45 | 0,49 | 0,49 | 0,55 |
| litbert_large V | valence | **0,67** | 0,50 | 0,49 | 0,56 | 0,58 |
| litbert_base V | valence | 0,63 | 0,46 | 0,50 | 0,51 | 0,55 |
| fiction_seq V | valence | 0,63 | 0,48 | 0,44 | 0,50 | 0,54 |
| pert A | arousal | 0,47 | 0,14 | 0,54 | 0,23 | **0,57** |
| emolit T | tension | 0,49 | 0,10 | 0,42 | 0,25 | 0,41 |

Könyveken belül (a könyvenkénti ρ átlaga): valence ~ pert átlag **0,65** (0,45…0,87), arousal ~ pert p90 0,54, tension ~ emolit átlag 0,50 (0,22…0,78), tension ~ emolit high 0,43 (0,13…0,68).

- **Valence:** jó egyezés minden valence-modellel (0,63–0,67), mindig az **átlaggal** a legjobb. Ez megerősíti, hogy a p10 (a Moby Dicken választott összesítés) nem jó választás.
- **Arousal, tension:** közepes egyezés (0,4–0,57).
- A legnagyobb **tension-eltérések** jellemzően ott vannak, ahol az EmoLit ismerten hibázik: a komikus szakaszok (threemen-0009, threemen-0046, phantom-0016 „playful irony … at the absurdity of the ghost”) a Qwennél T1–2, az EmoLitnél a felső harmadban (érzelmi szavak, irónia). A Qwen fordított irányú eltérései: frankenstein-0017 (egzisztenciális rettegés, T5) és frankenstein-0020 (Victor lelkes elszántsága, V5 A4 **T5**). Az utóbbi valószínűleg a Qwen hibája: az intenzitást feszültségnek veszi.
- A legnagyobb **valence-eltérések** (pimpernel-0059, phantom-0004, phantom-0066, moby-0042, moby-0254, threemen-0009) vegyes hangulatú szakaszok; az indoklások alapján a Qwen az összhatást értékeli (pl. „restrained affection” → V4, ahol a PERT a szomorú mondatok miatt alacsony). Hogy melyiknek van igaza, csak a szöveg elolvasásával (kézi címkével) dönthető el.

### Szélsőséges szegmensek (kivonat)

- **Legmagasabb tension:** baskervilles-0028 (a láp, a szökött fegyenc), -0066 (Sir Henry „halála”), -0076 (a kutya támadása), frankenstein-0026 (a teremtmény életre kelése, V1 A5 T5). Hihető.
- **Legalacsonyabb tension:** frankenstein-0029, -0032 (családi melegség, természet, barátok), greengables-0018, -0041. Hihető.
- **Legalacsonyabb arousal:** baskervilles-0010 (az újságcikk Sir Charles haláláról), -0026, greengables-0037, -0060. Hihető (az enkóderek is a leíró részeket tették ide).

## Értékelés

1. **Az előre címkézés a GPU-n gyakorlatilag ingyenes:** 2,5 s / szegmens, 249 / 250 érvényes válasz, 2 újrapróbálás. Egy teljes könyv (pl. a Moby Dick 347 szegmense) kb. 15 perc a Kaggle T4-en.
2. **A tension a Qwennél működik, az EmoLitnél nem:** a könyvek sorrendje hihető (Baskervilles, Phantom, Frankenstein a legfeszültebb; Anne, Three Men a legnyugodtabb), és a feszültség a regények tetőpontja felé nő. Az enkóderek legnagyobb hibáit (a Baskervilles nyugodt, a komikus részek feszültek) a Qwen nem követi el.
3. **A valence-ben a Qwen és az enkóderek egyeznek** (ρ ≈ 0,65), a könyvsorrend is hihető. Itt a Qwen előnye kisebb: a gyorsabb és kisebb enkóderek (az átlaggal összesítve) hasonló jelet adnak.
4. **Az arousal felfelé tolódik** (nincs 1-es, a 4-es a leggyakoribb). A zenei leképezésnél ezt a skála eltolásával (pl. 2–5 → 0–1) kell kezelni, vagy a következő promptban jobb horgonyokkal.
5. **Az arousal és a tension erősen összefügg** (+0,60), ugyanúgy, mint az enkódereknél. A zenei leképezésnek ezért nem szabad két független tengelynek tekintenie őket: a ritmusrétegek az arousalt, a fenyegető rétegek a tensiont kövessék, és a kettő együtt mozgása várható.
6. **A tagek gyengék:** mindig 3 van, és a suspense / melancholic / mysterious gyűjtőkategória. A ritka tagek (humorous, tender, grief, fear) jó helyen vannak, de az első zenei változat **csak a V/A/T-t** használja; a tag-listát a zenei leképezéssel együtt kell újragondolni (pl. 5–7 csoport, „legfeljebb 3, csak ha egyértelmű”).
7. **Ismert Qwen-hiba:** az intenzív, de nem veszélyes szakaszok (lelkesedés, elszántság) magas tensiont kaphatnak (frankenstein-0020).

**Döntés:** a zenei prototípushoz a **Qwen3-4B címkéi** kellenek (előre, GPU-n címkézve), a 4. prompttal változatlanul, hogy az eredmények összevethetők maradjanak. Az enkóderek a dolgozatban összehasonlítási alapként szerepelnek.

## Bizonytalanságok

- **Nincs pontosságmérés.** A „hihető” saját várakozáson (a könyvek ismert hangulatán és cselekményén) alapul; a gold set kézi címkéi döntenek majd.
- **Kis minták:** könyvenként 29–34 szegmens, ötödönként 5–8; a könyvenkénti ρ-k bizonytalansága kb. ±0,3.
- **Holtversenyek:** a Qwen 1–5 egész skálái sok azonos rangot adnak, ami a Spearman ρ-t lefelé torzíthatja.
- **GPU vs. CPU:** a Kaggle-futás nem bitre azonos az app (CPU) kimenetével; ugyanaz a modellfájl és prompt, de más hardver és más llama.cpp-verzió.
- **A moby-0120 hibájának oka** nincs rögzítve (a notebook naplója tartalmazza).

## Következő lépések

- **A teljes validation + test (kb. 1090 szegmens) címkézése** (`QWEN_RUN = ["evaltest"]`, kb. 45 perc a T4-en). Ez a **teljes Moby Dicket** is lefedi, így a zenei prototípus végigjátszhatja a könyvet a Qwen címkéivel.
- A moby-0120 hibájának megnézése a notebook naplójában.
- Kézi címkék (vagy legalább páros összehasonlítások) a gold set egy részére, a tension pontosságának méréséhez.
- Egy későbbi prompt-változat (5.) csak a zenei leképezés után: arousal-horgonyok, „legfeljebb 3 tag, csak ha egyértelmű”, a tension elválasztása az intenzitástól. Új `prompt_version`-nel, mert a cache kulcsa ezt is tartalmazza.
