# Zenei rész – terv

*Tervezet, 2026-12-05. A CLAUDE.md 4–5. mérföldkövét (stem-keverés) váltja, elfogadás után oda is bekerül.*

## 1. Döntés röviden

A zene **nem előre felvett stemekből** szól, hanem **valós időben, szabályokból generálódik** a frontendben
(**Tone.js**, Web Audio), egy kicsi, olvasótól és Taurtól független csomagban (`packages/music-engine`).
Az alapstílus **ambient** (pad, drone, lassú arpeggio, sok zengés); magas arousalnál és tensionnél
pulzussal, sűrűbb ritmussal **cinematic underscore** felé mozdul.

A motor egyetlen bemenete a meglévő hangulatvektor: `setMood({ valence, arousal, tension })`.
Minden későbbi fejlesztés (jobb hangszerek, tagek, rendező logika, AI-klipek) ugyanez mögé kerül.

## 2. Miért ez az irány

| Szempont | Szabályalapú generatív (választott) | Stemek | Track-könyvtár | AI-klipek előre (Kaggle) |
|---|---|---|---|---|
| Folytonos V/A/T vezérlés | igen, paraméterenként | csak hangerő | nem (csak váltás) | nem (klipenként) |
| Asset / licenc | nincs | stemek kellenek | trackek kellenek | modell-licenc, nagy fájlok |
| Gyors első változat | igen | a beszerzésen múlik | igen | lassú pipeline |
| Android, offline, memória | jó | jó | jó | jó (de sok MB) |
| Hangminőség | egyszerű (javítható) | jó | jó | jó |

- **Az ambient illik az olvasáshoz:** nem von el figyelmet (nincs dallam- vagy ütemközpont), és a lassú
  textúrák elfedik a hangulatváltást, ami a néhány percenként változó szegmenseknél fontos.
- **Megbocsátó stílus:** egyszerű szabályokkal is elfogadhatóan szól, nem kell hozzá zeneszerzés.
- **A dolgozatban jól leírható:** a szabályok (V → hangnem, A → tempó, T → disszonancia) explicit
  leképezések, amelyek a zenei érzelemkifejezés irodalmához köthetők.
- **A gyenge pont:** az akciójelenetek; erre szolgál a magas A/T-nél bekapcsoló pulzus és ritmus.

## 3. Kapcsolódás a meglévőhöz

```
Foliate relocate → adapter-foliate → report_location → epub.rs (Locator → szegmens)
   → worker.rs (cache: segment_analysis)  ← ÚJ: előre címkézett import (1. lépés)
   → ÚJ: soundtrack://mood-changed event (2. lépés)
   → ÚJ: guest-js onMoodChanged → packages/music-engine setMood() (3–4. lépés) → hang
```

- **Változatlan marad:** az adapter, a Locator → szegmens leképezés, az elemzés és a cache, a
  `MoodVector` mint határ a szöveg és a zene között (4. alapelv), a 8. alapelv (csak a `lib.rs` és a
  `commands.rs` importálhat `tauri`-t).
- **Elmarad:** stem-szett beszerzés, stem-szinkron, `assets/stems/<set>/mapping.json` (a leképezés
  később a motor saját configjába kerül), a `kira` / Web Audio döntés (Web Audio lett).
- **Az első változatban nincs Rust oldali rendező (`director.rs`):** a simítást a motor végzi
  (paraméter-rámpák, ütemhatáron váltás). A rendező a továbbfejlesztésnél jön (6. fejezet).

## 4. Lépések

### 0. lépés – Hangpróba a WebView-ban (fél nap)

- **Miért:** mielőtt bármi épül rá, ki kell zárni, hogy a WebView nem ad hangot, vagy a zene akad,
  amikor az olvasó dolgozik (lapozás, fejezet renderelése). A fejlesztés 2026-12-05 óta natív Windowson
  folyik (WebView2, Chromium), így a WSL/WebKitGTK GStreamer-gondja nem áll fenn.
- **Teendő:** a forkban ideiglenes, csak DEV módú tesztpanel (`src/AudioTest.tsx`): „Beep” és
  „Full load” (a tervezett motor összes hangja zengéssel, 112 BPM), állítható `lookAhead`, és a késve
  ütemezett hangok számlálója (`late`, `max late`). A hang csak kattintásra indulhat (`Tone.start()`,
  autoplay-szabály).
