import { invoke } from '@tauri-apps/api/core';
import { listen, type UnlistenFn } from '@tauri-apps/api/event';

// The input types of the plugin (the counterparts of `src/models.rs`). 
// Structurally they match the adapter types; 
// later both will come from a generated `soundtrack-types` package.

export interface Locator {
  bookId: string;
  href: string;
  sectionIndex: number;
  progression: number;
  totalProgression?: number;
  text?: { highlight?: string };
}

export interface LocationEvent {
  locator: Locator;
  chapterTitle?: string;
  isJump: boolean;
  visibleText?: string;
}

// The plugin's output (the counterparts of `MoodVector`, `MoodUpdate` in `src/models.rs`).

/** The closed tag list (`Tag` in `src/models.rs`). */
export type Tag =
  | 'calm' | 'cheerful' | 'humorous' | 'tender' | 'melancholic' | 'grief' | 'solemn' | 'mysterious'
  | 'ominous' | 'fear' | 'suspense' | 'anger' | 'violence' | 'chaos' | 'triumph' | 'contemplative';

export interface MoodVector {
  /** -1..1 */
  valence: number;
  /** 0..1 */
  arousal: number;
  /** 0..1 */
  tension: number;
  tags: Tag[];
  /** 1 for a valid analysis. */
  confidence: number;
}

export interface MoodUpdate {
  bookId: string;
  /** The segment's index in the plugin's segmentation. */
  segment: number;
  mood: MoodVector;
  /** The model's reason; for debugging only (may give the plot away). */
  rationale: string;
  source: 'cache' | 'model';
}

export const MOOD_CHANGED = 'soundtrack://mood-changed';

/**
 * Called with the mood of the segment being read: on a page turn into a segment with a cached
 * analysis, or when a model analysis of the current segment finishes. Nothing is sent for a
 * segment without an analysis: keep the previous mood.
 */
export function onMoodChanged(cb: (update: MoodUpdate) => void): Promise<UnlistenFn> {
  return listen<MoodUpdate>(MOOD_CHANGED, e => cb(e.payload));
}

/** Sends the EPUB to the backend as a raw body. Resolves to the book id (SHA-256 of the content). */
export async function openBook(data: Blob): Promise<string> {
  return invoke<string>('plugin:soundtrack|open_book', new Uint8Array(await data.arrayBuffer()));
}

export async function closeBook(): Promise<void> {
  await invoke('plugin:soundtrack|close_book');
}

export async function reportLocation(location: LocationEvent): Promise<void> {
  await invoke('plugin:soundtrack|report_location', { location });
}
