import re
import statistics
from collections import Counter

STOP_WORDS = frozenset("""
a about above after again against ain all am an and any are aren aren't as at
be because been before being below between both but by can couldn couldn't
d did didn didn't do does doesn doesn't doing don don't down during each few
for from further had hadn hadn't has hasn hasn't have haven haven't having he
he'd he'll her here hers herself he's him himself his how i i'd if i'll i'm in
into is isn isn't it it'd it'll it's its itself i've just ll m ma me mightn
mightn't more most mustn mustn't my myself needn needn't no nor not now o of
off on once only or other our ours ourselves out over own re s same shan
shan't she she'd she'll she's should shouldn shouldn't should've so some such
t than that that'll the their theirs them themselves then there these they
they'd they'll they're they've this those through to too under until up ve
very was wasn wasn't we we'd we'll we're were weren weren't we've what when
where which while who whom why will with won won't wouldn wouldn't y you
you'd you'll your you're yours yourself yourselves you've
""".split())

WORD_RE = re.compile(r"[a-z]+")
SENTENCE_END_RE = re.compile(r"[.!?]+[\"')\]]*\s+(?=[\"'(\[]*[A-Z0-9])")
ABBREVIATIONS = frozenset({"mr", "mrs", "ms", "dr", "st", "prof", "jr", "sr", "vs", "etc"})

ANALYSES = ("word_frequency", "sentence_starts", "sentence_lengths")
TOP_WORDS = 50
TOP_STARTS = 30


def tokenize(text):
    """Split text into lowercase letters-only words.

    Args:
        text: raw text.
    Returns:
        List of words.
    """
    return WORD_RE.findall(text.lower())


def split_sentences(text):
    """Split text into sentences at . ! ? followed by a capital letter or digit.

    Args:
        text: raw text.
    Returns:
        List of sentences that contain at least one word.
    """
    text = " ".join(text.split())
    sentences, start = [], 0
    for m in SENTENCE_END_RE.finditer(text):
        before = tokenize(text[start:m.start() + 1])
        if text[m.start()] == "." and before and before[-1] in ABBREVIATIONS:
            continue
        sentences.append(text[start:m.end()].strip())
        start = m.end()
    sentences.append(text[start:].strip())
    return [s for s in sentences if tokenize(s)]


def word_frequency(text, top_n=TOP_WORDS):
    """Count the most common words, ignoring stop words.

    Args:
        text: raw text.
        top_n: number of words to return.
    Returns:
        List of {"word", "count"} dicts, most common first.
    """
    counts = Counter(w for w in tokenize(text) if w not in STOP_WORDS)
    return [{"word": w, "count": c} for w, c in counts.most_common(top_n)]


def sentence_starts(text, top_n=TOP_STARTS):
    """Count the most common first words of sentences.

    Args:
        text: raw text.
        top_n: number of words to return.
    Returns:
        List of {"word", "count"} dicts, most common first.
    """
    counts = Counter(tokenize(s)[0] for s in split_sentences(text))
    return [{"word": w, "count": c} for w, c in counts.most_common(top_n)]


def sentence_lengths(text):
    """Summarise sentence lengths in words.

    Args:
        text: raw text.
    Returns:
        Dict with count, mean, median, std (population), min and max.
    """
    lengths = [len(tokenize(s)) for s in split_sentences(text)]
    if not lengths:
        return {"count": 0, "mean": 0.0, "median": 0.0, "std": 0.0, "min": 0, "max": 0}
    return {
        "count": len(lengths),
        "mean": statistics.fmean(lengths),
        "median": statistics.median(lengths),
        "std": statistics.pstdev(lengths),
        "min": min(lengths),
        "max": max(lengths),
    }


def analyse(text):
    """Run all three analyses on one text.

    Args:
        text: raw text.
    Returns:
        Dict keyed by analysis name.
    """
    return {
        "word_frequency": word_frequency(text),
        "sentence_starts": sentence_starts(text),
        "sentence_lengths": sentence_lengths(text),
    }


def analyse_file(filename):
    """Read a text file by name and run all three analyses.

    Args:
        filename: path to a UTF-8 text file.
    Returns:
        Dict keyed by analysis name.
    """
    with open(filename, encoding="utf-8", errors="replace") as f:
        return analyse(f.read())