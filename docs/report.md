# Hangulatkövető háttérzene e-book olvasóhoz

Fehér Anna

# 1. A projekt témája

A féléves projektem célja egy olyan e-book olvasó készítése volt, amely olvasás közben a könyv aktuális hangulatához illő háttérzenét játszik le, és a hangulat változásával a zenét is folyamatos átmenetként igazítja hozzá.

A rendszer elkészítését 4 részre osztottam, ami során egy végponttól végpontig működő alkalmazást kaptam.

1. **Kontextus megszerzése:** az aktuális szövegrész (szegmens) eljuttatása a backendbe.
2. **Elemzés:** a szegmens hangulatának meghatározása kész nyelvi modellel.
3. **Strukturált kimenet:** az elemzés eredményét (hangulatot) eltárolni egy adatbázisban.
4. **Zene:** a hangulatból zenei paraméterek, változáskor azok fokozatos átvezetése.

Csak angol nyelvű könyvekkel dolgoztam, a tesztkönyveket pedig a Project Gutenberg weboldaláról szereztem be.

A GitHub repository: https://github.com/f-anna/music-book

# 2. Architektúra

A munkát a rendszer architektúrájának megtervezésével kezdtem.

## 2.1 Platform: desktop, web vagy hibrid?

Három lehetőséget mérlegeltem: natív desktop alkalmazást, webalkalmazást és hibrid megoldást (Tauri vagy Electron), amely webes felületet kombinál egy natív backenddel.

A választott platform a Tauri lett, mivel jó aranyközépútnak bizonyult a webes, illetve a natív desktop megvalósítás között. A megvalósítása könnyebb, mint egy natív desktop alkalmazásé, egy webalkalmazással ellentétben pedig közvetlenül hozzáfér a fájlrendszerhez és a hardverhez. A felület így is webes technológiákkal készül, ami gyors prototípus-fejlesztést tesz lehetővé.

A hangulatelemzés egy döntő szempont volt. Egy nyelvi modellt lokálisan, offline szerettem volna futtatni a felhasználó könyvein, mert így a könyvek szövege nem hagyja el a gépet, nincs szolgáltatási költség, és az olvasó internetkapcsolat nélkül is működik. Böngészőben csak kisebb modellek futtathatók praktikusan, és a nagy fájlok kezelése is nehézkes, ezért a tisztán webes megoldás kiesett.

A Tauri mellett szólt a kis erőforrásigény és a Rust backend, amiben a szövegfeldolgozás és az elemzés vezérlése is jól megírható. Továbbá a Tauri v2 az asztali gépek mellett Androidot is támogat, ami egy olvasóalkalmazásnál fontos szempont.

## 2.2 Komponensek

A rendszer rétegeit az 1. ábra mutatja.

```mermaid
flowchart LR
    subgraph FE["Frontend (WebView, TypeScript)"]
        direction TB
        R["FolioReader<br/>(Foliate.js nézet)"]
        A["Reader adapter<br/>Locator"]
        M["Zenei motor<br/>(Tone.js)"]
        R -- "relocate event" --> A
    end

    subgraph BE["tauri-plugin-soundtrack (Rust)"]
        C["commands<br/>open_book · report_location · close_book"]
        E["epub<br/>szegmentálás,<br/>Locator → szegmens"]
        W["worker<br/>háttérszál, elemzési sor"]
        AN["analysis<br/>MoodAnalyzer"]
        S[("store<br/>SQLite cache")]
        C --> E
        C --> W
        W <--> S
        W --> AN
    end

    LLM["llama-server<br/>Qwen3-4B"]

    A -- "open_book(bájtok)<br/>report_location(Locator)" --> C
    AN -. "HTTP, JSON-séma" .-> LLM
    W -- "soundtrack://mood-changed<br/>{valence, arousal, tension}" --> M
```

*1. ábra: a rendszer architektúrája*

