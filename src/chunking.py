"""Split a reasoning trace into chunks at paragraphs that open a new reasoning path.

Reimplements the chunking rule described in Section 3.1 and Table 3 of arXiv 2504.05419:
paragraphs are separated by blank lines, and a paragraph containing one of seven
keywords (token match, case-insensitive) starts a new chunk. Two behaviours of the
authors' released script are kept on purpose because the released probe was trained
on chunks made that way: paragraphs inside a chunk are joined by a blank line, and
the paragraphs of the final chunk are joined by a single space.
"""
import functools

KEYWORDS = ("wait", "double-check", "alternatively", "make sure", "another way", "verify", "to confirm")


@functools.lru_cache(maxsize=1)
def _matcher():
    import spacy
    from spacy.matcher import Matcher

    nlp = spacy.load("en_core_web_sm")
    matcher = Matcher(nlp.vocab)
    for phrase in KEYWORDS:
        matcher.add(phrase, [[{"LOWER": w} for w in phrase.split()]])
    return nlp, matcher


def opens_new_path(paragraph):
    # The patterns match on lowercased token text only, so the tokenizer alone gives the same
    # matches as the full pipeline the released script runs, much faster.
    nlp, matcher = _matcher()
    return len(matcher(nlp.make_doc(paragraph))) > 0


def reasoning_text(completion):
    """Text the model wrote inside its think block (the prompt already ends with '<think>\\n')."""
    if "<think>" in completion:
        return completion.split("<think>\n")[1].split("</think>")[0]
    return completion.split("</think>")[0]


def split_chunks(trace, is_boundary=opens_new_path):
    chunks, current = [], []
    for paragraph in trace.split("\n\n"):
        if is_boundary(paragraph):
            if current:
                chunks.append("\n\n".join(current))
            current = [paragraph]
        else:
            current.append(paragraph)
    if current:
        chunks.append(" ".join(current))
    return chunks


def merge_to_answered(chunks, results):
    """Merge chunks forward so that each merged chunk ends at a chunk with a correctness label.

    results[i] is None when chunk i reaches no intermediate answer, else a bool.
    Chunks after the last answered chunk are dropped, as in the released code.
    """
    merged, labels, start = [], [], 0
    for i, r in enumerate(results):
        if r is not None:
            merged.append("\n\n".join(chunks[start:i + 1]))
            labels.append(bool(r))
            start = i + 1
    return merged, labels
