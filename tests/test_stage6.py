from engine.core.contracts import Block
from eval.stage6_gate import read_well, verdict


def cell(sheet, cells, text="", table=None):
    return Block(kind="table" if table else "text", text=text, table=table, locator={"kind": "cell", "sheet": sheet, "cells": cells})


GOLD = [cell("One", "A1", "The heron eats fish."), cell("One", "A3:B4", table=[["Bird", "Price"], ["Heron", "12"]]), cell("Two", "A1", "Granite holds quartz.")]


def test_a_file_read_whole_gets_full_marks_and_the_control_none():
    assert read_well(GOLD, GOLD) == {"words": 1, "cells": 1, "places": "3/3", "control": "0/3"}


def test_a_wrong_place_a_lost_word_and_a_wrong_cell_are_seen():
    got = [cell("One", "A2", "The heron eats."), cell("One", "A3:B4", table=[["Bird", "Price"], ["Heron", "72"]]), GOLD[2]]
    assert read_well(GOLD, got) == {"words": 0.857, "cells": 0.75, "places": "2/3", "control": "0/3"}


def test_a_scan_may_lose_some_words_and_other_files_none():
    f = {"state": "done", "words": 0.95, "cells": 1, "places": "3/3", "control": "0/3", "ask": {"right": True, "cited_there": True}}
    assert all(verdict([{**f, "kind": "scan1"}]).values())
    bad = verdict([{**f, "kind": "docx"}, {**f, "kind": "scan3", "places": "2/3", "ask": {"right": True, "cited_there": False}}])
    assert [k for k, v in bad.items() if not v] == ["files_with_text_read_whole", "every_place_right", "answers_right_and_cited"]
