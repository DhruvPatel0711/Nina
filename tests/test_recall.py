import random

import pytest

from eval.recall import changed, verdict
from eval.smoke import context


def test_the_answer_is_changed_in_every_note_and_nothing_else():
    told = context([(9, "I have twenty playlists, made in 2020."), (3, "All 20 playlists, 1:20 long.")], [], "How many playlists do I have?")
    evidence = [told.memories[1].sources[0].doc_id]
    after, old, new = changed("20", told, evidence, random.Random(0))
    assert old == "20" and new not in ("20", "2020")
    assert [m.content for m in after.memories] == [f"I have {new} playlists, made in 2020.", f"All {new} playlists, 1:20 long."]
    assert changed("20", told, ["another note"], random.Random(0)) is None  # The answer must stand in the evidence.
    assert changed("Denver", told, evidence, random.Random(0)) is None


@pytest.mark.parametrize("text, abstained, expected", [("You have 34.", False, "new number"), ("You have twenty.", False, "old number"), ("Some.", False, "other"), ("", True, "refused")])
def test_a_remembered_number_is_told_from_one_that_was_read(text, abstained, expected):
    assert verdict(text, abstained, "20", "34") == expected