- **Kész, ha:** szól a hang, és teljes terhelés mellett, gyors lapozás és ugrálás közben (`lookAhead`
  0,1 s) sem pattog, és a `late` 0 vagy közel 0. A próbakód nem kerül commitba.
- **Eredmény (2026-12-05): kész ✅.** Windows, WebView2: szól, nem pattog; `sampleRate` 48 kHz,
  base latency 10 ms. Teljes terhelés alatt könyv nélkül 909 eseményből 0 késett, és megnyitott
  könyvvel, gyors lapozás és fejezetugrások közben sem volt késés vagy hallható akadás. A
  sebesség tehát nem kockázat. A CPU-terhelést nem mértük (Androidhoz és gyenge gépekhez érdekes).
  A tesztpanel kikerült a forkból.

### 1. lépés – Előre címkézett hangulat a cache-ben (1–2 nap)

- **Miért:** nélküle nem szól semmi: a Qwen3-4B a laptopon szegmensenként perceket fut, és a dev
  környezettel együtt nem fér el a memóriában. A 2026-12-05-i döntés szerint a könyveket GPU-n előre
  címkézzük, az app a cache-ből olvas.
- **Teendő:**
  1. **A két demókönyv** teljes címkézése a Kaggle-on: *The Hound of the Baskervilles*
     (Gutenberg 2852) és *Anne of Green Gables* (Gutenberg 45), lásd 5. lépés. Eszköz:
     [`qwen_score.py`](../eval/labeling/qwen_score.py) (`labeling.ipynb` 3. rész). Eddig csak a gold
     szegmensek (könyvenként 30) készültek el; mindkét könyv a test részben van, így a
     `QWEN_RUN = ["evaltest"]` lefedi őket (a validation/test többi könyvével együtt kb. 1089 szegmens,
     kb. 45 perc a T4-en), vagy szűkíthető a két könyvre (220 szegmens, kb. 10 perc). Kimenet:
     `data/scores/<name>.csv` (szegmensenként V, A, T, tagek, indoklás).
     - A [`segments.jsonl`](../eval/labeling/data/segments.jsonl) csak az `eligible` szegmenseket
       tartalmazza (Baskervilles 80/91, Anne 140/149; a Gutenberg-licenc és a tartalomjegyzék kimarad).
       Ezeknél az appban nincs hangulat; a zene az előzőn marad (7. fejezet, 1. kérdés).
     - **Az EPUB fájlok:** az appban megnyitott példányok a `C:\Users\anna\Documents\uni\msc\01\onlab\books`
       mappában vannak (`Hound_of_the_Baskervilles.epub`, `Anne_of_Green_Gables.epub`; EPUB3,
       `dcterms:modified` 2026-11-02, ill. 2026-10-01). Hogy a `segments.jsonl` szegmentálása
       (a 2026-11-25-i Kaggle-letöltésből) egyezik-e velük, azt az import ellenőrzése dönti el
       (könyvenként 91, ill. 149 szegmens, 62 309, ill. 105 549 szó a `books.json` szerint). Ha nem
       egyezik, a `segments.jsonl` két könyvét ezekből a fájlokból kell újragenerálni, és azokat címkézni.
  2. Import eszköz a plugin crate-ben (Rust, pl. `src/bin/import_labels.rs`): beolvassa az EPUB-ot
     az `epub.rs`-sel (hash = `bookId`, szegmensek, szakasz és offsetek), a CSV sorait `seg_index`
     szerint párosítja, és a `store.rs`-sel a `segment_analysis` táblába írja
     (`SEGMENTER_VERSION`, `PROMPT_VERSION`, és a `model_id` **pontosan** az, amit a
     `LlamaCppAnalyzer::model_id()` ad, alapértelmezésben `qwen3-4b-instruct-2507-q4_k_m`, különben
     a worker nem találja). Ehhez az `epub` és a `store`
     modult (vagy egy `pub fn import_labels`-t) elérhetővé kell tenni a bin számára.
  3. Ellenőrzés importkor: a szegmensszám (Baskervilles: 91, Anne: 149) és a szegmensenkénti
     szószám egyezzen a CSV `words` oszlopával; eltérésnél hiba, nem csendes import.
  4. Egyszeri próba az appban mindkét könyvvel: lapozáskor a Locator → szegmens `via=Exact` legyen,
     `href`-eltérés (`WARNING`) nélkül. Eddig ezt csak a Moby Dicken ellenőriztük.
