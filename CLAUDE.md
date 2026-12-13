# Book Soundtrack – hangulatkövető háttérzene e-book olvasóhoz

Egyetemi projekt. Egy e-book olvasóhoz készülő funkció, amely az olvasott szöveg aktuális hangulatához igazodó háttérzenét szólaltat meg előre elkészített, rétegezett zenei stemek keverésével.

## Technológiai stack

- **Host olvasó:** [FolioReader](https://github.com/bastonta/FolioReader) fork ([f-anna/folioreader-study-project](https://github.com/f-anna/folioreader-study-project)), submodule-ként a `hosts/folioreader` mappában (Tauri v2 + React 19 + TypeScript + Foliate.js, Rust backend sqlx/SQLite-tal). Asztali és Android platformra.
- **Saját backend:** Rust, egyetlen Tauri v2 pluginként (`tauri-plugin-soundtrack`).
- **Saját frontend:** TypeScript/React csomagok (reader adapter, később UI).
- **EPUB (backend):** `rbook` (konténer: spine, manifest, TOC, metadata) + `scraper` (XHTML → szöveg). Indoklás a 2. mérföldkőnél.
- **Hangulatelemzés:** lokális LLM, **Qwen3-4B-Instruct-2507** (Q4_K_M GGUF) a **llama.cpp** `llama-server`-ével, külön folyamatként, OpenAI-kompatibilis HTTP API-n és JSON-séma korlátozással. A fejlesztői környezet mellett az app gépén nem fér el (memória), ezért a könyveket **előre címkézzük**, az appon kívül (GPU-n, pl. Kaggle), és az app a cache-ből olvas (2026-12-05). Indoklás a 3. mérföldkőnél, az [`eval/qwen3-llamacpp/RESULTS.md`](eval/qwen3-llamacpp/RESULTS.md)-ben és az [`eval/labeling/RESULTS-QWEN.md`](eval/labeling/RESULTS-QWEN.md)-ben. A feladatspecifikus enkóderek (PERT + EmoLit) összehasonlítási alapként szerepelnek.
- **Audio:** még nyitott kérdés: Rust oldalon `kira` crate, vagy frontendben Web Audio API / Tone.js.

## Jelenlegi állapot

- [x] FolioReader forkolva (`f-anna/folioreader-study-project`).
- [x] Saját repó létrehozva (`music-book`, ág: `master`, remote: `f-anna/music-book`). Első commit: `ef2bb5d`.
- [x] A fork submodule-ként felvéve: `hosts/folioreader`, a mutató a fork `main`-jén lévő `3f8d6f8`-ra (PR #6 merge) mutat.
- [x] Gyökér `package.json` (npm workspaces: `packages/*`, `crates/tauri-plugin-soundtrack`) és `.gitignore`.
- [x] **`packages/adapter-foliate`** kész: `createFoliateAdapter()` → `attach(view, bookSource)` / `detach()` + `ReaderAdapter` eventek. Részletek lent, az 1. mérföldkőnél.
- [x] **A ReadingContext lecserélése a forkban** (PR #2, `replace-reading-context` → fork `main`, merge: `f352369`):
  - `src/context/ReadingContext.tsx` törölve, az `App.tsx`-ből a Provider kivéve. A `RequireAuth` wrapper a könyvtárnézet (`/`) elől **szándékosan ki van véve** (vele nem lehetett helyi könyvet megnyitni); a `/profile` route-on megmarad.
  - Új `src/soundtrack.ts`: az adapter példánya; DEV módban `console.debug`-ra írja az eseményeket (ez váltja a korábbi kiírást, később a plugin felé továbbít).
  - `vite.config.ts`: `server.forwardConsole` (`error`, `warn`, `debug`), így a WebView `console.debug` sorai (pl. `[soundtrack] location {...}`) a `npm run tauri dev` termináljában is megjelennek. Enélkül a Vite csak AI-ügynökből indítva továbbít, kézzel indítva semmit.
  - `FoliateReader.tsx`: csak `soundtrackAdapter.attach(view, bookSource)` a view létrehozásakor és `detach()` a cleanupban.
  - `package.json`: `"adapter-foliate": "file:../../packages/adapter-foliate"` (a `package-lock.json` kézzel frissítve).
  - Kipróbálva (WSL, `npm run tauri dev`, Moby Dick EPUB): a könyvnyitás, a hash, a kezdő pozíció és a lapozásonkénti locatorok megjelennek a terminálban, duplikátum nélkül.
- [x] Gyökér `Cargo.toml` workspace és **`crates/tauri-plugin-soundtrack`** váz (a generátorból, `--no-example`, mobil projektek nélkül):
  - Commandok: `open_book` (raw body), `close_book`, `report_location(location: LocationEvent)`; `eprintln!`-nel írnak a konzolra (`[soundtrack] ...`). Logger (pl. `tauri-plugin-log`) még nincs. Részletek a 2. mérföldkőnél.
  - A generált `desktop.rs`/`mobile.rs` szétválasztás és az `error.rs` törölve: a logika minden platformon tiszta Rust, a `mobile.rs` pedig egy nem létező Android osztályt (`ExamplePlugin`) regisztrált volna. Ha kell, visszajön.
  - JS API (`tauri-plugin-soundtrack-api`): build lépés és rollup nélkül, az `exports` a `guest-js/index.ts`-re mutat (mint az adapternél). A `@tauri-apps/api` peer dependency; a hostban `resolve.dedupe` oldja fel.
  - A `guest-js` saját `Locator`/`LocationEvent` típusokat definiál (a plugin nem függhet az olvasóspecifikus adaptertől); szerkezetileg egyeznek az adapterével.
- [x] **Bekötés a forkba** (PR #3, `add-soundtrack-plugin` → fork `main`, merge: `4468c36`): `Cargo.toml` path-függőség, `.plugin(tauri_plugin_soundtrack::init())`, `soundtrack:default` a `default.json` capabilityben, `tauri-plugin-soundtrack-api` file-függőség (`npm install`-lal), `vite.config.ts`: `resolve.dedupe: ["@tauri-apps/api"]`, `src/soundtrack.ts`: `onLocationChanged` → `reportLocation`. A `tsc`, a `vite build` és a `cargo build` lefut. Kipróbálva (WSL, Moby Dick): a locatorok lapozásonként megjelennek a Rust konzolon.

- [x] **`isJump` javítása** (fork PR #4, `forward-relocate-reason`): a `reason` továbbadása a Foliate view `relocate` eventjében. Kipróbálva (WSL, Moby Dick): lapozás → `jump=false`, csúszka/TOC/„következő fejezet” → `jump=true`.
- [x] **Csúszka-fókusz javítása** (fork PR #5, `fix-scrubber-focus`), lásd „Ismert buktatók”.
- [x] **2. mérföldkő kész** (fő repó PR #2, `open-book`; fork PR #6): `open_book`/`close_book`, `epub.rs`, Locator → szegmens, bekötve és az appban kipróbálva.
- [x] **EPUB crate döntés** (2. mérföldkő eleje): `rbook` a konténerhez, `scraper` a szöveghez; a spine-indexelés egyezése a Foliate-tel kipróbálva.
- [x] **Elemző modell döntés** (3. mérföldkő eleje): a feladatspecifikus enkóder modellek elvetve ([`eval/model-selection/RESULTS.md`](eval/model-selection/RESULTS.md)), helyettük Qwen3-4B-Instruct-2507 + llama.cpp, négy prompt-iteráció után ([`eval/qwen3-llamacpp/RESULTS.md`](eval/qwen3-llamacpp/RESULTS.md)).
- [~] **Hangulatelemzés a pluginban** (`mood-analysis`, mergelve): `analysis/` (Qwen3-4B, llama.cpp), `store.rs` (SQLite cache), `worker.rs` (háttérszál); a `cargo check` tiszta, az appban részben kipróbálva (részletek a 3. mérföldkőnél). A modell a fejlesztői környezet mellett nem fér el a memóriában, és a laptop CPU-ján 1–3 perc szegmensenként, ezért a cache-ből olvasva használjuk, az előre címkézett könyvekkel (lásd lent, „Qwen3-4B a gold szegmenseken”). Hiányzik még: az előre készült címkék importja a cache-be. A Qwen3-1.7B gyorsabb, de a minősége nem elég ([`eval/qwen3-llamacpp/RESULTS.md`](eval/qwen3-llamacpp/RESULTS.md)).
- [x] **Enkóder modellek újra megvizsgálva** (`literary-tone-eval`, mergelve a `labeling-dataset`-be; 2026-11-04–19): E1 hangvétel-osztályozó ([`eval/literary-tone/RESULTS-E1.md`](eval/literary-tone/RESULTS-E1.md), negatív), E2 zero-shot ([`RESULTS-E2.md`](eval/literary-tone/RESULTS-E2.md)), mondatszintű pontozás hat modellel ([`RESULTS-SENT.md`](eval/literary-tone/RESULTS-SENT.md)): a **PERT-EmoPair (V, A) + EmoLit (T, tagek)** páros használható LLM nélküli alapvonal (kb. 24 s / szegmens), leave-one-out kalibrációval (`calibrate_loo.py`).
- [x] **Címkézett szegmens-adathalmaz** (`labeling-dataset`, 2026-11-25): eredetileg egy saját kis modell (MiniLM / ModernBERT) tanítóadatának készült; 2026-12-05 óta a **kiértékelés** alapja (Qwen vs. enkóderek, később kézi címkék), a saját modell tanítása a „Később” részbe került. A címkéket feladatspecifikus enkóderek (vagy kombinációjuk) adnák; a ChatGPT és a Claude **csak ellenőriz**, a kimenetük nem kerül tanítóadatba (felhasználási feltételek, lásd [`eval/labeling/LABELING_GUIDE.md`](eval/labeling/LABELING_GUIDE.md)). A közös segédkód (mondatokra bontás, PERT/EmoLit, összesítés, metrikák) az [`eval/common/`](eval/common/)-ban van, a `literary-tone` kísérlet másolataként, hogy a címkézés ne függjön kísérleti mappától. **A terv 1–2. lépése kész** (2026-11-25, [`eval/labeling/RESULTS-SCORES.md`](eval/labeling/RESULTS-SCORES.md)): [`labeling.ipynb`](eval/labeling/labeling.ipynb) a Kaggle-on (GPU, kb. 40 perc), 31 könyv (train 22, validation 3, test 5), 3187 szegmens (a Moby Dicken egyezik a pluginnal), 250 gold szegmens; öt enkóder (pert, emolit, literary-bert base/large, sentiment-fiction-seq) pontozta mind az 1089 validation + test szegmenst. Kézi címkék nélkül: a valence-modellek erősen egyeznek (ρ 0,86–0,95); a Moby Dicken választott p10 valence-összesítés a könyvek között fordított sorrendet ad (az átlag hihető); az EmoLit „tension” érzelmi intenzitást mér, nem feszültséget (a Baskervilles az egyik legnyugodtabb); az arousal és a tension nagyrészt ugyanazt méri (könyveken belül ρ 0,62). A korábbi [`eval/calibration/`](eval/calibration/) teszt ebbe olvadt; a szkript csak referenciaként maradt, az adatai törölve.
- [x] **Qwen3-4B a gold szegmenseken** (2026-12-05, [`eval/labeling/RESULTS-QWEN.md`](eval/labeling/RESULTS-QWEN.md)): [`qwen_score.py`](eval/labeling/qwen_score.py) a Kaggle T4-en (`labeling.ipynb` 3. rész, llama.cpp CUDA-val fordítva), **249/250 érvényes, 2,5 s / szegmens**. Kézi címkék nélkül: a tension könyvsorrendje hihető (Baskervilles, Phantom, Frankenstein a legfeszültebb) és a tetőpont felé nő, azaz az EmoLit hibáit nem követi el; a valence az enkóderekkel egyezik (ρ ≈ 0,65, az átlaggal); az arousal felfelé tolódik (nincs 1-es); A–T +0,60 (mint az enkódereknél); a tagek gyengék (mindig 3, suspense/melancholic/mysterious gyűjtőtag). **Döntés:** a zenei munkához a könyveket a Qwennel **előre** címkézzük (GPU), az app a cache-ből olvas; az első zenei leképezés csak a V/A/T-t használja. Elemzés: [`compare_qwen.ps1`](eval/labeling/compare_qwen.ps1).

## Félév scope (önlab)

Négy lépés, végponttól végpontig működve:

1. **Kontextus megszerzése:** olvasási pozíció és a hozzá tartozó szöveg (szegmens) a backendben.
2. **Elemzés:** a szegmens szövegének elemzése **kész nyelvi modellel** (saját modell tanítása nincs a scope-ban; a 2026-11-25-i kitérő után ez a „Később” részbe került).
3. **Strukturált kimenet:** fix sémájú, validált JSON (`MoodAnalysis`, lásd lent), SQLite-ban cache-elve.
4. **Zenei rétegek vezérlése:** a strukturált kimenetből leképezés a stemek hangerejére, alap simítással.

**Nyelv:** csak angol nyelvű könyvekkel dolgozunk (tesztkönyv pl. a Moby Dick). Többnyelvűség nincs a scope-ban.

**Nincs a scope-ban** (a „Később” részbe tartozik): gördülő story state és snapshotok, könyvprofil és fejezet-alapvonal, előretekintés, leitmotívumok, felhasználói teszt, Android-specifikus finomhangolás.

### Fork munkafolyamat

A fork `main` ága az integrációs ág (nincs külön `soundtrack-integration` ág). A változtatások feature ágon készülnek (pl. `create-reading-context`), és PR-rel kerülnek a fork `main`-jébe.

---

## Architektúra – meghozott döntések

### Rétegek

```
Foliate.js <foliate-view> (relocate event)
        │  adapter.attach(view, bookSource)   ← a fork csak ennyit hív
        ▼
[Reader adapter]          frontend, olvasóspecifikus → saját Locator
        │  reportLocation()
        ▼
[tauri-plugin-soundtrack] integráció: commandok, eventek, állapot, vezénylés
        │
        ├─▶ epub       EPUB megnyitása, szegmentálás, Locator → szegmens
        ├─▶ store      SQLite cache: elemzések, story state snapshotok, könyvprofil
        ├─▶ analysis   MoodAnalyzer trait + implementációk
        ├─▶ director   simítás, hiszterézis, állapotgép, előretekintés
        └─▶ audio      stem-keverés (Rust) VAGY event a frontend audio felé
```

### Alapelvek

1. **Olvasófüggetlenség (port & adapter).** A saját kód soha nem függ közvetlenül a FolioReadertől vagy a Foliate.js-től. Minden olvasóhoz egy vékony adapter tartozik, amely a `ReaderAdapter` interfészt valósítja meg.
2. **Saját pozíció-modell.** CFI és FolioReader-azonosító nem kerülhet a saját adatbázisba és a backend logikába. Saját `Locator`-t használunk (a Readium Locator modell mintájára). A könyv azonosítója a **fájltartalom hash-e**.
3. **A szöveget a backend nyeri ki.** A Rust plugin maga nyitja meg az EPUB-ot (`rbook` crate), és determinisztikusan szegmentál. Az olvasó csak a pozíciót jelenti. Így a szegmentálás független a tördeléstől, és lehetséges az előre-elemzés.
4. **Folytonos hangulatvektor mint köztes reprezentáció.** `MoodVector { valence, arousal, tension, tags, confidence }` (Russell-féle valence–arousal modell + feszültség). Az elemző nem tud a zenéről, a zenei rész nem tud a szövegről.
5. **Hierarchikus kontextus, három időskálán:**
   | Szint | Tartalom | Zenei szerep |
   |---|---|---|
   | Könyv | műfaj, korszak, alaphangulat, szereplők | hangszerelés, paletta |
   | Fejezet / jelenet | helyszín, szereplők, konfliktus, ív | stem-szett, hangnem, alap-intenzitás |
   | Lokális | aktuális oldal hangulata | rétegek hangereje, szűrők |
   - A lokális hangulat a jelenet-alapvonalhoz képest értendő: `mood = baseline.lerp(local, 0.4 * confidence)`.
   - **Gördülő story state:** az elemző az előző állapotot és az új szegmenst kapja, és mindkettőt visszaadja (új hangulat + frissített állapot). A kontextus mérete így korlátos.
   - **Snapshotok** szegmensenként SQLite-ban, hogy ugráskor (TOC, scrubber, könyvjelző) folytatható legyen.
   - **Háttér-worker prioritási sorral:** az aktuális pozíció környéke előre kerül.
   - **Előretekintés:** a rendező a következő pár szegmenst is látja, így a zene anticipálhat (pl. feszültség felépítése tetőpont előtt). A UI-ban nem jelenhet meg spoiler.
   - **LLM nélküli változat:** több időállandójú EMA a lokális hangulatvektorokon (összehasonlítási alap a dolgozathoz).
   - *Ez a pont (a lokális szint kivételével) a félév scope-ján kívül esik.*
6. **Adaptív zene, játékaudió-technikákkal.** Vertikális rétegezés (4–6 szinkron stem, a hangerőt a hangulat vezérli) + horizontális váltás (szettcsere crossfade-del, ütemhatáron). A remegés ellen exponenciális simítás, hiszterézis, minimális tartózkodási idő és a gyors lapozás felismerése.
7. **Egyetlen plugin, belső modulokkal.** A plugin nem önálló réteg, hanem a Tauri-integráció: commandokat fogad, a `setup`-ban létrehozza a komponenseket, vezényli a folyamatot, és eventekkel visszajelez. A belső modularitást Rust modulok, később crate-ek adják, nem több plugin.
8. **Modulszabály:** a pluginon belül **csak a `lib.rs` és a `commands.rs` importálhat `tauri`-t.** Minden más modul tiszta Rust, így később gond nélkül kiemelhető külön crate-be (pl. CLI-hez, kiértékeléshez).

### Strukturált kimenet (félév)

**A modell kimenete** (JSON-séma korlátozással, `prompt_version = 4`; a teljes prompt és séma: [`eval/qwen3-llamacpp/RESULTS.md`](eval/qwen3-llamacpp/RESULTS.md), „A végleges (4.) prompt és séma”):

```json
{
  "rationale": "...",       // ≤ 20 szó, ELSŐ mező: a modell előbb megfogalmaz, utána pontoz
  "valence": 2,             // enum 1..5 (1 = gyász, rémület … 5 = öröm), leírt fokozatokkal
  "arousal": 4,             // enum 1..5 (1 = mozdulatlan … 5 = eszeveszett akció)
  "tension": 4,             // enum 1..5 (1 = nyugodt, biztonságos … 5 = végső veszély, tetőpont)
  "tags": ["suspense", "fear"]   // 1–3 db, a zárt listából
}
```

**A backend ebből állítja elő a `MoodVector`-t:** `valence = (v − 3) / 2` (−1..1), `arousal = (a − 1) / 4` és `tension = (t − 1) / 4` (0..1). A `confidence` 1, ha a válasz érvényes; 0, ha a validálás és az újrapróbálás után sem sikerült (ekkor semleges értékek).

- **Miért egész skálák:** a 0–1 tört skálán a kis modell néhány értékre „beragadt” (mindenre 0,8 / 0,9); a leírt fokozatú 1–5 skálán a teljes tartományt használja.
- **Miért nincs `confidence` a modell kimenetében:** a modell mindig a maximumot adta (8–9, illetve 5), akkor is, ha az indoklás szerint a hangulat vegyes volt.
- **Validálás kell:** a llama.cpp az `enum`-ot kikényszeríti, de a számok `minimum`/`maximum` határait nem.
- **Ideiglenes tag-lista (16):** calm, cheerful, humorous, tender, melancholic, grief, solemn, mysterious, ominous, fear, suspense, anger, violence, chaos, triumph, contemplative, mindegyik egysoros definícióval a promptban. A tagválasztás érzékeny a prompt apró változásaira (a „mysterious” hajlamos gyűjtőkategóriává válni), ezért a végleges listát a zenei leképezéssel együtt kell kialakítani (4. mérföldkő).
- A `tags` zárt listából jön. Csak így képezhető le determinisztikusan stemekre.
- A zenei leképezés **adatvezérelt**: stem-szettenként egy config (pl. `assets/stems/<set>/mapping.json`), amely megadja, hogy melyik stem hangereje hogyan függ az `arousal`/`tension`/`valence` értékektől és a tagektől. Így a zenei rész kód nélkül hangolható.

### Kulcs típusok (vázlat)

```ts
// Megvalósítva: packages/adapter-foliate/src/types.ts
export interface Locator {
  bookId: string;          // fájltartalom SHA-256 hash
  href: string;            // spine elem / fejezetfájl
  sectionIndex: number;    // spine index
  progression: number;     // 0..1 a fejezeten belül (közelítő)
  totalProgression?: number;
  text?: { highlight?: string };   // a látható szöveg eleje → pontos pozíció a backendben
}

export interface LocationEvent {
  locator: Locator;
  chapterTitle?: string;
  isJump: boolean;         // ugrás (TOC, link, keresés) vs. lapozás
  visibleText?: string;    // opcionális, csak ellenőrzésre
}

export interface ReaderAdapter {
  onLocationChanged(cb: (e: LocationEvent) => void): Unsubscribe;
  onBookOpened(cb: (e: { bookId: string; data: Blob }) => void): Unsubscribe;  // FolioReaderben a forrás File/Blob, nem mindig fájlútvonal
  onBookClosed(cb: () => void): Unsubscribe;
}
```

```rust
#[async_trait]
pub trait MoodAnalyzer: Send + Sync {
    async fn analyze(&self, text: &str, ctx: &SegmentContext) -> Result<MoodVector>;
}

#[async_trait]
pub trait ContextualAnalyzer {
    async fn analyze(&self, segment: &str, prev: &StoryState, book: &BookProfile)
        -> Result<(MoodVector, StoryState)>;
}

pub struct StoryState {
    pub location: Option<String>,
    pub present_characters: Vec<String>,
    pub active_conflict: Option<String>,
    pub arc_phase: ArcPhase,        // Building, Climax, Resolution, Calm
    pub scene_summary: String,
    pub scene_baseline: MoodVector,
}
```

### A plugin API-ja (tervezett)

- **Commandok:** `open_book(bytes)` (raw body; a plugin hash-el, és az app data mappába cache-eli az EPUB-ot, a `bookId` = hash), `report_location(location)`, `close_book()`, `set_settings(enabled, volume, intensity)`, `get_debug_state()`
- **Eventek** (még nincsenek; az elemzés eredménye egyelőre csak a konzolra megy): `soundtrack://mood-changed`, `soundtrack://mix-changed` (frontend audio esetén), `soundtrack://analysis-progress`

### Adatbázis (vázlat, saját SQLite fájl)

```sql
CREATE TABLE segment_analysis (
  book_hash   TEXT,
  seg_index   INTEGER,
  cfi_start   TEXT,   -- TODO: CFI helyett saját reprezentáció (spine index + karakter-offset), lásd 2. alapelv
  cfi_end     TEXT,
  mood_json   TEXT,
  state_json  TEXT,   -- StoryState snapshot a szegmens UTÁN
  PRIMARY KEY (book_hash, seg_index)
);
CREATE TABLE book_profile (book_hash TEXT PRIMARY KEY, profile_json TEXT);
```

---

## Repó-szerkezet

### Kezdeti (a `hosts/`, a `packages/adapter-foliate`, a plugin váza, az `epub.rs`, az `analysis/`, a `store.rs` és a `worker.rs` kész; a `director.rs` még hiányzik)

```
music-book/
├── Cargo.toml                         # Rust workspace
├── package.json                       # npm workspaces
├── crates/
│   └── tauri-plugin-soundtrack/       # generált plugin váz
│       └── src/
│           ├── lib.rs                 # init, setup, state  (tauri OK)
│           ├── commands.rs            # vékony továbbhívás  (tauri OK)
│           ├── models.rs              # Locator, LocationEvent, Tag, MoodAnalysis, MoodVector
│           ├── epub.rs                # EPUB → szakaszok, szegmensek, Locator → szegmens
│           ├── analysis/              # MoodAnalyzer trait; llama_cpp.rs, prompt.rs (4. prompt)
│           ├── store.rs               # SQLite cache (segment_analysis)
│           ├── worker.rs              # háttérszál: cache-ellenőrzés, elemzési sor
│           └── director.rs            # (még nincs) simítás, tartózkodási idő
├── packages/
│   └── adapter-foliate/               # foliate-view relocate → Locator  ✔ kész
├── eval/                              # modellválasztási jegyzőkönyvek (nem része a buildnek)
│   ├── model-selection/RESULTS.md     # enkóder modellek, elvetve (a szkriptek törölve)
│   ├── qwen3-llamacpp/                # Qwen3-4B + llama.cpp: RESULTS.md, llm_probe.py, logs/
│   ├── literary-tone/                 # E1, E2, mondatszintű enkóderek
│   ├── common/                        # közös segédkód a címkéző szkriptekhez
│   ├── calibration/                   # PERT + EmoLit kalibráció, felváltotta a labeling/ (csak a szkript)
│   └── labeling/                      # LABELING_GUIDE.md, RESULTS-SCORES/-QWEN.md, labeling.ipynb, books/segment/score/qwen_score/explore.py, compare_qwen.ps1, data/
└── hosts/
    └── folioreader/                   # git submodule (f-anna/folioreader-study-project, main)  ✔ kész
```

### Célállapot (csak akkor bontsuk tovább, ha szükséges)

```
crates/   soundtrack-core, soundtrack-epub, soundtrack-analysis, soundtrack-director,
          soundtrack-store, soundtrack-cli, tauri-plugin-soundtrack
packages/ soundtrack-types (tauri-specta / ts-rs generált), soundtrack-ui,
          audio-engine-web (ha frontend audio), adapter-foliate, adapter-fake
assets/stems/
hosts/folioreader/
```

Az `adapter-fake` egy .txt fájlt lapozó teszt-olvasó: lehetővé teszi a fejlesztést a FolioReader nélkül, az automatizált teszteket, és bizonyítja az olvasó cserélhetőségét.

---

## Következő lépések

### 1. mérföldkő – Walking skeleton

Cél: lapozás → adapter → plugin command → a Rust terminálban megjelenik a `Locator`. Nincs elemzés, nincs zene, de minden réteg a helyén van.

- [x] Új repó (`music-book`) és a fork felvétele submodule-ként (`hosts/folioreader`).
- [x] A „current context” kód a fork `main`-jén (`ReadingContext`, PR #1); lecserélve adapterre (PR #2).
- [x] Submodule-mutató frissítése, első commit a fő repóban (`ef2bb5d`).
- [x] Gyökér `Cargo.toml`:
  ```toml
  [workspace]
  resolver = "2"
  members = ["crates/*"]
  exclude = ["hosts/folioreader/src-tauri"]   # nélküle a FolioReader build hibát dob
  ```
- [x] Gyökér `package.json` (`workspaces: ["packages/*"]`; a plugin JS része majd ide kerül: `crates/tauri-plugin-soundtrack`). A gyökérben lévő `workspaces` mező a Vite `server.fs.allow` miatt is kell, különben a dev szerver nem szolgálja ki a forkon kívüli csomag fájljait.
- [x] Plugin váz generálása a `crates/` mappában: `npx @tauri-apps/cli plugin new soundtrack` (a generált tartalom CLI-verziónként eltérhet). A `ping` példacommand átnevezése `report_location`-re, a `build.rs` `COMMANDS` listájának frissítése.
- [x] `models.rs`: `Locator`, `LocationEvent` (serde).
- [x] `guest-js/index.ts`: `reportLocation()` → `invoke('plugin:soundtrack|report_location', { location })`.
- [x] `packages/adapter-foliate` (`src/index.ts`, `src/types.ts`; build lépés nincs, a `exports` közvetlenül a `.ts` forrásra mutat):
  - A `<foliate-view>` `relocate` eventjére maga iratkozik fel; `attach`-ot a `view.open()` **előtt** kell hívni, így a kezdő pozíció is kimegy.
  - `bookId` = a `bookSource` (File/Blob/URL) SHA-256 hash-e; a locator-eventek megvárják. `onBookOpened` a hash-t és a Blobot adja (ebből lesz majd az `open_book(bytes)`).
  - `href` = `book.sections[index].id`, `progression` a `page/pages`-ből (a paginator képletével), `totalProgression` = a Foliate `fraction`, `text.highlight` = a látható szöveg első 200 karaktere (normalizált whitespace), `isJump` = `reason` ∈ {`navigation`, `anchor`} (a csúszka, a TOC, a könyvjelző és a fejezetváltó gombok is `navigation`-t adnak). A `reason` csak a fork `view.js`-javításával jut el a view eventjéig, lásd „Fork-diff minimális maradjon”.
  - Azonos helyre küldött ismételt relocate (pl. átméretezés) kiszűrve; `detach()` után a késve beérkező eventek eldobva.
- [x] ReadingContext lecserélése a forkban (PR #2, lásd „Jelenlegi állapot”).
- [x] `src/soundtrack.ts` a forkban: `onLocationChanged(e => reportLocation(e))`. Az `onBookOpened(e => openBook(e.data))` a 2. mérföldkőben került be.
- [x] Bekötés a forkba (PR #3):
  - `hosts/folioreader/src-tauri/Cargo.toml`: `tauri-plugin-soundtrack = { path = "../../../crates/tauri-plugin-soundtrack" }`
  - `hosts/folioreader/package.json`: `"adapter-foliate": "file:../../packages/adapter-foliate"`, `"tauri-plugin-soundtrack-api": "file:../../crates/tauri-plugin-soundtrack"`
  - `vite.config.ts`: `resolve.dedupe: ["@tauri-apps/api"]` (különben a `crates/` alatti `guest-js` importja nem oldódik fel)
  - `lib.rs`: `.plugin(tauri_plugin_soundtrack::init())`
  - `src-tauri/capabilities/*.json`: `"soundtrack:default"` hozzáadása a `permissions` listához
- [x] Teszt: `cd hosts/folioreader && npm run tauri dev`, lapozás, és a locator megjelenik a Rust konzolon.

### 2. mérföldkő – Szöveg a backendben

- [x] **EPUB crate kiválasztva: `rbook`** (Apache-2.0), rögzített verzióval (`=0.7.12`, 0.x, törő API-változások jöhetnek), `default-features = false, features = ["threadsafe"]` (a `write` nem kell).
  - Elvetve: `epub` (GPL-3.0, az MIT-s FolioReaderrel együtt az egész terméket GPL-essé tenné; régi kurzoros API), `iepub` (kis felhasználói bázis). Tartalék: saját `zip` + `quick-xml` OPF-olvasó (~100 sor), ha az `rbook` gondot okoz.
  - Próba (2026-10-27, 11 helyi EPUB, köztük a Moby Dick és két magyar könyv, egyikben `linear="no"` elemmel): az `rbook` `spine()` indexe, idref-je és href-je **mindegyiknél egyezik** a Foliate `book.sections`-ével. A Foliate oldalt a `foliate-js/epub.js` algoritmusának Python-átirata adta, nem a futó app; a végleges ellenőrzés egy DEV `console.debug(book.sections.map(s => s.id))` kiírással.
  - `Epub::read(Cursor::new(bytes))` működik, így az `open_book` bájtjaihoz nem kell ideiglenes fájl. A nyelv a `metadata().languages()`-ből, a TOC (NCX és EPUB3 nav) a `toc().contents()`-ből jön.
- [x] **Szövegkinyerés: `scraper`** (html5ever, böngészőszerű parse). Azért ez, mert a `text.highlight` a WebView DOM szövege: böngészőszerű parse-szal egyezik a legjobban, ezen múlik a fuzzy keresés. Elvetve: `html2text` (megjelenítésre formáz, torzítja a szöveget és az offseteket), `quick-xml` (szigorú XML, a hibás XHTML-en elbukik). Blokkelemenként (`p`, `h1`–`h6`, `div`, `blockquote`, `li`) bejárva → bekezdések.
- [x] **Második próba** (2026-10-27): `rbook` + `scraper` a Moby Dicken, 8 valódi locatorral a `npm run tauri dev` logjából (a Rust kiírás 60 karakteres `text`-je).
  - **8/8 pontos találat** whitespace-normalizálás után (`split_whitespace().join(" ")`), fuzzy keresés nélkül. Mindkét kinyerés működött: a `<body>` szövegcsomópontjainak összefűzése (mint a `Range.toString()`) és a blokkelemenkénti bekezdésekre bontás (bekezdések szóközzel összefűzve).
  - Mindegyik highlight **egyszer** fordul elő a saját spine elemében, már 30 karakterrel is.
  - A `progression` jelentősen eltér a valódi karakterpozíciótól (pl. 0.215 vs. 0.103, 0.246 vs. 0.130), mert oldalszámból jön. A highlight-keresés tehát kell, a `progression` csak tartalék.
  - Ebből a terv: pontos keresés normalizált szövegben → ha nincs találat, whitespace nélküli keresés → végül `progression × hossz`. Fuzzy keresést csak akkor vezessünk be, ha egy könyvön ezek elbuknak. Az adapter `Range.toString()`-ot használ, ami a blokkok közé nem tesz szóközt; ha egy EPUB-ban a tagek között nincs whitespace (`</h2><p>`), a whitespace nélküli keresés fogja meg.
- [x] **`open_book(bytes)` command** (a `cargo check` és a Moby Dick-próba lefut, az appban kipróbálva): raw body (`tauri::ipc::Request`, `InvokeBody::Raw`), a JS oldalon `openBook(blob)` → `Uint8Array`. A `bookId` = SHA-256 hex (`epub::content_id`), egyezik az adapterével. Az EPUB az `app_data_dir()/soundtrack/books/<id>.epub`-ba kerül (ha nem sikerül, csak warning). A parse `spawn_blocking`-ban fut (Moby Dick: ~20 ms release, ~270 ms debug buildben). Mellette `close_book` (a `generation` számláló miatt egy épp futó `open_book` nem nyitja újra a bezárt könyvet).
  - Állapot (`lib.rs`, `Session` egy `Mutex`-ben): a megnyitott `Arc<Book>` és a `pending_location`. Ha a `report_location` a könyv betöltése előtt jön, a legutolsó locator elmentődik, és az `open_book` végén feldolgozódik.
- [x] **`epub.rs`** (tiszta Rust): `Book::open(id, bytes)` → `sections` (a Foliate indexelésével, `href` `/` nélkül) + `segments`.
  - Szöveg: a `<body>` blokkelemenként bekezdésekre bontva (a `<br>` is határ), whitespace-normalizálva; a szakasz szövege a bekezdések szóközzel összefűzve (így egyezik a `Range.toString()`-gal).
  - Szegmentálás: mohó, csak bekezdéshatáron vág. Új szegmens, ha a következő bekezdéssel 800 szó fölé menne és már van 300; vagy egy címsornál (`h1`–`h6`), ha már van 100 szó (így a fejezetek külön szegmensbe kerülnek; a TOC-horgonyokra nem volt szükség). A 300 alatti farok az előzőhöz olvad (így néha 800 fölé megy). Szegmensek nem lépnek át spine elemet.
  - Pozíció: spine index + bájt-offset a normalizált szakaszszövegben (`Segment::start/end`).
  - Moby Dick: 13 szakasz, 347 szegmens, 215 845 szó; szegmensméret medián 689, p10 306, p90 791, min 102 (rövid fejezetek), max 1021.
- [x] **Locator → szegmens** (`Book::locate`): pontos keresés a normalizált szövegben → whitespace nélküli keresés → `progression × hossz`. Több találatnál a `progression`-becsléshez legközelebbi nyer. Ha a szakaszban nincs szöveg (pl. borító), nincs szegmens. Lapozáskor a konzolra: `[soundtrack] segment #N section=… words=… via=Exact|IgnoringWhitespace|Progression text="…"`; ha a `href` nem egyezik a reader `href`-jével, WARNING. Moby Dick, valódi locatorokkal: mind `Exact`, a href mindig egyezik.
- [x] **Bekötés a forkba** (fork PR #6, `open-book`): `src/soundtrack.ts`: `onBookOpened(e => openBook(e.data))`, `onBookClosed(() => closeBook())`. Kipróbálva (WSL, Moby Dick): `book opened ... segments=347 words=215845` (egyezik a próbaprogrammal), a szöveges locatorok mind `via=Exact`, az üres `text` `via=Progression`, href-eltérés (`WARNING`) nincs.
- [ ] Szegmentálási finomítás: egy fejezetcím ne olvadjon az előző fejezet 100 szónál rövidebb maradékával egy szegmensbe (a Moby Dickben pl. a CHAPTER 11 a #37 szegmens közepén van); a rövid maradék inkább az előző szegmenshez kerüljön.

### 3. mérföldkő – Elemzés kész nyelvi modellel, strukturált kimenet

- [x] **Modellválasztás** (2026-10-28–31):
  - Feladatspecifikus enkóder modellek ([`eval/model-selection/RESULTS.md`](eval/model-selection/RESULTS.md)): 13 jelölt átnézve, 4 kiválasztva (PERT-EmoPair, vad-bert, zero-shot DeBERTa, GoEmotions). **Elvetve:** a lefutott két modell a skálák csak 4–5%-át használta, egymással gyengén egyezett (Spearman ≈ 0,3); a zero-shot DeBERTa szegmensenként több mint 4,5 perc; egyik sem adja egymagában a tensiont, a tageket és az indoklást.
  - Kis generatív LLM-ek (Qwen3.5, Phi-4-mini, SmolLM3, Llama 3.2) áttekintve; a **Qwen3-4B-Instruct-2507** mellett döntöttünk (Apache-2.0; a „2507 Instruct” a thinking nélküli változat).
  - **Qwen3-4B + llama.cpp** ([`eval/qwen3-llamacpp/RESULTS.md`](eval/qwen3-llamacpp/RESULTS.md)): 4 prompt-iteráció 7 kontrasztos Moby Dick-részleten. A végleges prompttal a JSON 24/24 érvényes, a skálák a teljes 1–5 tartományt használják (V 2–5, A 2–5, T 1–5), a részletek sorrendje egyezik a várt hangulattal. Sebesség: meleg állapotban kb. 50–100 s / szegmens, kiugrásokkal 2–4 percig (swap). Memória: kb. 2,6–2,9 GB.
  - Telepítés (a repón kívül): llama.cpp forrásból `~/tools/llama.cpp` (`cmake -B build -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF`, `cmake --build build -j 2 --target llama-server llama-cli`), modell `~/models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf` (`unsloth/Qwen3-4B-Instruct-2507-GGUF`, 2,5 GB). Indítás:
    ```bash
    nohup ~/tools/llama.cpp/build/bin/llama-server -m ~/models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
      -c 4096 -t 4 --host 127.0.0.1 --port 8080 > ~/llama-server.log 2>&1 &
    ```
- [x] `MoodAnalysis` séma (prototípus): lásd „Strukturált kimenet”. A tag-lista ideiglenes.
- [x] `models.rs`: `Tag` enum (a 16 tag és definícióik, a lista egyetlen forrása), `MoodAnalysis` (a modell nyers válasza, `validate()`), `MoodVector` (`From<&MoodAnalysis>` a fenti képletekkel, `neutral()`).
- [x] `analysis/` (tiszta Rust, **blokkoló**, mert a háttérszálon fut):
  - `MoodAnalyzer` trait (`model_id()`, `analyze(text)`) és `AnalysisError` (`Unavailable` / `Http` / `Invalid`);
  - `prompt.rs`: `PROMPT_VERSION = 4`, a 4. prompt szó szerint, a séma **struktúraként** (nem `serde_json::Value`, mert az ábécérendbe tenné a mezőket, és a `rationale`-nek elsőnek kell lennie);
  - `llama_cpp.rs`: `reqwest::blocking`, `POST /v1/chat/completions`, `temperature 0`, `max_tokens 300`, 10 perc időkorlát. Környezeti változók: `SOUNDTRACK_LLM_URL` (alapértelmezés `http://127.0.0.1:8080`), `SOUNDTRACK_LLM_MODEL` (csak a cache-kulcsba kerül).
- [x] Validálás és újrapróbálás: érvénytelen válasznál legfeljebb 2-szer, **más seeddel** (42, 43, 44), mert 0 hőmérsékleten ugyanaz a seed ugyanazt adná. Kapcsolódási hibánál és 503-nál („a modell töltődik”) nincs újrapróbálás.
- [x] `store.rs`: `app_data_dir()/soundtrack/soundtrack.db`, `rusqlite` 0.39 (`bundled`), tábla `segment_analysis`, kulcs `(book_hash, seg_index, segmenter_version, model_id, prompt_version)`; mellette a szegmens helye (szakasz, bájt-offsetek), az elemzés ideje és az időbélyeg. Hibás eredmény nem kerül a cache-be. Ha a fájl nem nyitható meg, memóriabeli adatbázissal megy tovább.
- [x] `worker.rs`: egy háttérszál (`soundtrack-analysis`). A `request(book, seg)` **azonnal** megnézi a cache-t: ha az aktuális szegmens benne van, rögtön kiírja (`via=cache`); a sorba csak a hiányzó szegmensek kerülnek (az aktuális és a következő), és ez lecseréli a korábbi sort (a legfrissebb pozíció nyer; az ugyanazon szegmensen belüli lapozást figyelmen kívül hagyja). A store egy `Mutex` mögött van, a szál csak az olvasás/írás idejére zárja, a modellhívás alatt nem. `clear()` a `close_book`-nál. Egy már futó elemzést nem szakít meg. (Az első változatban a cache-ellenőrzés is a sorban várt, így egy futó, perces modellelemzés alatt a cache-találatok késtek vagy el is vesztek.) Konzolra: `[soundtrack] analysis #N via=cache|model [X s] V= A= T= tags=[…] "indoklás"`.
- [x] Bekötés: a `lib.rs` `setup` létrehozza a store-t, az elemzőt és a workert; a `report_location` és az `open_book` (függő locator) hívja a `worker.request`-et, a `close_book` a `worker.clear`-t. Új függőségek: `reqwest` 0.13 (`blocking`, `json`, TLS nélkül), `rusqlite` 0.39 (`bundled`), `serde_json`.
- [ ] Kipróbálás az appban (`llama-server` fut). Eddig (2026-10-31, Moby Dick): model → SQLite → `via=cache` a könyv újranyitása után ✅; előre-elemzés (#275 → #276) ✅; szegmensen belüli lapozás nem indít új kérést ✅. A kérések memóriahiány miatt lelassultak (lásd „Ismert buktatók”: LLM és dev környezet együtt). Hátra van: a cache-javítás próbája, és a leállított szerver mellett az app működése.
- [ ] **Előre címkézés → app cache:** a Kaggle-on készült címkék (`qwen_score.py`, szegmensenként) importja a `segment_analysis` táblába (a könyv hash-ével, a plugin `seg_index`-ével, `segmenter_version`, `model_id`, `prompt_version`), hogy az app a modell nélkül is szóljon. Előtte a teljes Moby Dick címkézése (`QWEN_RUN = ["evaltest"]`).
- [x] Második implementáció összehasonlításhoz: a feladatspecifikus enkóderek (PERT + EmoLit), lásd [`eval/labeling/RESULTS-QWEN.md`](eval/labeling/RESULTS-QWEN.md). A Qwen3-1.7B kipróbálva, elvetve.
- [ ] Kézzel címkézett ground truth: a gold set (250 szegmens) egy részén, vagy páros összehasonlításokkal; a terv a [`eval/labeling/LABELING_GUIDE.md`](eval/labeling/LABELING_GUIDE.md)-ben.

### 4. mérföldkő – Zenei rétegek vezérlése

- [ ] **Döntés:** frontend (Web Audio / Tone.js, ajánlott a prototípushoz) vagy Rust (`kira`).
- [ ] 1–2 stem-szett beszerzése (4–6 szinkron, loopolható stem, licenc rendben). Ezt a 1–3. mérföldkővel **párhuzamosan** érdemes elkezdeni.
- [ ] Engine: szinkron indítás, rétegenkénti hangerő, crossfade.
- [ ] Előbb **kézi csúszkákkal** vezérelve, utána a `mapping.json` alapján a `MoodAnalysis`-ből.

### 5. mérföldkő – Összekötés

- [ ] Pozíció → szegmens → elemzés (cache) → leképezés → audio, végponttól végpontig.
- [ ] Alap simítás (exponenciális) és minimális tartózkodási idő. A gyors lapozásnál az elemzés debounce-olása.
- [ ] Egyszerű előre-elemzés: a következő 1–2 szegmens háttérben.
- [ ] Debug nézet: aktuális szegmens, `MoodAnalysis`, stem-hangerők (a dolgozat ábráihoz is).

### Később

- [ ] Saját kis elemző modell (MiniLM / ModernBERT) tanítása, ha az app gépén futó elemző kell: a tanítóadat-terv az [`eval/labeling/LABELING_GUIDE.md`](eval/labeling/LABELING_GUIDE.md)-ben. Csak akkor érdemes, ha a címkék jók: az enkóderek tensionje erre nem alkalmas ([`RESULTS-SCORES.md`](eval/labeling/RESULTS-SCORES.md)).
- [ ] Hiszterézis, állapotgép, háttér-worker prioritási sorral.
- [ ] Hierarchikus kontextus: könyvprofil → fejezet-alapvonal → story state snapshotokkal → előretekintés.
- [ ] Leitmotívumok (szereplőhöz/helyszínhez rendelt motívum-stem).
- [ ] UI: be/ki kapcsoló, hangerő, intenzitás, debug overlay (spoilermentesen).
- [ ] `adapter-fake` és automatizált tesztek.
- [ ] Felhasználói teszt random zenés kontrollcsoporttal.
- [ ] Elemzők összehasonlítása (LLM vs. lokális modell vs. lexikon vs. EMA).

---

## Nyitott kérdések

- Hol szól a zene: Rust (`kira`) vagy frontend (Web Audio)? Android WebView audio megbízhatósága?
- ~~Melyik kész modell legyen?~~ **Eldőlt:** Qwen3-4B-Instruct-2507 + llama.cpp (lásd a 3. mérföldkövet). Az appban a 4B túl lassú és túl nagy, ezért a félévben **előre címkézünk** (GPU), és az app a cache-ből olvas (2026-12-05). Nyitott maradt: hogyan jutnak az előre készült címkék az app cache-ébe (import a `segment_analysis` táblába a könyv hash-ével), hogyan induljon később a `llama-server` az app mellett (Tauri sidecar?), és mi legyen Androidon (ott egy 4B-s modell valószínűleg túl nagy).
- Honnan lesznek a stemek, és milyen licenccel?

## Ismert buktatók

- **Cargo workspace:** a `hosts/folioreader/src-tauri` legyen `exclude`-olva, különben a FolioReader build hibát dob.
- **Kevés memória (WSL):** a párhuzamos Tauri build OOM-mel elhal (exit 137). Megoldás: `cargo build -j 2`, vagy tartósan `CARGO_BUILD_JOBS=2` / `[build] jobs = 2` a `~/.cargo/config.toml`-ban (a `tauri dev` is ezt használja).
- **`.wslconfig` (`C:\Users\Anna\.wslconfig`):** a WSL memóriája 3,7 GB-ról 5 GB-ra emelve az LLM miatt (`[wsl2] memory=5GB`, `[experimental] autoMemoryReclaim=gradual`). A gép 7,7 GB-jából így a Windowsnak kb. 2,7 GB marad, mérés közben érdemes a böngészőt bezárni. Életbe lépés: PowerShellben `wsl --shutdown` (minden WSL-folyamat leáll). Visszaállítás: a fájl törlése és újabb `wsl --shutdown`.
- **A `/tmp` tmpfs (memóriában van):** a `wsl --shutdown` vagy újraindítás kiüríti, és a RAM-ot foglalja. Nagy fájl (virtuális környezet, modell) és megőrzendő szkript ne kerüljön oda.
- **Memória: LLM + teljes dev környezet:** a `tauri dev` (WebKit, Vite) és a VS Code WSL-szervere mellett a `llama-server` (kb. 2,7 GB) az 5 GB-os WSL-ben **nem fér el**: a swap megtelt (2,0/2,0 GB), a modell súlyainak egy része is kikerült, a válaszírás 6,4 → 0,66 token/s-re esett, két kérés a 10 perces időkorlátba futott. Megoldási lehetőségek: tesztelés közben a VS Code bezárása, több memória a WSL-nek (`memory=6GB`), a 4B Q3_K_M változata (2,1 GB, nem mértük), vagy a `llama-server` futtatása a Windows oldalon. A **Qwen3-1.7B kipróbálva** (21–27 s/szegmens, 3–4-szer gyorsabb), de a minősége nem elég: összenyomott skálák, a katasztrófa valence-e pozitív, a „melancholic” szinte mindenhol (lásd [`eval/qwen3-llamacpp/RESULTS.md`](eval/qwen3-llamacpp/RESULTS.md), „Összevetés: Qwen3-1.7B”).
- **`llama-server`:**
  - Ha a VS Code termináljában fut, a terminállal (vagy a munkamenettel) együtt leáll; két mérés is így szakadt félbe. Háttérben indítsd: `nohup … > ~/llama-server.log 2>&1 &`, leállítás: `pkill llama-server`.
  - Az első betöltés kb. 4,5 perc lehet (szűk memória), az első kérés egy (újra)indítás után 2–4 perc. A kontextus legyen **`-c 4096`**: a `-c 2048`-ba a kb. 1100 szónál hosszabb szegmensek nem férnek bele (HTTP 400, `exceed_context_size_error`, a plugin nem próbálja újra; a 3187 szegmensből 4, a leghosszabb 2480 szó), a `4096` mindegyiket lefedi (2026-12-13). A `4096` kb. 300 MB-tal többet foglal.
  - A JSON-séma `enum`-jait kikényszeríti, a számok `minimum`/`maximum` határait **nem**: a backendnek validálnia kell.
  - A llama.cpp legfrissebb kiadásához (v0.8.0) nem volt Linuxos bináris, ezért forrásból fordítjuk (`cmake` és `build-essential` kell hozzá).
- **Capabilities:** ha a `soundtrack:default` hiányzik, a hívás „not allowed” hibát ad.
- **Fejlesztői környezet (WSL):** Node az nvm-ből (`~/.nvm`, LTS), Rust a rustup-ból (`~/.cargo`), a Tauri Linux-függőségei apt-tal telepítve. A Windows-os `node.exe`/`npm`-et ne használd a WSL-es repóra: a symlinkeknél (`file:` függőség) elbukik. Ha a `which npm` a `/mnt/c/...` útvonalat adja, nincs betöltve az nvm. A WSLg alatt megjelenő `libEGL` / `MESA ZINK` warningok ártalmatlanok. Ha az ablak üres marad: `WEBKIT_DISABLE_DMABUF_RENDERER=1`.
- **Submodule:** módosítás után két commit kell. Először a submodule-on belül (feature ág → PR → fork `main`), utána a fő repóban a submodule-mutató frissítése (`git add hosts/folioreader`). Klónozás: `git clone --recurse-submodules`.
- **Fork-diff minimális maradjon:** a forkban csak a plugin regisztrációja, a capability bejegyzés, az `adapter.attach()` hívás és a UI felcsatolása legyen. Szándékos kivételek:
  1. A `RequireAuth` wrapper eltávolítása a könyvtárnézet elől (`App.tsx`). Ne tegyük vissza, mert vele Folio szerver / bejelentkezés nélkül nem lehet helyi könyvet megnyitni.
  2. A `reason` továbbadása a Foliate view `relocate` eventjében (`src/foliate-js/view.js`, `#onRelocate`: a `lastLocation`-be bekerül a `reason`; ág: `forward-relocate-reason`). Nélküle a `reason` mindig `undefined`, mert a view csak a paginator eventjéből építi újra a detailt, és kihagyja. Emiatt az adapter `isJump`-ja mindig `false` volt. Ugyanez a FolioReader saját hibája is: a `FoliateReader.tsx` relocate-kezelője is a `detail.reason`-t olvassa, így a „quick return” gomb lapozáskor nem tűnt el, és a TOC/link/könyvjelző ugrások is lapozásnak számítottak az olvasási statisztikában. Az upstream FolioReaderben (`bastonta/FolioReader`) és a foliate-js-ben (`johnfactotum/foliate-js`) is hiányzik; ha az upstream javítja, ez a kivétel megszűnik.
  3. A csúszka fókuszának elengedése seek után (`ProgressScrubber.tsx`, ág: `fix-scrubber-focus`), lásd „FolioReader-hiba: csúszka után a nyilak nem lapoztak”.

  A „Browse” nézet szerver nélkül `Server URL not configured` hibát ad, ez várt viselkedés.
- **A régi ReadingContext problémái** (ezért cseréltük adapterre): az első pozíciónál (`previousLocation === null`) nem megy ki event, így a kezdő pozíció elveszik. A `clearLocation()` a `locationRef`-et nem nullázza. Mivel a `FoliateReader` maga is fogyasztja a contextet, minden `relocate` újrarendereli a teljes olvasókomponenst. A `fraction` a teljes könyvre vonatkozik, a `tocItem.href` pedig TOC-horgony, nem spine elem.
- **Hosszú spine elemek:** a Gutenberg-féle EPUB-okban egy spine elem több fejezetet is tartalmazhat (a Moby Dickben a tartalomjegyzék, az ETYMOLOGY és az EXTRACTS is ugyanabban a fájlban van). A `progression` ezért durva; a szegmens megtalálásához a `text.highlight` alapú keresés kell (2. mérföldkő).
- **React StrictMode (dev):** a view-t létrehozó effect kétszer fut le, ezért induláskor egy `book closed` jön a `book opened` előtt. Ez várt viselkedés, az első, eldobott attach hash-e nem megy ki.
- **Tauri verzió-eltérés warning:** `tauri-plugin-opener (v2.7.1) : @tauri-apps/plugin-opener (v2.6.0)`. Nem tőlünk jön: a `Cargo.lock` gitignore-olva van, ezért a friss build újabb crate-et old fel. Javítás: az npm csomagot `^2.7`-re emelni (külön commitban).
- **FolioReader-hiba: csúszka után a nyilak nem lapoztak** (javítva a forkban, PR #5, `fix-scrubber-focus`; ez a fork-diff 3. kivétele). Kattintás után a `<input type="range">` (`ProgressScrubber.tsx`) fókuszban marad. A globális billentyűkezelő (`FoliateReader.tsx`, `handleGlobalKeyDown`) minden `<input>`-ból jövő billentyűt figyelmen kívül hagy, így a jobbra/balra nyíl a csúszkát lépteti (`step=0.001`, ez kevesebb egy oldalnál), ami `goToFraction`-t hív. A pozíció két oldal között ingadozik, és minden lépés `jump=true` locatort küld. Javítás: egérrel/érintéssel végzett seek után a csúszka elengedi a fókuszt (`blur()` az `onPointerUp`-ban és a globális `pointerup` kezelőben, ha a húzás a csúszkán kívül ér véget). Billentyűzettel (Tab + nyilak) a csúszka továbbra is léptethető. Upstream bejelentésre jelölt.
- **A fejléc nyilai (← →) nem lapoznak:** a „Show sidebar” melletti gombok a navigációs előzmények (Vissza/Előre, `HeaderBar.tsx`). Könyvnyitáskor és sima lapozás után szürkék (a lapozás `replaceState`), csak ugrás (TOC, link, csúszka, könyvjelző) után lesz aktív a ←. Ez várt viselkedés, nem hiba.
- **Üres `text.highlight`:** a fejezetek elején (pl. `progression=0.000`) a látható range üres lehet (`text=""`). Ilyenkor a Locator → szegmens leképezés a `progression`-alapú tartalékot használja.
- **Spine-indexelés (`rbook` ↔ Foliate):** a Foliate a `linear="no"` spine elemeket is beszámozza (csak a manifestből hiányzókat hagyja ki), az `rbook` `spine()`-ja szintén. Az `rbook` `reader()`-ét **nem szabad** `LinearBehavior::LinearOnly`-val használni, mert az kihagyja ezeket, és minden `sectionIndex` elcsúszik. A href-ek közti egyetlen eltérés: az `rbook` `/`-rel kezdi (`/OEBPS/x.xhtml`), a Foliate `id`-ja nem (`OEBPS/x.xhtml`); mindkettő dekódolt.
- **Elemzés-cache verziói:** a `segment_analysis` kulcsában benne van az `epub::SEGMENTER_VERSION` és az `analysis::prompt::PROMPT_VERSION`. Ha a szegmentálás vagy a prompt/séma változik, **emelni kell** a megfelelő konstanst, különben a régi eredmények más szöveghez vagy más prompthoz tartoznának.
- **SQLite-verzió a hosttal közös:** a FolioReader `sqlx` 0.9-e `libsqlite3-sys` `<0.38`-at kér, és egy binárisban csak egy `libsqlite3-sys` lehet (`links = "sqlite3"`). Ezért a plugin `rusqlite` 0.39-et használ (→ `libsqlite3-sys` 0.37), a 0.41 (→ 0.39) a `tauri dev`-nél verzióütközéssel elbukott. A plugin önálló `cargo check`-je ezt **nem** mutatja ki; függőség-módosítás után a hostban is ellenőrizni kell: `cd hosts/folioreader/src-tauri && cargo tree -i libsqlite3-sys -e normal`.
- **`reqwest::blocking`:** saját futtatókörnyezetet indít, ezért tokio-taskból (pl. async commandból) nem szabad hívni; csak a worker saját szálán fut.
- **A könyvforrás File/Blob:** a FolioReader `bookSource`-a nem mindig fájlútvonal (Androidon főleg nem), ezért az `open_book` bájtokat kap, nem útvonalat.