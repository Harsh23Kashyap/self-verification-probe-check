from src import chunking


def test_split_on_keyword_paragraphs_and_final_space_join():
    text = "a\n\nb\n\nWait, check.\n\nc\n\nAlternatively x\n\nd\n\ne"
    chunks = chunking.split_chunks(text, is_boundary=lambda p: p.lower().startswith(("wait", "alternatively")))
    assert chunks == ["a\n\nb", "Wait, check.\n\nc", "Alternatively x d e"]


def test_spacy_matcher_keywords():
    # spaCy splits "double-check" into three tokens, so the one-token pattern never fires (same in the released script).
    assert not chunking.opens_new_path("Let me double-check this.")
    assert chunking.opens_new_path("Let me verify this.")
    assert chunking.opens_new_path("I want to MAKE SURE it holds.")
    assert not chunking.opens_new_path("The waiting time is 3.")


def test_merge_forward_and_drop_tail():
    merged, labels = chunking.merge_to_answered(["a", "b", "c", "d"], [None, True, False, None])
    assert merged == ["a\n\nb", "c"]
    assert labels == [True, False]


def test_reasoning_text():
    assert chunking.reasoning_text("x\n\ny</think>final") == "x\n\ny"