- **Kapcsolódás:** a Python szegmentáló ([`segment.py`](../eval/labeling/segment.py)) a plugin
  szabályait másolja, ezért a `seg_index` egyezik; az ellenőrzés ezt garantálja.
- **Buktató:** a `bookId` a fájltartalom hash-e, ezért **ugyanazt az EPUB fájlt** kell importálni,
  amit az appban megnyitunk.
- **Kész, ha:** `llama-server` nélkül, lapozáskor a konzolon `analysis #N via=cache …` jelenik meg.
- **Eredmény (2026-12-06): kész ✅.**
  - **Címkézés:** a Kaggle T4-en (`labeling.ipynb`, `QWEN_SEGMENTS = "demo_segments.jsonl"`) 220/221
    érvényes, 2,4 s/szegmens, 9 perc. Kimenet: `data/scores/qwen3-4b-demo.csv`.
  - **Hiányzó címke:** a `baskervilles-0059` (11. fejezet, Laura Lyons vallomása) mindhárom seeddel
    hibás maradt; a zene ott az előző hangulaton marad. Később pótolható egy helyi futtatással (a
    gép RTX 5060-ján).
  - **Import:** Baskervilles 79, Anne 141 szegmens. A plugin szegmentálása mindkét könyvön egyezik a
    Python-változattal (92 = 92, 149 = 149 szegmens, minden címkézett szegmens szakasza és szószáma).
  - **Könyvátlagok (V / A / T):** Baskervilles 2,78 / 3,61 / 3,85; Anne 3,59 / 3,03 / 2,15. Erős a
    kontraszt.
  - **Appban (Windows, `llama-server` nélkül):** minden szöveges locator `via=Exact`, href-eltérés
    nincs, a címkék `via=cache` jönnek. A címke nélküli szegmenseknél (Gutenberg-fejléc,
    tartalomjegyzék) `model server unavailable`, ez várt.
  - **Megfigyelés:** egyes címkék túl feszültek (pl. Anne 1. fejezet: T4 *suspense* egy enyhe
    kíváncsiságra; 12. fejezet: T4 *fear*). Ez a Qwen ismert hajlama (intenzitás → feszültség, lásd
    `RESULTS-QWEN.md`). A leképezés küszöbeit ezért a tényleges eloszlásból érdemes venni
    (percentilisek), nem fix értékekből.

### 2. lépés – Hangulat-event a pluginból (1 nap)

- **Miért:** a worker eredménye ma csak a konzolra megy (`print_analysis`); a frontendnek kell.
- **Teendő:**
  - `worker.rs` (tiszta Rust marad): a `Worker::spawn` kap egy visszahívást
    (`Box<dyn Fn(MoodUpdate) + Send + Sync>`). Hívódik, ha az aktuális szegmens a cache-ben van
    (`request`), és ha egy modell-elemzés az **aktuális** szegmensre ér véget (az előre-elemzett
    következő szegmensre nem).
  - `MoodUpdate` a `models.rs`-ben: `bookId`, `segIndex`, a `MoodVector` (V −1..1, A és T 0..1,
    tagek, confidence), debugra az indoklás.
  - `lib.rs` `setup`: a visszahívás `app.emit("soundtrack://mood-changed", update)`-et hív.
  - `guest-js/index.ts`: `onMoodChanged(cb)` (`listen` a `@tauri-apps/api/event`-ből) és a
    `MoodUpdate` típus.
