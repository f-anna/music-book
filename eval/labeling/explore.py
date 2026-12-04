"""A first look at the encoder scores, without hand labels (plausibility, not accuracy).

Uses the fixed aggregations of LABELING_GUIDE.md §5 (V = p10, A = p90, T = high; quartile cuts
pooled over all scored segments) and the combination C1 (pert V/A, emolit T and tags):
- per-book profiles (z-scored means) and the tags each book gets most often;
- correlations between the dimensions (do A and T add something beyond V?);
- the most extreme segments per dimension, with their first words, to read;
- position in the book: does tension rise towards the end?

Tag mapping: the draft EmoLit -> tag table (TAG_MAP; from the calibration test), a tag is on if
its segment score is in the top quarter of that tag's scores, at most 3 per segment.

Standard library only. Usage: python3 explore.py   (writes data/scores/explore.md too)
"""
import csv
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "common")]
import aggregate as ag  # noqa: E402
import metrics as mt  # noqa: E402

DATA = os.environ.get("LABELING_DATA", os.path.join(HERE, "data"))
SCORES = os.path.join(DATA, "scores")

DIMS = {"V": ("pert", "V", "p10"), "A": ("pert", "A", "p90"), "T": ("emolit", "T", "high")}
TAG_MAP = {
    "calm": ["calmness", "relief"],
    "cheerful": ["joy", "amusement", "optimism"],
    "humorous": ["amusement"],
    "tender": ["caring", "love"],
    "melancholic": ["sadness", "nostalgia", "disappointment"],
    "grief": ["grief", "despair"],
    "solemn": ["faith"],
    "mysterious": ["curiosity", "doubt", "surprise"],
    "ominous": ["fear", "nervousness"],
    "fear": ["fear"],
    "suspense": ["nervousness", "fear", "excitement"],
    "anger": ["anger", "annoyance"],
    "violence": ["anger", "pain", "disgust"],
    "chaos": ["fear", "surprise"],
    "triumph": ["pride", "joy", "excitement"],
    "contemplative": ["curiosity", "calmness"],
}

out_lines = []


def emit(s=""):
    print(s)
    out_lines.append(s)


def load(model):
    by = {}
    with open(os.path.join(SCORES, f"{model}.csv"), newline="") as f:
        for r in csv.DictReader(f):
            r["kind"] = "passage"
            by.setdefault(r["segment"], []).append(r)
    return by


def zscores(values):
    mu, sd = statistics.mean(values), statistics.pstdev(values) or 1.0
    return [(v - mu) / sd for v in values]