- **Reader adapter** (TypeScript): az egyetlen olvasóspecifikus rész. Az olvasó eseményeiből saját pozíció-objektumot (`Locator`) készít, és továbbítja a backendnek.
- **Tauri plugin** (Rust): a backend logikája egyetlen pluginban, belső modulokkal. Az `epub` modul megnyitja és szegmensekre bontja a könyvet, és a pozícióhoz megkeresi a szegmenst; az `analysis` a nyelvi modellt hívja; a `store` SQLite-ban gyorsítótárazza az eredményt; a `worker` háttérszálon ütemezi az elemzéseket.
- **Zenei motor** (TypeScript, Tone.js): a hangulatból valós időben generál zenét.

A tervezés során a következő négy alapelvet rögzítettem:

1. **Olvasófüggetlenség:** A saját kód nem függhet közvetlenül az olvasótól; minden olvasóhoz egy vékony adapter tartozik. Így az lecserélhető, és a host alkalmazásban (a forkban) csak néhány sor változik.
2. **Saját pozíció-modell:** Az olvasóspecifikus azonosítók (pl. EPUB CFI) nem kerülnek a backendbe. A pozíciót a fejezet sorszáma, a fejezeten belüli arány és a látható szöveg eleje adja meg, a könyv azonosítója pedig a fájltartalom SHA-256 hash-e.
3. **A szöveget a backend nyeri ki:** Az olvasó csak a pozíciót jelenti, a szegmentálás a backendben, determinisztikusan történik. Ez független a tördeléstől (betűméret, ablakméret), és a könyv előre is elemezhető.
4. **Hangulatvektor mint köztes réteg:** Az elemző és a zene között csak egy három számból álló vektor halad: *valence* (negatív–pozitív), *arousal* (nyugodt–mozgalmas) és *tension* (biztonság–fenyegetés). Az első kettő Russell valence–arousal modelljéből jön, a feszültséget a zenei felhasználás miatt vettem fel külön tengelynek. Az elemző nem tud a zenéről, a zene nem tud a szövegről, így bármelyik oldal cserélhető a másik nélkül.

A pluginon belül egy szabályt is tartottam: csak a Tauri-integrációs fájlok (`lib.rs`, `commands.rs`) függhetnek a Tauritól, a többi modul tiszta Rust. Így a szegmentálás és az elemzés az alkalmazás nélkül is futtatható és tesztelhető, például kiértékelő szkriptekből.

# 3. Az olvasó

A funkciót nem saját olvasóra, hanem egy meglévő, nyílt forráskódú e-book olvasóra építettem, amelyből az adapter az aktuális olvasási pozíciót továbbítja a backendnek.

## 3.1 Kiválasztás

Saját olvasó írása helyett egy meglévő, nyílt forráskódú e-book olvasóba építettem be a funkciót. Olyat kerestem, ami Tauri alapú, jól kezeli az EPUB formátumot, és a licence engedi a módosítást és a saját kód szabad felhasználását.

Először a Readest nevű ismertebb projektet vizsgáltam meg, de elvetettem, mert az architektúrája túl összetett, és nehéz volt kinyerni belőle az aktuális olvasási pozíciót.

Végül a FolioReadert (`bastonta/FolioReader`) választottam. MIT licenccel rendelkezik, Tauri v2, React 19 és TypeScript alapú, a könyvek megjelenítését a Foliate.js végzi, a Rust backend SQLite-ban tárolja az olvasási állapotot. Asztali rendszereken és Androidon is fut, és egy teljes értékű olvasó funkcióit tudja: helyi könyvtár, témák, betűbeállítások, lapozó és görgető nézet, tartalomjegyzék, könyvjelzők és kiemelések.

![A Folio Reader főoldala](01.png)

*2. ábra: A Folio Reader főoldala*

![Megnyitott könyv](02.png)

*3. ábra: Megnyitott könyv*