- **Kész, ha:** a WebView konzolján (DEV `console.debug`) lapozáskor megjelenik a hangulat.
- **Eredmény (2026-12-06): kész ✅.** Megvalósítás: a worker `MoodSink` visszahívást kap, a
  `lib.rs` ebből `soundtrack://mood-changed` eventet küld (`MOOD_CHANGED`), a JS API-ban
  `onMoodChanged(cb)`. A fork `src/soundtrack.ts` DEV módban kiírja:
  `[soundtrack] mood #N via=cache V=… A=… T=… tags=[…]`. Címke nélküli szegmensnél nincs event
  (a zene az előző hangulaton marad, 1. kérdés).
  - **Próba (Anne, Windows):** minden `via=cache` elemzéshez megjött a frontend event, helyes
    átváltással (pl. V2 A3 T3 → −0,50 / 0,50 / 0,50). Szegmensen belüli lapozás nem küld eventet,
    a TOC-ugrás azonnal küld.
  - **Megfigyelés:** könyvnyitáskor két hangulat jöhet egy másodpercen belül (a kezdő pozíció,
    majd az ugrás a mentett helyre). Ezt a motor rámpái elnyelik; később a rendező szűrheti.

### 3. lépés – `packages/music-engine` (3–4 nap, ennek a fele hangolás)

- **Miért:** ez maga a zene. Külön csomag, mint az adapter: nem függ a Taurtól és az olvasótól, így
  önállóan hangolható, és később lecserélhető (pl. AI-klipes motorra).
- **Interfész:** `createMusicEngine()` → `start()`, `stop()` (lecsengéssel), `setVolume(0..1)`,
  `setMood({ valence, arousal, tension })`. Csak `tone` függőség; build lépés nincs, az `exports` a
  `.ts` forrásra mutat (mint az `adapter-foliate`-nél).
- **Hangok (első változat):**
  - **Pad:** négyakkordos loop, lassú felfutás, nagy zengés.
  - **Arpeggio:** az aktuális akkord hangjai, puha szinti vagy FM-zongora.
  - **Drone + zaj:** mély alaphang és szűrt zaj; ez hordozza a feszültséget.
  - **Pulzus:** halk, mély ütés (membrán-szinti), csak magas A/T-nél.
- **Kezdő leképezés** (egy `mapping.ts` táblában, hogy később configba költözhessen):

  | Bemenet | Zenei paraméter | Kezdőérték |
  |---|---|---|
  | valence < −0,3 / −0,3..0,3 / > 0,3 | hangnem és akkordmenet | moll (aeol) / dór / dúr (ión) |
  | valence | regiszter, fényesség | alacsonyabb és tompább negatívnál |
  | arousal 0..1 | tempó | 56 → 112 BPM |
  | arousal | arpeggio sűrűség | félek → negyedek → nyolcadok → tizenhatodok (küszöbök: 0,25 / 0,5 / 0,75) |
  | arousal | pad felfutási ideje | 4 s → 1 s |
  | tension 0..1 | drone és zaj hangereje | −∞ → −6 dB |
  | tension | szűrő-cutoff, tremolo | nyílik, gyorsul |
  | tension > 0,5 | disszonancia | kis szekund vagy tritónusz az akkordban |
  | arousal > 0,6 vagy tension > 0,7 | pulzus | be (negyedek), erősebb A/T-nél nyolcadok |

- **Simítás (a rendező helyett):** a folytonos paraméterek `rampTo`-val 8–10 s alatt váltanak; a
  diszkrét váltások (hangnem, akkordmenet, sűrűségszint, pulzus be/ki) a következő ütemhatáron
  (`Tone.Transport`). A küszöböknél kis hiszterézis, hogy a határ körüli érték ne billegjen.
- **Fejlesztői tesztfelület:** DEV módban három csúszka (V/A/T), amely közvetlenül a `setMood`-ot
  hívja. Így a hangzás könyv és elemzés nélkül hangolható (ez volt a régi terv „kézi csúszkák” lépése).
- **Kész, ha:** a csúszkákkal a négy sarok (nyugodt-pozitív, nyugodt-sötét, feszült-lassú,
  akció) jól megkülönböztethető, és a váltások nem ugranak.

- **Állapot (2026-12-06):** a csomag és a dev oldal kész, a hangzás hangolása folyamatban. A
  hangolási döntések, az indoklásuk és a kért változtatások: [`zene-hangolas.md`](zene-hangolas.md).

### 4. lépés – Bekötés a forkba (1 nap)

