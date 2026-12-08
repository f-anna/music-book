"""The segments of the demo books (docs/zene-terv.md, steps 1 and 5), cut from the exact EPUB files
the app opens, for a full-book Qwen run whose labels are then imported into the app's cache.

Why not segments.jsonl: it was cut from Gutenberg files downloaded on 2026-11-25, and Gutenberg
rebuilds its EPUBs. The app's cache is keyed by the hash of the file it opens, and in the newer Anne
of Green Gables the last segment (the book's ending) was no longer merged with the licence text, so
segments.jsonl leaves it out. segments.jsonl stays frozen (scores refer to its ids); this is a
separate file with the same record format, plus the plugin word count for the import check.

Output (from this directory):
  data/demo_segments.jsonl  every eligible segment of each book (model input as in segments.jsonl)
  data/demo_books.json      per book: file, sha256 (= the app's bookId), segments, plugin words

Usage (standard library only):
  python demo_segments.py baskervilles=C:/.../Hound_of_the_Baskervilles.epub greengables=C:/.../Anne_of_Green_Gables.epub
"""
import argparse
import hashlib
import json
import os
import sys

import segment as sg

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")


def build(key, path):
    with open(path, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    segs = sg.book_segments(path)
    records = []
    for s in segs:
        paragraphs, headings = sg.model_input(s)
        if not sg.eligible(paragraphs):
            continue
        records.append({
            "id": f"{key}-{s['seg_index']:04d}", "book": key, "split": "demo",
            "section": s["section"], "seg_index": s["seg_index"], "plugin_words": s["plugin_words"],
            "words": sum(len(p.split()) for p in paragraphs), "gold": False,
            "headings": headings, "paragraphs": paragraphs,
        })
    info = {"key": key, "file": os.path.basename(path), "sha256": sha, "segments": len(segs),
            "plugin_words": sum(s["plugin_words"] for s in segs), "eligible": len(records)}
    return records, info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("books", nargs="+", metavar="key=path.epub")
    args = ap.parse_args()

    records, infos = [], []
    for arg in args.books:
        key, sep, path = arg.partition("=")
        if not sep or not os.path.exists(path):
            sys.exit(f"expected key=path.epub with an existing file: {arg}")
        recs, info = build(key, path)
        records += recs
        infos.append(info)
        print(f"{key:13} {info['segments']:4} segments, {info['eligible']:4} eligible, "
              f"{info['plugin_words']:7} words, sha256 {info['sha256'][:16]}...")

    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "demo_segments.jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(DATA, "demo_books.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(infos, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"written: data/demo_segments.jsonl ({len(records)} segments), data/demo_books.json")


if __name__ == "__main__":
    main()