A FolioReadert forkoltam, és a saját repóba git submodule-ként vettem fel. A forkban csak a bekötés szerepel: a plugin regisztrációja, a jogosultság (capability) bejegyzése és az adapter felcsatolása.

## 3.2 Az olvasási pozíció

Az első változatban a pozíciót egy React contexten (`ReadingContext`) keresztül, a forkon belül gyűjtöttem. Ez nem vált be: a kezdő pozíció elveszett, minden lapozás újrarenderelte az olvasót, és a pozícióadatokból nem lehetett pontosan megtalálni a szöveget.

Ezért a contextet egy olvasón kívüli adapterre cseréltem (`adapter-foliate`). Az adapter közvetlenül a Foliate.js nézet `relocate` eseményére iratkozik fel, a forkban pedig csak a felcsatolása (`attach`) és a leválasztása (`detach`) szerepel. Minden lapozáskor egy `Locator` objektumot küld a backendnek, amely tartalmazza a könyv azonosítóját, a fejezetfájlt és annak sorszámát, a fejezeten belüli közelítő pozíciót, a látható szöveg első 200 karakterét és egy jelzőt arról, hogy lapozás vagy ugrás (tartalomjegyzék, csúszka, könyvjelző) történt-e.

## 3.3 Hibák a FolioReaderben

A bekötés közben két hibát találtam és javítottam a FolioReaderben.

- **Ugrás vagy lapozás:** a Foliate.js nézet eseményéből kimaradt a pozícióváltás oka, így minden ugrás (tartalomjegyzék, csúszka) lapozásnak látszott. A javítás egy sor volt.
- **Csúszka és billentyűk:** a haladásjelző csúszka használata után a nyílbillentyűk nem lapoztak, hanem a csúszkát léptették. Javítás: a csúszka mozgatás után elengedi a fókuszt.

# 4. Szöveg a backendben

A szöveget nem az olvasó adja át, hanem a backend maga nyitja meg a könyvet. Megnyitáskor az adapter a könyv fájlját bájtokként küldi el a pluginnak (FolioReaderben a könyv nem mindig fájlútvonal). A plugin kiszámolja a hash-t, eltárolja a könyvet, és felbontja szegmensekre (a Moby Dicknél ez kb. 20 ms volt).

## 4.1 EPUB-feldolgozás

Az EPUB egy ZIP-fájl, amely XHTML fejezetfájlokat és egy leírót (manifest) tartalmaz. A leíróban lévő *spine* adja meg a fejezetfájlok olvasási sorrendjét. Két Rust könyvtárat választottam:

- **`rbook`** a konténerhez. A könyvet közvetlenül a memóriából, a kapott bájtokból nyitja meg, ideiglenes fájl nélkül. Ezzel járom be a spine-t sorrendben, a leíróból kikeresem az egyes fejezetfájlok helyét és típusát, és kiolvasom a tartalmukat. A nem HTML elemek (pl. egy SVG borító) üres fejezetként kerülnek be, hogy a sorszámozás ne csússzon el.
- **`scraper`** a fejezetek szövegéhez. Egy fejezetfájl HTML, de a szegmentáláshoz tiszta szöveg kell. A `scraper` úgy dolgozza fel a HTML-t, mint egy böngésző, a szöveget pedig bekezdésenként nyerem ki belőle. Így a backend ugyanazt a szöveget látja, amit az olvasó a képernyőn megjelenít.

Fontos, hogy a backend ugyanúgy számozza a fejezetfájlokat, mint a Foliate.js (különben a `Locator` fejezetsorszáma rossz fájlra mutatna).

## 4.2 Szegmentálás

A szegmens az elemzés egysége: annyi szöveg, amennyiből a hangulat megállapítható, de még nem keveredik benne több jelenet. A szegmentáló bekezdéshatáron vág, és a következő szabályokat követi:

- egy szegmens kb. 300–800 szó (nagyjából 1–3 oldal);
- fejezetcímnél új szegmens kezdődik, ha az előzőben már van legalább 100 szó, így a fejezetek nem keverednek;
- a 300 szónál rövidebb maradék az előző szegmenshez kerül;
- a szegmens nem lépi át a fejezetfájl határát.

A szegmentálás determinisztikus: ugyanaz a könyv mindig ugyanazokat a szegmenseket adja, így az elemzések a könyv hash-e és a szegmens sorszáma alapján gyorsítótárazhatók. A Moby Dick 13 fejezetfájlból áll, ebből 347 szegmens lett, a medián szegmensméret 689 szó.

## 4.3 Pozíció szegmens azonosítása

Az olvasótól kapott pozícióhoz meg kell találni a szegmenst. A `Locator`-ban lévő fejezeten belüli haladást (`progression`) nem lehetett használni, mert ez az oldalszámból számolódik, és jelentősen eltér a valódi szövegpozíciótól (pl. 0,215 a valódi 0,103 helyett). Ezért a pozíciót a látható szöveg eleje alapján keresem meg, három lépésben:

1. pontos keresés a whitespace-ek egységesítése után;
2. ha nincs találat, keresés whitespace nélkül;
3. ha továbbra sincs találat, az arány alapján becsült pozíció.

Fuzzy keresésre nem volt szükség: a Moby Dicken a valódi pozíciók mindegyikét (először 8/8 mintán, később az alkalmazásban is) az első, pontos keresés találta meg.

# 5. Hangulatelemzés

Az elemző bemenete egy szegmens szövege (kb. 300–800 angol szó, 1000–1500 token), a kimenete a három hangulati érték (valence, arousal, tension), kiegészítve néhány címkével (tag).

A modellel szemben elvárás volt, hogy letölthető legyen tiszta licenccel, fusson lokálisan, offline, és egy szegmenst gyorsabban elemezzen, mint ahogy azt el lehet olvasni (kb. 3 perc).

Két modellcsaládot vettem számításba:

- **Kis generatív nyelvi modellek (LLM):** utasítást követnek, a teljes kimenetet egy hívásban adják, és meg is indokolják, de nagyobbak és több erőforrást igényelnek.
- **Feladatspecifikus modellek:** kicsik, gyorsak és determinisztikusak, de csak azt adják, amire tanították őket (pl. érzelemkategóriák vagy valence–arousal értékek).

## 5.1 Kis nyelvi modell: Qwen3-4B

Több jelölt (Qwen, Phi-4-mini, SmolLM3, Llama 3.2) közül a **Qwen3-4B-Instruct-2507**-et választottam (Apache-2.0 licenc, a „gondolkodó” mód nélküli változat), 4 bites kvantálással (2,5 GB). A modellt a llama.cpp `llama-server` programja futtatja, külön folyamatként, OpenAI-kompatibilis HTTP API-n. A szerver csak a sémának megfelelő választ engedi a modellnek generálni.

A promptot négy körben finomítottam, hét kontrasztos Moby Dick-részleten. Az első változat 0 és 1 közötti tört skálákat kért, ezeken a kis modell néhány „kedvenc” értéknél leragadt (mindenre 0,8–0,9-et adott), és a szomorú részletet is pozitívnak értékelte. Az 1–5 közötti egész skálák, ahol minden fokozat jelentése szóban le van írva, megoldották ezt, a modell a teljes skálát használni kezdte. A címkék egysoros definíciót kaptak, hogy ne mosódjanak össze. A modell saját megbízhatósági becslését kivettem, mert mindig a maximumot adta, akkor is, ha az indoklás vegyes hangulatot írt le. A végleges prompttal a válasz minden kérésnél érvényes JSON volt, és egyezett a várt hangulattal.

## 5.2 Strukturált kimenet és gyorsítótár

