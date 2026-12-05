"""Segment-level mood ratings from Qwen3-4B (llama-server) for the labelling segments.

The same request as the plugin's LlamaCppAnalyzer (mood-analysis branch): the v4 prompt and
schema of eval/qwen3-llamacpp/RESULTS.md, temperature 0, max_tokens 300, seed 42; an invalid
answer is retried with seed 43, then 44. One request per segment.

Model input: the segment's paragraphs (segments.jsonl), whitespace-normalised and joined with a
space, like the plugin's segment text, but without headings (as for the encoders, §3), so the
encoder and Qwen scores are on exactly the same text.

Output: data/scores/<name>.csv, one row per segment (valence, arousal, tension, tags, rationale,
timings), and data/scores/<name>.json with run information. Resumable: segments already in the
CSV are skipped; the file is flushed after every segment. Segments are taken in round-robin
order across the books, so a run that stops early still covers every book evenly. A segment
that stays invalid after the retries is not written (a rerun tries it again) and is listed at
the end.

Memory: run it with the app (tauri dev) closed; in WSL also close VS Code if it swaps.
Needs a running llama-server with -c 3072 (not the app's 2048: the longest gold segment is
1469 words, ~2000 tokens, plus ~470 for the prompt and 300 for the answer), e.g.
  nohup ~/tools/llama.cpp/build/bin/llama-server -m ~/models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \\
    -c 3072 -t 4 --host 127.0.0.1 --port 8080 > ~/llama-server.log 2>&1 &

Usage (standard library only; from this directory):
  nohup python3 qwen_score.py --select gold > qwen_score.log 2>&1 &
  python3 qwen_score.py --select gold --limit 3          # quick check first
  options: --select gold|evaltest|train|all  --name qwen3-4b  --server URL  --no-thinking (Qwen3-1.7B)
           --segments FILE (default data/segments.jsonl)
  the demo books (demo_segments.py): --segments data/demo_segments.jsonl --select all --name qwen3-4b-demo
"""
import argparse
import csv
import itertools
import json
import os
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("LABELING_DATA", os.path.join(HERE, "data"))
SEGMENTS = os.path.join(DATA, "segments.jsonl")
SCORES = os.path.join(DATA, "scores")

PROMPT_VERSION = 4
SEEDS = (42, 43, 44)  # temperature 0: a retry only helps with a different seed
REQUEST_TIMEOUT = 1800  # s; one slow (swapping) request can take minutes
SERVER_WAIT = 900  # s to wait for an unreachable / still loading server before giving up

# --- v4 prompt and schema (eval/qwen3-llamacpp/RESULTS.md; analysis/prompt.rs in the plugin) ---

TAG_DEFS = {
    "calm": "peaceful, nothing is happening",
    "cheerful": "light, happy, good spirits",
    "humorous": "comic, ironic, playful",
    "tender": "affection, friendship, intimacy",
    "melancholic": "wistful sadness, longing",
    "grief": "loss, mourning, death of someone close",
    "solemn": "grave, dignified, religious or ceremonial",
    "mysterious": "the unknown, enigma, the uncanny; not merely dark",
    "ominous": "foreboding, a sense that something bad will happen",
    "fear": "characters are afraid, terror",
    "suspense": "uncertain outcome, the reader holds their breath",
    "anger": "rage, defiance, hostility",
    "violence": "physical struggle, killing, injury",
    "chaos": "confusion, disorder, things falling apart",
    "triumph": "victory, exultation, pride",
    "contemplative": "reflection, philosophy, inner thought",
}
TAGS = list(TAG_DEFS)
SCALE = {"enum": [1, 2, 3, 4, 5]}
# Property order matters: the grammar follows it, and rationale must come first.
SCHEMA = {
    "type": "object",
    "properties": {
        "rationale": {"type": "string", "maxLength": 400},
        "valence": SCALE,
        "arousal": SCALE,
        "tension": SCALE,
        "tags": {"type": "array", "items": {"enum": TAGS}, "minItems": 1, "maxItems": 3},
    },
    "required": ["rationale", "valence", "arousal", "tension", "tags"],
    "additionalProperties": False,
}
SYSTEM = (
    "You rate the mood of a passage from a novel, to drive adaptive background music. "
    "Judge the emotional atmosphere the reader experiences, not the plot. "
    "Rate each scale with an integer from 1 to 5:\n"
    "valence: 1 = grief, despair, horror; 2 = sad, gloomy, unpleasant; 3 = neutral or mixed; "
    "4 = pleasant, warm, affectionate, amusing; 5 = joyful, elated.\n"
    "arousal: 1 = still, sleepy; 2 = quiet, reflective; 3 = moderate activity; "
    "4 = lively, agitated; 5 = frantic, violent action.\n"
    "tension: 1 = relaxed, safe; 2 = slight unease; 3 = noticeable suspense; "
    "4 = strong suspense or threat; 5 = extreme danger, climax.\n"
    "Calibration: most passages of a novel sit in the middle of the scales (2-4). "
    "Use 1 or 5 only when the passage clearly and strongly calls for it, "
    "and rate each scale independently of the others.\n"
    "tags: the 1-3 tags that best describe the dominant feeling, from this list only:\n"
    + "".join(f"- {t}: {d}\n" for t, d in TAG_DEFS.items())
    + "rationale: one sentence of at most 20 words. Answer with JSON only."
)

