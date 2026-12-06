use std::sync::{Arc, Mutex};

use tauri::{
    Emitter, Manager, Runtime,
    plugin::{Builder, TauriPlugin},
};

mod analysis;
mod commands;
mod epub;
/// For `examples/import_labels.rs` only (pre-labelled books → the analysis cache); not part of the plugin API.
#[doc(hidden)]
pub mod import;
mod models;
mod store;
mod worker;

pub use models::*;

use analysis::LlamaCppAnalyzer;
use store::Store;
use worker::Worker;

/// Event with the mood of the segment being read (payload: `MoodUpdate`; `onMoodChanged` in guest-js).
pub const MOOD_CHANGED: &str = "soundtrack://mood-changed";

/// The state shared by the commands.
#[derive(Default)]
pub(crate) struct Session {
    book: Option<Arc<epub::Book>>,
    /// The last location reported before its book was loaded; handled once `open_book` finishes.
    pending_location: Option<LocationEvent>,
    /// Incremented by `close_book`, so that an `open_book` still in progress does not reopen the book.
    generation: u64,
}

/// Initializes the plugin, loads the commands and returns a `TauriPlugin` instance.
pub fn init<R: Runtime>() -> TauriPlugin<R> {
    Builder::new("soundtrack")
        .invoke_handler(tauri::generate_handler![
            commands::open_book,
            commands::close_book,
            commands::report_location
        ])
        .setup(|app, _api| {
            app.manage(Mutex::new(Session::default()));

            let db_path = app.path().app_data_dir()?.join("soundtrack").join("soundtrack.db");
            let store = match Store::open(&db_path) {
                Ok(store) => {
                    eprintln!("[soundtrack] analysis cache: {}", db_path.display());
                    store
                }
                Err(e) => {
                    eprintln!("[soundtrack] cannot open {}: {e}; analyses are not kept", db_path.display());
                    Store::in_memory()?
                }
            };
            let analyzer = LlamaCppAnalyzer::from_env()?;
            let handle = app.clone();
            let on_mood = Arc::new(move |update: MoodUpdate| {
                if let Err(e) = handle.emit(MOOD_CHANGED, update) {
                    eprintln!("[soundtrack] cannot send {MOOD_CHANGED}: {e}");
                }
            });
            app.manage(Worker::spawn(store, Box::new(analyzer), on_mood));
            Ok(())
        })
        .build()
}