A modell kimenete egy fix sémájú JSON. Az indoklás az első mező, így a modell előbb megfogalmazza a hangulatot, és csak utána pontoz.

```json
{
  "rationale": "intense action, dread, and a sense of inevitable doom",
  "valence": 2,
  "arousal": 5,
  "tension": 5,
  "tags": ["suspense", "fear", "mysterious"]
}
```

*1. kódrészlet: példa a modell kimenetére*

A plugin a modell válaszát ellenőrzi, majd átalakítja a 2.2-ben leírt hangulatvektorra: a valence −1 és 1 közé, az arousal és a tension 0 és 1 közé kerül. Érvénytelen válasznál legfeljebb kétszer újrapróbálkozik, más seeddel, mert 0 hőmérsékleten ugyanaz a seed ugyanazt a választ adná.

Az eredmény SQLite-ba kerül. A kulcs a könyv hash-e és a szegmens sorszáma mellett a szegmentáló, a modell és a prompt verzióját is tartalmazza, így ha bármelyik változik, a régi eredmények nem keverednek az újakkal. Az elemzést egy háttérszál végzi: lapozáskor először a gyorsítótárat nézi meg, és csak a hiányzó szegmenseket (az aktuálisat és a következőt) adja a modellnek.

## 5.3 Élő elemzés

Az alkalmazásban, a teljes fejlesztői környezettel együtt is működik a teljes lánc: lapozás → szegmens → élő elemzés → hangulat-esemény → zene.

```text
[soundtrack] book opened book=8156c4733c59 sections=41 segments=149 words=105549
[soundtrack] location section=2 progression=0.364 jump=true chapter="CHAPTER I. Mrs. Rachel Lynde Is Surprised"
[soundtrack] segment #3 section=2 words=798 via=Exact text="Accordingly after tea Mrs. Rachel set out; …"
[soundtrack] analysis #3 via=model 1.5s V=3 A=2 T=2 tags=[melancholic, contemplative, suspense]
             "The passage conveys a quiet, observant tone with a touch of wistful curiosity and mild unease, …"
[soundtrack] mood #3 via=model V=0.00 A=0.25 T=0.25 tags=[melancholic, contemplative, suspense]
[soundtrack] analysis #4 via=model 1.4s V=2 A=3 T=3 tags=[melancholic, suspense, fear]
             "The passage conveys disbelief, shock, and concern, … about adopting a child from an orphan asylum."
[soundtrack] location section=2 progression=0.455 jump=false
[soundtrack] segment #3 section=2 words=798 via=Exact
```

*2. kódrészlet: Konzol kimenete élő elemzés közben*

A kimenet sorai a lánc lépéseit mutatják:

- **`book opened`:** a plugin megnyitotta és szegmentálta a könyvet.
- **`location` → `segment`:** az olvasó pozíciója (itt egy tartalomjegyzékből indított ugrás, `jump=true`), és a hozzá talált szegmens; a keresés pontos egyezéssel talált (`via=Exact`).
- **`analysis #3`:** a modell válasza az aktuális szegmensre, 1,5 s alatt, indoklással.
- **`mood #3`:** a frontend megkapta a hangulatvektort (a 3 / 2 / 2 értékekből V = 0,00, A = 0,25, T = 0,25), ez vezérli a zenét.
- **`analysis #4`:** a következő szegmens előre-elemzése, mielőtt az olvasó odaérne. A tartalma is jól követi a fejezetet: Rachel asszony megdöbbenése az örökbefogadás hírén magasabb feszültséget kap.
- **Az utolsó két sor:** lapozás ugyanazon a szegmensen belül (`jump=false`), ami nem indít új elemzést.

A modell lokális futtatása erőforrásigényes, ezért erősebb gépet igényel. Az élő elemzéshez legalább 4 GB videomemóriával rendelkező GPU ajánlott. A modell a kontextussal együtt kb. 3 GB-ot foglal, emellett legalább 8 GB RAM, és kb. 2,5 GB tárhely kell a modellfájlnak. GPU nélkül, csak processzoron is működik, de egy gyengébb laptopon egy szegmens elemzése akár percekig is tarthat.

