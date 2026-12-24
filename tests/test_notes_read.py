import pytest

from eval import noise
from eval.notes_read import judge

ASKED = {f"new/oracle/{n}": {"group": str(n), "bench": "oracle", "kind": "k", "refuse": n >= 40} for n in range(80)}


def rows(right: int, refused: int, wrong: int = 5) -> dict:
    """Of 40 questions to answer: `right` right, `wrong` wrong, the rest refused. Of 40 to refuse: `refused` refused."""
    return {q: {"right": n < right or 40 <= n < 40 + refused, "abstained": right + wrong <= n < 40 + refused} for n, q in enumerate(ASKED)}


@pytest.mark.parametrize("new, failed", [
    (rows(25, 35), None),
    (rows(10, 35), "more right, whole interval above zero"),  # The control: no change is no gain.
    (rows(25, 34), "refuses at least as many that it should refuse"),
    (rows(20, 35, wrong=20), "shown answers are right at least as often")])
def test_more_notes_are_kept_only_if_every_rule_holds(new, failed):
    got = judge(ASKED, rows(10, 35), new)
    assert got["keep"] is (failed is None)
    assert failed is None or not got["checks"][failed]


def test_a_reply_that_never_ended_is_not_a_shown_answer_and_an_error_is_never_a_pass():
    cut = rows(25, 35) | {"new/oracle/39": {"right": False, "abstained": False, "cut_off": True}}
    assert judge(ASKED, rows(10, 35), cut)["summary"]["answers_shown"]["new"] == 35
    assert not judge(ASKED, rows(10, 35), cut | {"new/oracle/0": {"right": False, "error": "no answer"}})["keep"]


def test_there_are_twenty_different_invented_notes_and_not_more():
    assert len(set(noise.SAID)) == 20
    with pytest.raises(ValueError):
        noise.run(read=21)