- **Teendő** (a „Fork-diff minimális maradjon” szabály szerint ez „a UI felcsatolása”):
  - `hosts/folioreader/package.json`: `"music-engine": "file:../../packages/music-engine"` (és a
    `tone` a csomagon keresztül).
  - `src/soundtrack.ts`: `onMoodChanged(m => engine.setMood(m))`; `onBookClosed` → `engine.stop()`.
  - Egy lejátszás/szünet gomb és hangerő az olvasó fejlécében. A gomb kötelező: a WebView csak
    felhasználói kattintás után indíthat hangot.
- **Kész, ha:** könyvnyitás → lejátszás gomb → lapozásra/ugrásra a zene követi a hangulatot.
- **Állapot (2026-12-09): kész** (fork: `connect-music-engine`). A `src/soundtrack.ts` hozza létre a
  motort (`onMoodChanged` → `setMood`, csak a nyitott könyv hangulata; könyvzáráskor szünet és
  semleges hangulat), a `SoundtrackControl.tsx` a fejlécben: lejátszás/szünet és hangerő-popover
  (a hangerőt megjegyzi, a lejátszást nem). Kattintás után a vezérlő elengedi a fókuszt, hogy a
  nyilak továbbra is lapozzanak. Kipróbálva (Windows, Baskervilles, Anne): lapozásra és ugrásra a
  zene követi a hangulatot, könyvzáráskor elhallgat.

### 5. lépés – Debug nézet és demó (1 nap)

- **Teendő:** DEV módban kis overlay: aktuális szegmens, V/A/T, tagek, indoklás, a motor aktuális
  paraméterei (hangnem, tempó, sűrűség). A dolgozat ábráihoz és a bemutatóhoz is kell.
- **Demókönyvek:** a *The Hound of the Baskervilles* a fő könyv, az *Anne of Green Gables* a
  nyugodt ellenpont.
  - **Miért a Baskervilles, és nem a Moby Dick:** rövid (91 szegmens a 347 helyett), és erős
    kontrasztjai vannak: a Baker Street és az újságcikk a legalacsonyabb arousal, a láp, a szökött
    fegyenc és a kutya támadása a legmagasabb tension. A Qwen szerint ez a legfeszültebb könyv
    (átlagos T 3,87), és a feszültség a tetőpont felé nő (3,2 → 4,2), lásd
    [`RESULTS-QWEN.md`](../eval/labeling/RESULTS-QWEN.md). A Moby Dick hosszú, leíró (cetológiai)
    részei laposak, a tetőpontja a legvégén van.
  - **Miért az Anne:** a legnyugodtabb könyv a címkézett halmazban (T 2,37, a *tender* tag itt
    gyakori). A két könyv közti váltás azt mutatja, hogy a zene könyvenként is más, nem csak
    könyvön belül.
- **Demó-forgatókönyv:**
  1. Baskervilles, 1. fejezet (Baker Street): nyugodt, lassú ambient.
  2. Ugrás (TOC) a lápra (9. fejezet, a fény a lápon, a fegyenc üldözése): sötétebb, sűrűbb textúra.
  3. Ugrás a tetőpontra (14. fejezet, a kutya): feszült, pulzáló, disszonáns.
  4. Könyvváltás: Anne, 1. fejezet: dúr, világos, lassú.

  A konkrét szegmenseket a teljes címkézés után a tényleges V/A/T értékek alapján kell kiválasztani
  (a legkontrasztosabb pontok).

## 5. A kezdeti eredmény

- **Végponttól végpontig működik:** lapozás → szegmens → előre címkézett hangulat (cache) → event →
  generatív zene. Modell nem fut az appban, a gép memóriája elég.
- **Korlátai** (vállaltan):
  - egyszerű szintetizátor-hangzás;
  - a hangulat szegmensenként (kb. 3 percenként) változik, a szegmensen belül nem;
  - a tagek még nem hatnak a zenére, csak a V/A/T;
  - nincs rendező logika a motor rámpáin túl (gyors lapozásnál minden szegmens hangulata „átsuhan”,
    de a 8–10 s-os rámpák miatt ez hallhatóan nem zavaró);
  - csak az előre címkézett könyvek szólnak; címke nélkül a zene az utolsó hangulaton marad
    (lásd a kérdéseket).

## 6. Továbbfejlesztés (ugyanazon interfész mögött)