FIELDS = ["segment", "book", "split", "seg_index", "words", "valence", "arousal", "tension",
          "tags", "rationale", "seed", "attempts", "prompt_tokens", "output_tokens", "seconds"]


class Invalid(Exception):
    """The answer is not a valid MoodAnalysis (worth a retry with another seed)."""


def validate(content):
    """-> dict with the five fields, or raises Invalid. llama.cpp enforces the enums, but not
    the array bounds reliably, and a truncated answer (max_tokens) is not JSON at all."""
    try:
        a = json.loads(content)
    except json.JSONDecodeError as e:
        raise Invalid(f"not JSON ({e}): {content[:200]!r}")
    if not isinstance(a, dict) or set(a) != set(SCHEMA["required"]):
        raise Invalid(f"fields: {sorted(a) if isinstance(a, dict) else type(a).__name__}")
    for k in ("valence", "arousal", "tension"):
        if type(a[k]) is not int or not 1 <= a[k] <= 5:
            raise Invalid(f"{k} = {a[k]!r}")
    tags = a["tags"]
    if not isinstance(tags, list) or not 1 <= len(tags) <= 3 or len(set(tags)) != len(tags) \
            or any(t not in TAG_DEFS for t in tags):
        raise Invalid(f"tags = {tags!r}")
    if not isinstance(a["rationale"], str) or not a["rationale"].strip():
        raise Invalid("empty rationale")
    return a


# --- server ------------------------------------------------------------------------------------

def http_json(url, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def call(server, fn, log):
    """Run fn(); while the server is unreachable or still loading (503), wait and retry."""
    deadline = time.monotonic() + SERVER_WAIT
    while True:
        try:
            return fn()
        except urllib.error.HTTPError as e:
            if e.code != 503 or time.monotonic() > deadline:
                raise
            log(f"  server loading (503), waiting... ({server})")
        except (urllib.error.URLError, ConnectionError) as e:
            if time.monotonic() > deadline:
                raise SystemExit(f"llama-server not reachable at {server}: {e}")
            log(f"  server not reachable ({e}), waiting...")
        time.sleep(15)


def model_id(server, log):
    models = call(server, lambda: http_json(f"{server}/v1/models"), log)
    return models["data"][0]["id"]


def rate(server, text, no_thinking, log):
    """-> (analysis, seed, attempts, prompt_tokens, output_tokens, seconds); raises Invalid."""
    errors = []
    for attempt, seed in enumerate(SEEDS, 1):
        body = {
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
            "temperature": 0,
            "seed": seed,
            "max_tokens": 300,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "mood", "schema": SCHEMA}},
        }
        if no_thinking:
            body["chat_template_kwargs"] = {"enable_thinking": False}
        t0 = time.perf_counter()
        try:
            resp = call(server, lambda: http_json(f"{server}/v1/chat/completions", body,
                                                  REQUEST_TIMEOUT), log)
        except TimeoutError:
            # another seed would be just as slow; skip the segment (a rerun tries it again)
            raise Invalid(f"timed out after {REQUEST_TIMEOUT} s (swapping?)")
        except urllib.error.HTTPError as e:
            # e.g. 400 when prompt + answer exceed the context (-c); not fixed by another seed
            raise Invalid(f"HTTP {e.code}: {e.read()[:300]!r}")
        dt = time.perf_counter() - t0
        try:
            analysis = validate(resp["choices"][0]["message"]["content"])
        except Invalid as e:
            errors.append(f"seed {seed}: {e}")
            log(f"  invalid answer (seed {seed}): {e}")
            continue
        usage = resp.get("usage", {})
        return (analysis, seed, attempt, usage.get("prompt_tokens"),
                usage.get("completion_tokens"), dt)
    raise Invalid("; ".join(errors))


