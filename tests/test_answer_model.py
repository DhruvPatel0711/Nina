import pytest

from eval import answers, smoke
from eval.answer_model import confirm, verdict

ASKED = {f"{part}/oracle/{n}": {"group": str(n), "refuse": part == "refuse"} for part in ("sample", "fresh", "refuse") for n in range(40)}


def rows(right: int, refused: int = 40) -> dict:
    """The first `right` questions of each part answered right, and the first `refused` refused that should be."""
    return {k: {"right": (n := int(k.split("/")[2])) < (refused if i["refuse"] else right), "abstained": n < refused if i["refuse"] else n >= right} for k, i in ASKED.items()}


def papers(wrongly_refused: int, wrongly_answered: int) -> dict:
    return {f"a{n}": {"kind": "answerable", "abstained": n < wrongly_refused} for n in range(50)} | {f"w{n}": {"kind": "withheld", "abstained": n >= wrongly_answered} for n in range(50)}


BEFORE = papers(13, 1)


@pytest.mark.parametrize("new, paper, from_a_note, failed", [
    (rows(30), papers(6, 3), 2, None),
    (rows(10), papers(6, 1), 0, "more right on the sample, whole interval above zero"),  # The control: no change is no gain.
    (rows(30, refused=37), papers(6, 1), 0, "still refuses questions about notes it should refuse"),
    (rows(30), papers(6, 4), 0, "still refuses questions about papers it should refuse"),
    (rows(30), papers(14, 1), 0, "does not refuse more questions about papers"),
    (rows(30), papers(6, 1), 3, "does not answer questions about papers from other notes")])
def test_a_model_is_kept_only_if_it_answers_more_and_still_refuses(new, paper, from_a_note, failed):
    got = verdict(ASKED, rows(10), new, {"old": BEFORE, "new": paper}, from_a_note)
    assert got["keep"] is (failed is None)
    assert failed is None or not got["checks"][failed]


def test_a_reply_about_a_paper_that_never_ended_is_a_mistake_of_the_model_and_another_failure_is_an_error():
    for reason, errors in (("stopped by: length", 0), ("did not answer", 1)):
        paper = papers(6, 1) | {"a49": {"kind": "answerable", "error": reason}, "w49": {"kind": "withheld", "error": reason}}
        got = verdict(ASKED, rows(10), rows(30), {"old": BEFORE, "new": paper}, 0)
        assert bool(got["errors"]) is bool(errors)
        assert errors or (got["summary"]["papers_refused_but_should_answer"]["new"], got["summary"]["papers_answered_but_should_refuse"]["new"]) == (7, 2)


def test_an_error_is_never_a_pass():
    broken = rows(30) | {"sample/oracle/0": {"error": "no answer", "right": False}}
    assert not verdict(ASKED, rows(10), broken, {"old": BEFORE, "new": papers(6, 1)}, 0)["keep"]


@pytest.mark.parametrize("expect, forbid, text, abstained, passed", [
    (["27"], [], "Your latest time is 27 minutes.", False, True),
    (["27"], [], "Your latest time is 127 minutes.", False, False),
    (["214"], ["banana"], "214. BANANA", False, False),
    (["int_|∫|integral"], [], r"It is $\\int_{0}^{1} x\\,dt$.", False, True),
    (None, [], "", True, True),
    (None, [], "Paris", False, False),
    (["214"], [], "", True, False)])
def test_a_smoke_check_passes_only_on_the_expected_answer(expect, forbid, text, abstained, passed):
    assert smoke.judge(expect, forbid, text, abstained) is passed


def test_the_longest_smoke_contexts_reach_the_model_whole():
    long = [c for seed in range(smoke.SEEDS) for c in smoke.cases(seed) if c[0] == "long text"]
    assert all(len(smoke.context(*c[1:4]).evidence) == 5 for c in long)


def test_a_remembered_answer_fails_when_the_values_are_drawn_again():
    one, two = smoke.cases(0), smoke.cases(1)
    drawn = [(a, b) for a, b in zip(one, two) if a[4] and a[4] != b[4]]
    assert len(drawn) >= 27 and one == smoke.cases(0)
    for a, b in drawn:
        answer = lambda case: " ".join(p.split("|")[0].replace("\\", "") for p in case[4])  # noqa: E731
        assert smoke.judge(a[4], [], answer(a), False)
        assert not smoke.judge(b[4], [], answer(a), False), a[3]


def test_the_unseen_questions_need_a_gain_and_the_same_refusals():
    asked = {k: i for k, i in ASKED.items() if not k.startswith("fresh")}
    side = lambda right, refused: {k: r for k, r in rows(right, refused).items() if k in asked}  # noqa: E731
    assert confirm(asked, side(10, 40), side(30, 38))["keep"]
    assert not confirm(asked, side(10, 40), side(30, 37))["keep"]
    assert not confirm(asked, side(10, 40), side(10, 40))["keep"]  # The control: no change is no gain.


def test_a_reply_that_never_ends_counts_as_no_answer_on_the_results_page():
    row = {"kind": "answerable", "paper": "p", "abstained": False, "gold_section_read": True, "cited_gold_section": True, "numbers_in_text": False, "seconds": 1.0, "tokens_in": 1}
    cut = {"kind": "answerable", "error": f"not valid JSON ({answers.CUT_OFF})"}
    assert answers.summary({"a": row, "b": cut})["refused_but_should_answer"]["mean"] == 0.5
    assert answers.summary({"a": row, "b": cut | {"error": "no connection"}})["refused_but_should_answer"]["mean"] == 0.0
