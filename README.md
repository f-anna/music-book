# Mood-following background music for an e-book reader

A university project (independent laboratory, autumn 2026). A feature for an e-book reader that plays background music matching the mood of the passage being read, and moves the music gradually as the mood changes.

The full write-up (decisions, dead ends, results; in Hungarian): [`docs/report.md`](docs/report.md).

## How it works

```
page turn → reading position → segment (300–800 words) → mood analysis (language model)
          → mood vector (valence, arousal, tension) → SQLite cache → generative music
```

1. **Context:** the reader (a fork of [FolioReader](https://github.com/bastonta/FolioReader): Tauri v2 + React + Foliate.js) reports the position on every page turn. The backend opens the EPUB itself, splits it into segments, and finds the current segment from the visible text.
2. **Analysis:** the segment's mood comes from the **Qwen3-4B-Instruct-2507** language model, served by llama.cpp's `llama-server` with a JSON schema constraint.
3. **Structured output:** a fixed, validated JSON (valence, arousal and tension on a 1–5 scale, tags, a short rationale), cached in SQLite.
4. **Music:** rule-based ambient music generated in real time (Tone.js). Valence drives the key and colour, arousal the tempo and density, tension the layers that come in (low drone, dissonance, ostinato, pulse); all changes are gradual.

The analysis can run in two ways:

- **live**, when `llama-server` runs on the machine (with a GPU a segment takes seconds);
- **pre-labelled**: books are labelled in advance in a GPU environment (e.g. Kaggle), the labels are imported into the app's cache, and the app plays without a model.

![The reader with a book open; the music controls are in the header](docs/02.png)

## Repository layout

```
crates/tauri-plugin-soundtrack/   Rust Tauri plugin: EPUB and segmentation (epub.rs), analysis (analysis/),
                                  SQLite cache (store.rs), background worker (worker.rs), label import (examples/)
packages/adapter-foliate/         Foliate.js view → our own Locator (the only reader-specific code)
packages/music-engine/            generative music engine (Tone.js), setMood({ valence, arousal, tension });
                                  dev/: test page with sliders
hosts/folioreader/                the FolioReader fork (git submodule) the feature is wired into
eval/                             model selection and labelling experiments (Python, notes)
docs/                             the semester report, the music plan and tuning notes
```

## Running it on your own machine

### Prerequisites

- **Git**
- **Node.js** 20+ and npm
- **Rust** 1.85+ (`rustup`)
- Tauri v2 platform dependencies ([guide](https://v2.tauri.app/start/prerequisites/)):
  - **Windows:** Microsoft C++ Build Tools ("Desktop development with C++") and WebView2 (usually already installed on Windows 10/11);
  - **Linux:** `libwebkit2gtk-4.1-dev`, `build-essential`, `curl`, `wget`, `file`, `libssl-dev`, `libayatana-appindicator3-dev`, `librsvg2-dev`;
  - **macOS:** Xcode Command Line Tools.

### 1. Clone and install

The FolioReader fork is a submodule, so clone with `--recurse-submodules`:

```bash
git clone --recurse-submodules https://github.com/f-anna/music-book.git
cd music-book
npm install                       # our packages (music engine, adapter, plugin JS API)
cd hosts/folioreader
npm install                       # the reader's dependencies
```

### 2. Try the music engine on its own (no model, no reader)

From the repository root:

```bash
npm run dev -w music-engine
```

A test page opens in the browser. Set the mood by hand with the **valence / arousal / tension sliders** or the **presets** (e.g. `calm, bright`, `tense, slow`, `action`); below them is the engine's current state (key, tempo, active layers). Sound starts only after you press **Start** (browsers allow audio only after a user click).

![The music engine's test page](docs/03.png)

### 3. Start the language model (for live analysis)

1. Download a prebuilt llama.cpp from the [releases](https://github.com/ggml-org/llama.cpp/releases): the CUDA build for an NVIDIA GPU (on Windows also the matching `cudart-…` zip, unpacked into the same folder), the Vulkan build for other GPUs, or the CPU build without a GPU.
2. Download the model (2.5 GB): [`Qwen3-4B-Instruct-2507-Q4_K_M.gguf`](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/blob/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf).
3. Start the server:

   ```bash
   llama-server -m Qwen3-4B-Instruct-2507-Q4_K_M.gguf -c 4096 -ngl 99 --host 127.0.0.1 --port 8080
   ```

   - `-ngl 99` puts the whole model on the GPU (leave it out without a GPU);
   - `-c 4096` is the context needed for the longest segments to fit.

Recommended hardware: a GPU with at least 4 GB of video memory and 8 GB of RAM (16 GB is comfortable). It also works without a GPU, but on a weaker machine analysing one segment can take minutes.

The app looks for the server at `http://127.0.0.1:8080`; set `SOUNDTRACK_LLM_URL` for another address.

### 4. Run the app

```bash
cd hosts/folioreader
npm run tauri dev
```

1. Open an English EPUB book (e.g. from [Project Gutenberg](https://www.gutenberg.org/)) from the local library.
2. Press the play button in the reader's header (the volume is next to it).
3. Turn pages: the terminal shows the position, the segment found and the analysis, and the music follows the mood.

```text
[soundtrack] segment #3 section=2 words=798 via=Exact text="Accordingly after tea Mrs. Rachel set out; …"
[soundtrack] analysis #3 via=model 1.5s V=3 A=2 T=2 tags=[melancholic, contemplative, suspense]
```

Without a running model the reader and the segmentation still work, but no analysis is made, so the music stays on the neutral mood (only the base chords and the arpeggio).

### 5. (Optional) Import labels made in advance

For a book that plays without a model, the labels have to be made in advance in a GPU environment ([`eval/labeling/labeling.ipynb`](eval/labeling/labeling.ipynb), [`qwen_score.py`](eval/labeling/qwen_score.py)) and imported into the app's cache (close the app first):

```bash
cargo run -p tauri-plugin-soundtrack --example import_labels -- \
  --book baskervilles --epub path/to/Hound_of_the_Baskervilles.epub \
  --labels path/to/qwen3-4b-demo.csv
```

The import checks that the EPUB is the same file and that the plugin cuts it into the same segments that were labelled. The label files are not in the repository.

## Limitations

- The accuracy of the analysis is not measured (there are no manual labels); the tags do not affect the music yet.
- The mood changes per segment (every few pages).
- The music has a simple, synthesizer sound.
- `llama-server` has to be started by hand; the app has only been tried on desktop, with English books.

Further development directions are in section 7 of the [report](docs/report.md).