def main():
    segs = {}
    with open(os.path.join(DATA, "segments.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            segs[r["id"]] = r
    pert, emolit = load("pert"), load("emolit")
    ids = sorted(set(pert) & set(emolit), key=lambda i: (segs[i]["book"], segs[i]["seg_index"]))
    by_model = {"pert": pert, "emolit": emolit}

    # dimension values per segment
    val = {}
    for d, (m, col, agg) in DIMS.items():
        rows = [r for i in ids for r in by_model[m][i]]
        cuts = ag.pooled_cuts(rows, col)
        val[d] = {i: ag.aggregate(by_model[m][i], col, cuts)[agg] for i in ids}
    z = {d: dict(zip(ids, zscores([val[d][i] for i in ids]))) for d in DIMS}

    # tags (C1)
    tag_score = {t: {} for t in TAG_MAP}
    for i in ids:
        rs = emolit[i]
        w = [int(r["words"]) for r in rs]
        for t, emos in TAG_MAP.items():
            tag_score[t][i] = sum(x * sum(float(r[f"raw:{e}"]) for e in emos) for r, x in zip(rs, w)) / sum(w)
    cut = {t: ag.quantile(list(tag_score[t].values()), 0.75) for t in TAG_MAP}
    pct = {t: {i: sum(v <= s for v in tag_score[t].values()) / len(ids) for i, s in tag_score[t].items()}
           for t in TAG_MAP}
    tags = {}
    for i in ids:
        on = [t for t in TAG_MAP if tag_score[t][i] >= cut[t]]
        tags[i] = sorted(on, key=lambda t: -pct[t][i])[:3]

    emit(f"# Encoder scores: a first look without hand labels\n\n{len(ids)} segments (validation + test), "
         "C1: V = pert p10, A = pert p90, T = emolit high. Values are z-scores over all segments "
         "(0 = average, +1 = one standard deviation above).\n")

    # 1. book profiles
    emit("## Book profiles (mean z-score; most frequent tags, % of segments)\n")
    emit("| Book | Split | n | V | A | T | Top tags |")
    emit("|---|---|---|---|---|---|---|")
    books = sorted({segs[i]["book"] for i in ids}, key=lambda b: (segs[next(i for i in ids if segs[i]['book'] == b)]["split"], b))
    for b in books:
        bi = [i for i in ids if segs[i]["book"] == b]
        counts = {t: sum(t in tags[i] for i in bi) for t in TAG_MAP}
        top = sorted(counts, key=lambda t: -counts[t])[:4]
        emit(f"| {b} | {segs[bi[0]]['split']} | {len(bi)} | "
             + " | ".join(f"{statistics.mean(z[d][i] for i in bi):+.2f}" for d in DIMS)
             + " | " + ", ".join(f"{t} {100 * counts[t] / len(bi):.0f}%" for t in top) + " |")

    # 2. correlations between dimensions
    emit("\n## Correlations between the dimensions (Spearman, all segments)\n")
    emit("| | V | A | T |")
    emit("|---|---|---|---|")
    for a in DIMS:
        emit(f"| {a} | " + " | ".join(f"{mt.spearman([val[a][i] for i in ids], [val[b][i] for i in ids]):+.2f}"
                                       for b in DIMS) + " |")
    emit("\nWithin books (mean of per-book Spearman), to remove the between-book differences:\n")
    for a, b in (("V", "A"), ("V", "T"), ("A", "T")):
        per = []
        for bk in books:
            bi = [i for i in ids if segs[i]["book"] == bk]
            per.append(mt.spearman([val[a][i] for i in bi], [val[b][i] for i in bi]))
        emit(f"- {a}–{b}: {statistics.mean(per):+.2f} (books from {min(per):+.2f} to {max(per):+.2f})")

    # 3. tag frequencies overall
    emit("\n## Tag frequency (% of segments with the tag)\n")
    emit(", ".join(f"{t} {100 * sum(t in tags[i] for i in ids) / len(ids):.0f}%"
                   for t in sorted(TAG_MAP, key=lambda t: -sum(t in tags[i] for i in ids))))
    emit("\n(Each tag is on for its top quarter by construction; the share is below 25% when other "
         "tags rank higher in the same segment.) Tag pairs that share an emotion (fear: ominous, "
         "fear, suspense, chaos) cannot be told apart well by this mapping.")

    # 4. extremes
    emit("\n## Extremes (read them: does the label fit?)\n")
    for d, name in (("T", "tension"), ("A", "arousal"), ("V", "valence")):
        order = sorted(ids, key=lambda i: z[d][i])
        for label, part in ((f"highest {name}", order[::-1][:5]), (f"lowest {name}", order[:5])):
            emit(f"**{label}**\n")
            for i in part:
                text = " ".join(segs[i]["paragraphs"])[:160].replace("|", "/")
                emit(f"- `{i}` z={z[d][i]:+.2f} tags={','.join(tags[i])}: {text}…")
            emit()

    # 5. position in the book
    emit("## Tension by position in the book (mean z of T per fifth of the book)\n")
    emit("| Book | 1st | 2nd | 3rd | 4th | 5th |")
    emit("|---|---|---|---|---|---|")
    for b in books:
        bi = [i for i in ids if segs[i]["book"] == b]
        fifths = [bi[k * len(bi) // 5:(k + 1) * len(bi) // 5] for k in range(5)]
        emit(f"| {b} | " + " | ".join(f"{statistics.mean(z['T'][i] for i in f):+.2f}" for f in fifths) + " |")

    # 6. the valence models: agreement, and the book order with mean vs p10
    vmodels = ["pert", "litbert_base", "litbert_large", "fiction_seq"]
    vagg = {}
    for m in vmodels:
        by = load(m) if m != "pert" else pert
        rows = [r for i in ids for r in by[i]]
        cuts = ag.pooled_cuts(rows, "V")
        vagg[m] = {a: {i: ag.aggregate(by[i], "V", cuts)[a] for i in ids} for a in ("mean", "p10")}
    for a in ("mean", "p10"):
        emit(f"\n## Agreement between the valence models (Spearman, segment {a})\n")
        emit("| | " + " | ".join(vmodels) + " |")
        emit("|---|" + "---|" * len(vmodels))
        for x in vmodels:
            emit(f"| {x} | " + " | ".join(f"{mt.spearman([vagg[x][a][i] for i in ids], [vagg[y][a][i] for i in ids]):+.2f}"
                                         for y in vmodels) + " |")
    emit("\n## Book order by valence: mean vs p10 (mean z-score per book, most positive first)\n")
    for m in ("pert", "litbert_base"):
        for a in ("mean", "p10"):
            zz = dict(zip(ids, zscores([vagg[m][a][i] for i in ids])))
            prof = {b: statistics.mean(zz[i] for i in ids if segs[i]["book"] == b) for b in books}
            emit(f"- {m}, {a}: " + ", ".join(f"{b} {v:+.2f}" for b, v in sorted(prof.items(), key=lambda x: -x[1])))

    with open(os.path.join(SCORES, "explore.md"), "w") as f:
        f.write("\n".join(out_lines) + "\n")


if __name__ == "__main__":
    main()
