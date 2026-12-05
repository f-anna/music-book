//! Imports a book's labels made in advance (Kaggle, `eval/labeling/qwen_score.py`) into the app's
//! analysis cache, so the app plays it without a running model (docs/zene-terv.md, step 1).
//!
//! Checks before writing anything:
//! - the EPUB is the file the segments were cut from (SHA-256 in `demo_books.json`);
//! - the plugin cuts it into the same segments (count; section and word count per labelled segment).
//!
//! Usage, from the repo root (the app should be closed: it holds the database open):
//!   cargo run -p tauri-plugin-soundtrack --example import_labels -- \
//!     --book baskervilles --epub C:/.../Hound_of_the_Baskervilles.epub \
//!     --labels path/to/qwen3-4b-demo.csv
//! Options: --segments (default eval/labeling/data/demo_segments.jsonl),
//!          --books (default eval/labeling/data/demo_books.json),
//!          --db (default: the app's database, <app data>/com.folio.folioreader/soundtrack/soundtrack.db).
//! The cache key's model is the app's (`SOUNDTRACK_LLM_MODEL`, or the analyser's default).

use std::collections::HashMap;
use std::path::PathBuf;
use std::process::ExitCode;
use std::time::Duration;

use serde::Deserialize;
use tauri_plugin_soundtrack::import::{Label, import_labels};
use tauri_plugin_soundtrack::{MoodAnalysis, Tag};

/// The host app's Tauri identifier (hosts/folioreader/src-tauri/tauri.conf.json).
const APP_IDENTIFIER: &str = "com.folio.folioreader";

#[derive(Deserialize)]
struct BookInfo {
    key: String,
    sha256: String,
    segments: usize,
}

#[derive(Deserialize)]
struct SegmentRecord {
    book: String,
    seg_index: usize,
    section: usize,
    plugin_words: usize,
}

/// A row of qwen_score.py's CSV (the other columns are ignored).
#[derive(Deserialize)]
struct LabelRow {
    segment: String,
    book: String,
    seg_index: usize,
    valence: u8,
    arousal: u8,
    tension: u8,
    tags: String,
    rationale: String,
    seconds: f64,
}

struct Args {
    book: String,
    epub: PathBuf,
    labels: PathBuf,
    segments: PathBuf,
    books: PathBuf,
    db: PathBuf,
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("error: {e}");
            ExitCode::FAILURE
        }
    }
}

fn run() -> Result<(), String> {
    let args = parse_args()?;

    let books: Vec<BookInfo> = serde_json::from_str(&read_text(&args.books)?)
        .map_err(|e| format!("{}: {e}", args.books.display()))?;
    let info = books
        .into_iter()
        .find(|b| b.key == args.book)
        .ok_or_else(|| format!("no book {:?} in {}", args.book, args.books.display()))?;

    let bytes = std::fs::read(&args.epub).map_err(|e| format!("{}: {e}", args.epub.display()))?;
    let sha = sha256_hex(&bytes);
    if sha != info.sha256 {
        return Err(format!(
            "{} is not the file the segments were cut from (sha256 {}..., expected {}...)",
            args.epub.display(),
            &sha[..16],
            &info.sha256[..16]
        ));
    }

    let mut segments = HashMap::new();
    for (n, line) in read_text(&args.segments)?.lines().enumerate().filter(|(_, l)| !l.trim().is_empty()) {
        let r: SegmentRecord =
            serde_json::from_str(line).map_err(|e| format!("{} line {}: {e}", args.segments.display(), n + 1))?;
        if r.book == args.book {
            segments.insert(r.seg_index, r);
        }
    }

    let mut reader = csv::Reader::from_path(&args.labels).map_err(|e| format!("{}: {e}", args.labels.display()))?;
    let mut labels = Vec::new();
    for row in reader.deserialize::<LabelRow>() {
        let row = row.map_err(|e| format!("{}: {e}", args.labels.display()))?;
        if row.book != args.book {
            continue;
        }
        let seg = segments
            .get(&row.seg_index)
            .ok_or_else(|| format!("{}: not in {}", row.segment, args.segments.display()))?;
        let tags = row
            .tags
            .split(';')
            .map(|name| Tag::ALL.into_iter().find(|t| t.name() == name).ok_or_else(|| format!("{}: unknown tag {name:?}", row.segment)))
            .collect::<Result<Vec<_>, _>>()?;
        labels.push(Label {
            seg_index: row.seg_index,
            section_index: seg.section,
            words: seg.plugin_words,
            analysis: MoodAnalysis {
                rationale: row.rationale,
                valence: row.valence,
                arousal: row.arousal,
                tension: row.tension,
                tags,
            },
            elapsed: Duration::from_secs_f64(row.seconds.max(0.0)),
        });
    }
    if labels.is_empty() {
        return Err(format!("no labels for {:?} in {}", args.book, args.labels.display()));
    }
    let mut missing: Vec<usize> = segments.keys().filter(|i| !labels.iter().any(|l| l.seg_index == **i)).copied().collect();
    missing.sort_unstable();

    let report = import_labels(&args.db, bytes, Some(info.segments), &labels)?;
    println!("book     {} ({})", args.book, report.book_id);
    println!("segments {} in the book, {} labelled segments imported", report.segments, report.imported);
    if !missing.is_empty() {
        println!("WARNING  {} labelling segments have no label (failed on Kaggle?): {missing:?}", missing.len());
    }
    println!("model    {}", report.model_id);
    println!("database {}", args.db.display());
    Ok(())
}