## 5.4 Könnyebb alternatíva: feladatspecifikus modellek

Mivel a Qwen3-4B-nek GPU kell, megvizsgáltam, hogy egy kisebb modell kiválthatja-e, amely gyengébb gépen (és később akár Androidon) is elfutna.

Először négy enkóder modellt próbáltam ki a Hugging Face-ről (valence–arousal regresszió egy nagy és egy kis modellel, érzelemkategóriák, zero-shot osztályozás) 20 változatos Moby Dick-szegmensen. A kész érzelemfelismerő modellek többségét közösségimédia-bejegyzéseken (pl. Reddit, Twitter) vagy rövid, általános mondatokon tanították, szépirodalmi szövegen tanított, az irodalmi hangvételt felismerő modell nem volt sok, feszültséget mérő pedig egy sem.

Sajnos a modellek a skáláknak csak kb. 4–5%-át használták ki, egymással is gyengén egyeztek (Spearman ρ ≈ 0,3), az egyetlen, a teljes kimenetet lefedő zero-shot modell pedig szegmensenként több mint 4,5 percig futott. A Qwen kisebb változata (Qwen3-1.7B) sem vált be: gyorsabb volt, de a skálák összenyomódtak. A tanulság: ezek a kész modellek a feladatra nem elég jók, a Qwen3-4B-t nem tudják kiváltani.

## 5.5 Eredmény: három lehetőség

A korábbiak alapján az elemzés futtatására három lehetőség adódott:

- **A1 – élő elemzés a Qwennel (megvalósítva):** erős, GPU-s gépen a modell az alkalmazás mellett fut, és bármelyik könyvet lapozás közben elemzi.
- **A2 – előre címkézés GPU-n (megvalósítva):** gyengébb gépre a könyveket előre, egy GPU-s környezetben (pl. a Kaggle-on, ahol egy teljes könyv kb. 15 perc) címkézem a Qwennel. A címkéket importálom az alkalmazás gyorsítótárába, és az alkalmazás onnan olvas, a modellnek nem kell futnia. Hátránya, hogy csak az előre feldolgozott könyvekkel működik.
- **B – feladatspecifikus modellek (nincs beépítve):** GPU nélkül is fut az alkalmazás, de gyengébb eredménnyel. Az architektúra lehetővé teszi a cserét, viszont nem építettem be, mert az eredményeik alapján nem érte meg.

Az A1 és az A2 ugyanazt a modellt, sémát és gyorsítótárat használja, így akár kombinálható. A Qwen kimenetének is vannak gyengeségei: az arousal a skála felső része felé tolódik, és a modell mindig három címkét ad, amelyek közül néhány (pl. suspense, melancholic) szinte mindenhol szerepel. Ezért a zene első változata csak a három hangulati értéket használja, a címkéket nem.

# 6. Zene

A rendszer utolsó lépése a hangulat megszólaltatása: ebben a fejezetben a zenei megközelítést, a hangulat zenei leképezését, a hangolás tanulságait és a zene olvasóba kötését mutatom be.

## 6.1 Megközelítés

Először három megközelítést mérlegeltem: előre felvett, ismétlődő zenei sávok rétegezését, kész zeneszámok közötti váltogatást és előre generált MI-zenei klipeket. Ezek közös hátránya, hogy a hangulat csak a sávok hangerejét vagy a számok közti váltást vezérelheti. Ezért végül a szabályalapú zenegenerálás mellett döntöttem. Itt a zene valós időben generálódik a frontendben a Tone.js könyvtárral (Web Audio). Minden zenei paraméter (hangnem, tempó, harmónia, ritmus) külön és folytonosan követheti a hangulatot, felvett hanganyagra pedig nincs szükség.

