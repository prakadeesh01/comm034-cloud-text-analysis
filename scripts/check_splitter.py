import glob
import os
import sys

import nltk
from nltk.tokenize import sent_tokenize

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "function"))
from analysis import split_sentences, tokenize  # noqa: E402

DEFAULT_OUT = os.path.join(os.path.dirname(__file__), "splitter_results.txt")


def boundaries(sentences):
    """Turn a sentence list into the set of word positions where sentences end.

    Args:
        sentences: list of sentence strings covering the whole text.
    Returns:
        Set of cumulative word counts at each sentence end.
    """
    ends, total = set(), 0
    for s in sentences:
        n = len(tokenize(s))
        if n:
            total += n
            ends.add(total)
    return ends


def compare(text):
    """Score my sentence boundaries against NLTK punkt's.

    Args:
        text: raw text.
    Returns:
        Tuple of (my count, punkt count, precision, recall, F1).
    """
    mine, ref = boundaries(split_sentences(text)), boundaries(sent_tokenize(text))
    hits = len(mine & ref)
    p = hits / len(mine) if mine else 0.0
    r = hits / len(ref) if ref else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return len(mine), len(ref), p, r, f1


def run(folder, out_path):
    """Score every .txt file in a folder, print the table and save it.

    Args:
        folder: folder containing the text files.
        out_path: file the results table is written to.
    Returns:
        None.
    """
    paths = sorted(glob.glob(os.path.join(folder, "*.txt")), key=os.path.getsize, reverse=True)
    if not paths:
        sys.exit(f"no .txt files in {folder}")
    lines = [f"{'file':38s} {'mine':>6s} {'punkt':>6s} {'prec':>6s} {'recall':>6s} {'F1':>6s}"]
    scores = []
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as f:
            n_mine, n_ref, p, r, f1 = compare(f.read())
        scores.append((p, r, f1))
        lines.append(f"{os.path.basename(path)[:38]:38s} {n_mine:6d} {n_ref:6d} {p:6.3f} {r:6.3f} {f1:6.3f}")
    p, r, f1 = (sum(col) / len(scores) for col in zip(*scores))
    lines.append(f"{f'mean of {len(scores)} files':38s} {'':6s} {'':6s} {p:6.3f} {r:6.3f} {f1:6.3f}")
    table = "\n".join(lines)
    print(table)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(table + "\n")
    print(f"\nsaved to {out_path}")


if __name__ == "__main__":
    nltk.download("punkt_tab", quiet=True)
    folder = sys.argv[1] if len(sys.argv) > 1 else "SampleTexts"
    out_path = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUT
    run(folder, out_path)