/// The same hash as the plugin's `bookId` (SHA-256, lower-case hex).
fn sha256_hex(bytes: &[u8]) -> String {
    use sha2::{Digest, Sha256};
    Sha256::digest(bytes).iter().map(|b| format!("{b:02x}")).collect()
}

fn read_text(path: &PathBuf) -> Result<String, String> {
    std::fs::read_to_string(path).map_err(|e| format!("{}: {e}", path.display()))
}

fn parse_args() -> Result<Args, String> {
    let mut map = HashMap::new();
    let mut it = std::env::args().skip(1);
    while let Some(flag) = it.next() {
        let name = flag.strip_prefix("--").ok_or_else(|| format!("unexpected argument {flag:?}"))?.to_owned();
        let value = it.next().ok_or_else(|| format!("{flag} needs a value"))?;
        map.insert(name, value);
    }
    let mut take = |name: &str| map.remove(name);
    let required = |v: Option<String>, name: &str| v.ok_or_else(|| format!("--{name} is required (see the comment at the top of examples/import_labels.rs)"));
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..");
    let args = Args {
        book: required(take("book"), "book")?,
        epub: required(take("epub"), "epub")?.into(),
        labels: required(take("labels"), "labels")?.into(),
        segments: take("segments").map(PathBuf::from).unwrap_or_else(|| root.join("eval/labeling/data/demo_segments.jsonl")),
        books: take("books").map(PathBuf::from).unwrap_or_else(|| root.join("eval/labeling/data/demo_books.json")),
        db: match take("db") {
            Some(db) => db.into(),
            None => default_db()?,
        },
    };
    if let Some(unknown) = map.keys().next() {
        return Err(format!("unknown option --{unknown}"));
    }
    Ok(args)
}

/// Tauri's `app_data_dir()` for the host app, plus the plugin's path (lib.rs `setup`).
fn default_db() -> Result<PathBuf, String> {
    let base = if cfg!(windows) {
        std::env::var_os("APPDATA").map(PathBuf::from)
    } else if cfg!(target_os = "macos") {
        std::env::var_os("HOME").map(|h| PathBuf::from(h).join("Library/Application Support"))
    } else {
        std::env::var_os("XDG_DATA_HOME")
            .map(PathBuf::from)
            .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".local/share")))
    };
    let base = base.ok_or("cannot find the app data folder; pass --db")?;
    Ok(base.join(APP_IDENTIFIER).join("soundtrack").join("soundtrack.db"))
}