# --- segments ----------------------------------------------------------------------------------

def select(records, which):
    if which == "gold":
        return [r for r in records if r["gold"]]
    if which == "evaltest":
        return [r for r in records if r["split"] in ("validation", "test")]
    if which == "train":
        return [r for r in records if r["split"] == "train"]
    return records


def round_robin(records):
    """Book by book in turn (each book in reading order), so a partial run covers all books."""
    books = {}
    for r in sorted(records, key=lambda r: (r["book"], r["seg_index"])):
        books.setdefault(r["book"], []).append(r)
    return [r for group in itertools.zip_longest(*books.values()) for r in group if r]


def done_ids(path):
    if not os.path.exists(path):
        return set()
    with open(path, newline="", encoding="utf-8") as f:
        return {r["segment"] for r in csv.DictReader(f)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--select", default="gold", choices=["gold", "evaltest", "train", "all"])
    ap.add_argument("--name", default="qwen3-4b", help="output file name in data/scores/")
    ap.add_argument("--server", default=os.environ.get("SOUNDTRACK_LLM_URL", "http://127.0.0.1:8080"))
    ap.add_argument("--no-thinking", action="store_true",
                    help="send enable_thinking: false (hybrid models such as Qwen3-1.7B)")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--segments", default=SEGMENTS,
                    help="the segment file (default: data/segments.jsonl; demo books: data/demo_segments.jsonl)")
    args = ap.parse_args()
    server = args.server.rstrip("/")

    def log(s):
        print(s, flush=True)

    with open(args.segments, encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]
    os.makedirs(SCORES, exist_ok=True)
    out = os.path.join(SCORES, f"{args.name}.csv")
    done = done_ids(out)
    todo = [r for r in round_robin(select(records, args.select)) if r["id"] not in done][:args.limit]
    if not todo:
        log(f"nothing to do ({args.select}: all {len(done)} rated in {out})")
        return

    model = model_id(server, log)
    log(f"{model} at {server}; {len(todo)} segments to go ({args.select}, {len(done)} already done)")
    started = time.strftime("%Y-%m-%d %H:%M:%S")
    new = not os.path.exists(out)
    failed, times, retries = [], [], 0
    with open(out, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            writer.writeheader()
        for n, r in enumerate(todo, 1):
            text = " ".join(" ".join(r["paragraphs"]).split())
            try:
                a, seed, attempts, p_tok, o_tok, dt = rate(server, text, args.no_thinking, log)
            except Invalid as e:
                failed.append(r["id"])
                log(f"[{n}/{len(todo)}] {r['id']} FAILED after {len(SEEDS)} attempts: {e}")
                continue
            retries += attempts - 1
            writer.writerow({"segment": r["id"], "book": r["book"], "split": r["split"],
                             "seg_index": r["seg_index"], "words": r["words"],
                             "valence": a["valence"], "arousal": a["arousal"],
                             "tension": a["tension"], "tags": ";".join(a["tags"]),
                             "rationale": a["rationale"], "seed": seed, "attempts": attempts,
                             "prompt_tokens": p_tok, "output_tokens": o_tok,
                             "seconds": round(dt, 1)})
            f.flush()
            times.append(dt)
            eta = sum(times) / len(times) * (len(todo) - n)
            log(f"[{n}/{len(todo)}] {r['id']} {dt:.0f}s V{a['valence']} A{a['arousal']} "
                f"T{a['tension']} [{', '.join(a['tags'])}] \"{a['rationale']}\" "
                f"(ETA {eta / 3600:.1f} h)")

    info_path = os.path.join(SCORES, f"{args.name}.json")
    runs = []
    if os.path.exists(info_path):
        with open(info_path, encoding="utf-8") as f:
            runs = json.load(f)
    runs.append({"model": model, "server": server, "prompt_version": PROMPT_VERSION,
                 "segment_file": os.path.basename(args.segments),
                 "no_thinking": args.no_thinking, "select": args.select, "segments": len(times),
                 "failed": failed, "retries": retries,
                 "s_per_segment": round(sum(times) / len(times), 1) if times else None,
                 "started": started, "finished": time.strftime("%Y-%m-%d %H:%M:%S")})
    with open(info_path, "w", encoding="utf-8") as f:
        json.dump(runs, f, indent=2)
    log(f"done: {len(times)} rated, {len(failed)} failed{': ' + ', '.join(failed) if failed else ''}, "
        f"{retries} retries; {out}")


if __name__ == "__main__":
    main()