A stílus ambient: kitartott akkordok, mély alaphang, lassú arpeggio, sok zengetés. Ez illik az olvasáshoz, mert nincs benne figyelmet elvonó dallam, és a rétegek fokozatos változtatása elfedi a hangulatváltásokat. Feszült és mozgalmas részeknél a zene filmzeneszerű irányba mozdul, megjelenik egy pulzus, egy ismétlődő mély motívum (osztinátó) és a disszonancia. A megoldás hátránya az egyszerű, szintetizátoros hangzás.

## 6.2 A hangulat leképezése

A zenei motor egy külön csomag, amely nem függ sem az olvasótól, sem a Tauritól. Egyetlen bemenete a hangulatvektor (`setMood({ valence, arousal, tension })`), így a hangzás önállóan, egy tesztoldalon, csúszkákkal is hangolható volt.

![Oldal a hangzás tesztelésére](03.png)

*4. ábra: oldal a hangzás tesztelésére*

Minden hangulatban szól a zene alapja: egy pad, azaz puha, kitartott akkordok (kb. 5 másodpercenként váltó akkordmenettel és lassú hangszínmozgással), fölötte pedig egy arpeggio (tört akkord), amely az aktuális akkord hangjait egyenként szólaltatja meg. Mindkettő zengetésen keresztül szól. A hangulat ezeknek csak a jellegét változtatja, a többi réteg pedig csak bizonyos hangulatoknál lép be. A három tengely más-más zenei eszközt vezérel:

- **Valence (sötét ↔ világos):** a hangnem (moll, dór, dúr, mindig ugyanazon az alaphangon, így a váltás színezés, nem hangnemugrás), a hangzás fényessége, a zengetés mennyisége és az arpeggio hangszíne (dúrban zenedoboz, egyébként harangszerű hang).
- **Arousal (nyugodt ↔ mozgalmas):** a tempó (56–112 BPM), az arpeggio sűrűsége (félhangoktól a tizenhatodokig) és az akkordok felfutási ideje.
- **Tension (biztonság ↔ fenyegetés):** új rétegek lépnek be: közepes feszültségnél mély alaphang és morajlás, erősnél disszonáns hang az akkordban, a tetőponton magas, kitartott hang és osztinátó. Magas arousal és tension együtt egy halk, szívverésszerű pulzust indít.

A váltások nem ugranak: a folytonos paraméterek (pl. tempó, hangerő) 8 másodperc alatt követik az új hangulatot, a diszkrét változások (hangnem, új réteg) pedig csak a következő akkordváltáskor (kb. 5 másodpercenként) lépnek életbe, kis hiszterézissel a küszöbök körül.

## 6.3 Hangolás

A hangzást a tesztoldalon, fülre hangoltam. Ennek során a következők merültek fel:

- **A feszültséget nem érdemes új, saját karakterű hanggal adni.** Gyakran kellemetlen hangok voltak, amik kilógtak a zenéből. Ehelyett a meglévő hangszerek viselkedésének változása vált be (disszonancia, magas hang az akkordban) és egy tempóhoz kötött ritmikus elem (osztinátó).
- **A sebességeknek felső korlát kell.** Ami a tempóval együtt gyorsul (pulzus, osztinátó), az maximális arousalnál hajszolttá vált (a pulzus percenként 224-et ütött), ezért gyors tempón ritkább osztásra vált.
- **A vidám nem csak dúr.** A dúr szeptimakkord álmodozó, éteri hangzást adott; a vidámsághoz a hangszín, a szárazabb zengetés, a gyorsabb tempó és a folyamatosabb ritmus legalább annyit számított.

