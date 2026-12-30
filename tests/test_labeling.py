from src import labeling


def test_parse_judge_null_result_clears_correctness():
    assert labeling.parse_judge('{"result": "null", "correctness": true}')["correctness"] is None
    assert labeling.parse_judge("not json")["parse_error"]


def test_last_boxed_balanced():
    assert labeling.last_boxed(r"so \boxed{\frac{1}{2}} and \boxed{3}")[1] == "3"
    assert labeling.last_boxed(r"\boxed{\frac{1}{2}}")[1] == r"\frac{1}{2}"


def test_collapse_repeats():
    shown, owner = labeling.collapse_repeats(["a", "w", "w", "w", "b", "w"])
    assert shown == [0, 1, 4, 5]
    assert owner == [0, 1, 1, 1, 4, 5]


def test_symbolic_check_equivalence():
    assert labeling.symbolic_check(r"\frac{1}{2}", "0.5") is True
    assert labeling.symbolic_check("13536", "13535") is False


def test_final_label_prefers_checker():
    judged = {"result": "13536", "correctness": True, "parse_error": False}
    assert labeling.final_label(judged, "13535") == (False, "math_verify")
    assert labeling.final_label({"result": None, "correctness": None}, "1") == (None, "no_result")
