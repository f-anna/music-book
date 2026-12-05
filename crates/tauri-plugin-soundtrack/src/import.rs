// Importing analyses made outside the app (books labelled in advance on a GPU) into the analysis
// cache, so that the app plays them without a model. Used by `examples/import_labels.rs`.
// Pure Rust module

use std::path::Path;
use std::time::Duration;

use crate::analysis::{LlamaCppAnalyzer, MoodAnalyzer};
use crate::epub::{self, Book};
use crate::models::MoodAnalysis;
use crate::store::{Key, Store};

/// One analysis made elsewhere, with where its tool put the segment: the import checks that the
/// plugin cuts the book the same way, otherwise the analysis would land on different text.
pub struct Label {
    pub seg_index: usize,
    pub section_index: usize,
    /// The segment's word count as the plugin counts it (headings included).
    pub words: usize,
    pub analysis: MoodAnalysis,
    pub elapsed: Duration,
}

pub struct Report {
    /// The app's `bookId`: SHA-256 of the EPUB.
    pub book_id: String,
    pub segments: usize,
    pub imported: usize,
    /// The cache key's model: the app's analyser model (`SOUNDTRACK_LLM_MODEL` or its default).
    pub model_id: String,
}

/// Writes all labels, or none: any mismatch with the plugin's segmentation is an error.
pub fn import_labels(
    db: &Path,
    epub_bytes: Vec<u8>,
    expected_segments: Option<usize>,
    labels: &[Label],
) -> Result<Report, String> {
    let book = Book::open(epub::content_id(&epub_bytes), epub_bytes)?;
    if let Some(expected) = expected_segments {
        if expected != book.segments.len() {
            return Err(format!(
                "the plugin cuts this EPUB into {} segments, the labelling tool into {expected}: \
                 the segmentations differ, nothing imported",
                book.segments.len()
            ));
        }
    }

    let mut errors = Vec::new();
    for label in labels {
        let i = label.seg_index;
        match book.segments.get(i) {
            None => errors.push(format!("#{i}: no such segment (the plugin has {})", book.segments.len())),
            Some(s) if s.section_index != label.section_index || s.words != label.words => errors.push(format!(
                "#{i}: plugin section {} / {} words, labels section {} / {} words",
                s.section_index, s.words, label.section_index, label.words
            )),
            Some(_) => {}
        }
        if let Err(e) = label.analysis.validate() {
            errors.push(format!("#{i}: {e}"));
        }
    }
    if !errors.is_empty() {
        return Err(format!("{} mismatches, nothing imported:\n  {}", errors.len(), errors.join("\n  ")));
    }

    let model_id = LlamaCppAnalyzer::from_env().map_err(|e| e.to_string())?.model_id().to_owned();
    let store = Store::open(db).map_err(|e| format!("cannot open {}: {e}", db.display()))?;
    for label in labels {
        let key = Key { book_hash: &book.id, seg_index: label.seg_index, model_id: &model_id };
        store
            .put(&key, &book.segments[label.seg_index], &label.analysis, label.elapsed)
            .map_err(|e| format!("cannot write #{}: {e}", label.seg_index))?;
    }
    Ok(Report { book_id: book.id, segments: book.segments.len(), imported: labels.len(), model_id })
}