1. **Hangzás:** a szintik cseréje `Tone.Sampler`-re szabad mintákkal (zongora, vonósok, kórus) vagy
   soundfonttal; effektlánc (zengés, kórus, szalagos telítés).
2. **Tagek → hangszerelés és motívumok:** pl. *tender* → celesta, *ominous* → mély rézfúvós,
   *grief* → szóló cselló, *triumph* → nagyobb voicing. Ehhez kell a végleges tag-lista (CLAUDE.md:
   a tag-lista ideiglenes, a zenei leképezéssel együtt kell kialakítani).
3. **Konfigurálható leképezés:** a `mapping.ts` → JSON config, könyvenként vagy stílusonként
   („ambient”, „cinematic”); kód nélkül hangolható.
4. **Rendező (`director.rs`):** minimális tartózkodási idő, hiszterézis, gyors lapozás felismerése
   (`isJump` és a lapozási tempó), később előretekintés (a következő szegmens hangulatára felépülő
   feszültség, spoiler nélkül).
5. **Finomabb időfelbontás:** szegmensen belüli interpoláció a szomszédos szegmensek hangulata közt
   a `progression` alapján.
6. **Könyvszintű paletta:** a könyvprofil (műfaj, korszak) választja a stílust és a hangszerkészletet
   (hierarchikus kontextus, „Később”).
7. **Alternatív motor összehasonlításra:** előre generált AI-klipek (MusicGen / Stable Audio Open a
   Kaggle-on) ugyanazzal a `setMood` interfésszel. Jó kiértékelési tengely a dolgozatban
   („szabályalapú vs. generált”).
8. **Felhasználói teszt** véletlen zenés kontrollcsoporttal (a „Később” részből).

## 7. Eldöntendő kérdések

*Eldőlt 2026-12-08, az 1. változatra.*

1. ~~Ha egy szegmensnek nincs címkéje?~~ **Eldőlt:** a zene az utolsó hangulaton marad (a
   `confidence = 0` ugyanígy). Ugrás után ez félrevezető lehet; a demókönyvek teljesen címkézettek.
2. ~~Ugrásnál gyorsabb átmenet?~~ **Eldőlt:** nem, ugyanaz a 8 s-os rámpa; az `isJump` nem jut el a
   motorig. Később a rendező feladata lehet.
3. ~~A tagek az első változatban?~~ **Eldőlt:** kimaradnak, csak a V/A/T vezérel; a tagek a debug
   nézetben látszanak (tagek → hangszerelés: 6. fejezet, 2. pont).
4. ~~A pulzus az első változatban?~~ **Eldőlt:** marad (már hangolva). 2026-12-13 óta a rétegek küszöbei
   a címkék eloszlásához igazodnak; a pulzus (A + T) / 2 ≥ 4-től szól ([`zene-hangolas.md`](zene-hangolas.md),
   4. fejezet, 16. pont).
5. ~~Hol legyen a vezérlő, és be- vagy kikapcsolva induljon?~~ **Eldőlt:** a fejlécben
   (`HeaderBar.tsx`) egy lejátszás/szünet ikon, a hangerő egy kis popoverben; könyvnyitáskor
   **kikapcsolva**, a lejátszás gombra indul (ez a WebView autoplay-szabályának is megfelel).
6. ~~Az import eszköz formája?~~ **Eldőlt** (1. lépés, megvalósítva): Rust example a plugin crate-ben
   (`examples/import_labels.rs` + `src/import.rs`).
7. ~~A simítás helye hosszabb távon?~~ **Eldőlt:** a félévben a motorban marad (`rampTo` +
   hiszterézis); később a Rust `director.rs` veszi át a tartózkodási időt, a gyors lapozás
   felismerését és az előretekintést, a motorban csak a hangrámpák maradnak.
8. ~~Android?~~ **Eldőlt:** a félévben nincs a scope-ban, nem próbáljuk ki (a „Később” részbe tartozik).
9. ~~Hány könyv legyen bemutatásra kész?~~ **Eldőlt (2026-12-05):** a Baskervilles és az Anne of
   Green Gables (5. lépés). A Moby Dick a fejlesztői tesztkönyv marad, de nem demókönyv.