Az utolsó lépés nem fülre, hanem adatra hangolás volt. A Qwen címkéi nem egyenletesen oszlanak el: a szegmensek 37%-a 4-es feszültséget kapott. Az eredeti küszöbökkel a tetőpontra szánt rétegek a szegmensek 45%-ában (*A sátán kutyája* című könyvben 80%-ában) szóltak, így elvesztették a hatásukat. Ezért a rétegek küszöbeit a címkék tényleges eloszlásához igazítottam: a tetőpont-rétegek csak a legmagasabb szinten szólnak (a szegmensek kb. 9%-ában), egy minden könyvre közös táblázattal, hogy a nyugodt könyv nyugodt maradjon.

## 6.4 Bekötés az olvasóba

A plugin minden szegmensváltáskor eseményt küld a frontendnek az aktuális szegmens hangulatával (`soundtrack://mood-changed`), a frontend pedig továbbadja a zenei motornak. Az olvasó fejlécébe egy lejátszás/szünet gomb és egy hangerő-szabályzó került; a gomb azért kell, mert a WebView csak felhasználói kattintás után indíthat hangot. Könyv bezárásakor a zene elhallgat. *A sátán kutyája* és az *Anne otthonra talál* című könyvekkel kipróbálva lapozásra és ugrásra a zene követi a hangulatot, és a két könyv hallhatóan másképp szól.

# 7. Eredmények, korlátok, továbblépés

Az utolsó fejezetben összefoglalom, mit ért el a projekt a félév végére, milyen korlátai vannak a jelenlegi megoldásnak, és milyen irányokban lehet továbbfejleszteni.

## 7.1 Eredmények

A félév végére a kitűzött négy lépés végponttól végpontig működik. Az olvasó lapozáskor jelenti a pozíciót, a backend megtalálja a hozzá tartozó szegmenst, a nyelvi modell meghatározza a hangulatát, az eredmény a meghatározott formában a gyorsítótárba kerül, a zene pedig fokozatos átmenettel követi a hangulatot. Erős, GPU-s gépen az elemzés élőben, bármelyik könyvön fut, és jóval gyorsabb az olvasásnál; gyengébb gépen az előre elkészített címkék adják ugyanezt.

## 7.2 Korlátok

A legfontosabb korlát, hogy a hangulatelemzés pontosságát nem mértem: kézi címkék nem készültek, ezért az eredmények értékelése a modellek egymással való összevetésén és a könyvek ismert hangulatán alapul. A modell kimenetének is vannak gyengeségei, továbbá a hangulat szegmensenként, vagyis néhány oldalanként változik, a szegmensen belül nem. A zene hangzása egyszerű, szintetizátoros. Az élő elemzéshez a modellszervert jelenleg kézzel kell elindítani, és az alkalmazást csak asztali gépen, angol nyelvű könyvekkel próbáltam ki.

## 7.3 További fejlesztés

A fejlesztés során a következő továbbfejlesztési lépések merültek fel:

- **Kiértékelés:** kézi címkék a kiértékelő szegmensek egy részén, hogy a modell pontossága mérhető legyen.
- **Könnyebb elemző:** egy saját, kicsi modell tanítása (pl. a Qwen címkéin), amely GPU nélkül, vagy akár Androidon is elfut.
- **Gazdagabb zene:** valódi hangszerminták a szintetizátorok helyett, és a címkék bevonása a hangszerelésbe (például egy-egy címkének dedikált hangszer).
- **Zenei rendező:** egy réteg, amely ismeri az egész könyv címkézését, és tudatosan tervez vele, hogy a zene a közelgő tetőpontra felépülhessen. Felismeri a gyors lapozást, és előre tekint.
- **Tágabb kontextus:** a könyv és a fejezet alaphangulata, valamint a történet állapotának követése, hogy a lokális hangulat ehhez képest értelmeződjön.
- **Felhasználói teszt:** annak mérése, hogy a hangulatkövető zene valóban javítja-e az olvasási élményt, illetve nem csak saját, hanem több felhasználó véleménye alapján megállapítani, mennyire követi le a zene változása az általuk megítélt hangulatot.
