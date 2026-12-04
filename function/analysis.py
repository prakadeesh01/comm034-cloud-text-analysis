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

WORD_RE = re.compile(r"[^\W\d_]+")
SENTENCE_END_RE = re.compile(r"[.!?]+[\"')\]\u201d\u2019_*]*\s+(?=[\"'(\[\u201c\u2018_*]*[A-Z0-9])")
PARAGRAPH_RE = re.compile(r"\n\s*\n")
LAST_WORD_RE = re.compile(r"(\w+)\W*$")
ABBREVIATIONS = frozenset({"mr", "mrs", "ms", "dr", "st", "prof", "jr", "sr", "vs", "etc"})

ANALYSES = ("word_frequency", "sentence_starts", "sentence_lengths")
TOP_WORDS = 50
TOP_STARTS = 30


def tokenize(text):
    """Split text into lowercase words made only of letters (any alphabet).

    Args:
        text: raw text.
    Returns:
        List of words.
    """
    return WORD_RE.findall(text.lower())


def is_abbreviation(word):
    """Check whether a word before a full stop is a title or an initial.

    Args:
        word: the word directly before the full stop, original case.
    Returns:
        True if the full stop should not end the sentence.
    """
    return word.lower() in ABBREVIATIONS or (len(word) == 1 and word.isupper() and word != "I")


def split_sentences(text):
    """Split text into sentences.

    A sentence ends at . ! or ? (plus any closing quotes, brackets or emphasis
    marks such as _) when the next one starts with a capital letter or digit,
    and always at a paragraph break. Titles such as Mr. and initials such as J.
    do not end a sentence.

    Args:
        text: raw text.
    Returns:
        List of sentences that contain at least one word.
    """
    sentences = []
    for paragraph in PARAGRAPH_RE.split(text):
        paragraph = " ".join(paragraph.split())
        start = 0
        for m in SENTENCE_END_RE.finditer(paragraph):
            last = LAST_WORD_RE.search(paragraph[start:m.start() + 1])
            if paragraph[m.start()] == "." and last and is_abbreviation(last.group(1)):
                continue
            sentences.append(paragraph[start:m.end()].strip())
            start = m.end()
        sentences.append(paragraph[start:].strip())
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


def sentence_starts(text, top_n=TOP_STARTS, sentences=None):
    """Count the most common first words of sentences.

    Args:
        text: raw text.
        top_n: number of words to return.
        sentences: optional pre-split sentences, so the text is split only once.
    Returns:
        List of {"word", "count"} dicts, most common first.
    """
    if sentences is None:
        sentences = split_sentences(text)
    counts = Counter(tokenize(s)[0] for s in sentences)
    return [{"word": w, "count": c} for w, c in counts.most_common(top_n)]


def sentence_lengths(text, sentences=None):
    """Summarise sentence lengths in words.

    Args:
        text: raw text.
        sentences: optional pre-split sentences, so the text is split only once.
    Returns:
        Dict with count, mean, median, std (population), min and max.
    """
    if sentences is None:
        sentences = split_sentences(text)
    lengths = [len(tokenize(s)) for s in sentences]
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


def analyse(text, selected=ANALYSES):
    """Run only the selected analyses, splitting sentences at most once.

    Args:
        text: raw text.
        selected: analysis names to run.
    Returns:
        Dict keyed by analysis name.
    """
    needs_sentences = "sentence_starts" in selected or "sentence_lengths" in selected
    sentences = split_sentences(text) if needs_sentences else None
    runners = {
        "word_frequency": lambda: word_frequency(text),
        "sentence_starts": lambda: sentence_starts(text, sentences=sentences),
        "sentence_lengths": lambda: sentence_lengths(text, sentences=sentences),
    }
    return {name: runners[name]() for name in selected}