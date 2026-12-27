from engine.core.contracts import Block
from eval import page_images, parsers
from eval.stage6_gate import read_well, verdict


def cell(sheet, cells, text="", table=None):
    return Block(kind="table" if table else "text", text=text, table=table, locator={"kind": "cell", "sheet": sheet, "cells": cells})


GOLD = [cell("One", "A1", "The heron eats fish."), cell("One", "A3:B4", table=[["Bird", "Price"], ["Heron", "12"]]), cell("Two", "A1", "Granite holds quartz.")]


def test_a_file_read_whole_gets_full_marks_and_the_control_none():
    assert read_well(GOLD, GOLD) == {"words": 1, "cells": 1, "places": "3/3", "control": "0/3"}


def test_a_wrong_place_a_lost_word_and_a_wrong_cell_are_seen():
    got = [cell("One", "A2", "The heron eats."), cell("One", "A3:B4", table=[["Bird", "Price"], ["Heron", "72"]]), GOLD[2]]
    assert read_well(GOLD, got) == {"words": 0.857, "cells": 0.75, "places": "2/3", "control": "0/3"}


def test_a_paragraph_cut_in_two_is_still_found_on_its_page_and_a_moved_one_is_not():
    def on(page, text):
        return Block(kind="text", text=text, locator={"kind": "page", "page": page})
    table = Block(kind="table", text="", table=[["Bird", "Price"]], locator={"kind": "page", "page": 2})
    one, two = "Next visit: Owen Hale will check bay 41 at Dunfell. The limit is 871 kg.", "Next visit: Owen Hale will check bay 50 at Brackwater. The limit is 785 kg."
    gold = [on(1, one), on(2, two), table]
    assert read_well(gold, [on(1, one[:51]), on(1, one[52:]), on(2, two), table])["places"] == "3/3"
    assert read_well(gold, [on(3, one), on(2, two), table])["places"] == "2/3"


def test_a_heading_like_one_on_another_page_is_found_on_its_own():
    def on(page, text):
        return Block(kind="text", text=text, locator={"kind": "page", "page": page})
    table = Block(kind="table", text="", table=[["Bird", "Price"]], locator={"kind": "page", "page": 1})
    gold = [on(1, "Section 1: Dunfell, bay 41"), on(1, "Section 2: Glenhythe store review"), table, on(2, "Section 4: Glenhythe store review")]
    assert read_well(gold, gold)["places"] == "4/4"
    assert read_well(gold, [*gold[:3], on(1, gold[3].text)])["places"] == "3/4"


def test_a_scan_may_lose_some_words_and_other_files_none():
    f = {"state": "done", "words": 0.95, "cells": 1, "places": "3/3", "control": "0/3", "ask": {"right": True, "cited_there": True}}
    assert all(verdict([{**f, "kind": "scan1"}]).values())
    bad = verdict([{**f, "kind": "docx"}, {**f, "kind": "scan3", "places": "2/3", "ask": {"right": True, "cited_there": False}}])
    assert [k for k, v in bad.items() if not v] == ["files_with_text_read_whole", "every_place_right", "answers_right_and_cited"]


def test_a_page_read_right_scores_one_and_a_lost_or_invented_sentence_costs():
    gold = {"text": ["The heron eats fish at dawn.", "Granite holds quartz."], "tables": [], "other": ["Page 7 of the yearbook"]}
    assert parsers.score(gold, {"text": ["Granite holds quartz.", "The heron eats\nfish at dawn", "Page 7 of the yearbook"], "tables": []}) == {"text": 1}
    lost = parsers.score(gold, {"text": ["Granite holds quartz."], "tables": []})["text"]
    invented = parsers.score(gold, {"text": [*gold["text"], "Owls hunt mice in the barn at night."], "tables": []})["text"]
    assert 0.5 < lost < 0.7 and 0.7 < invented < 0.9


def test_tables_are_compared_by_neighbours_with_merged_cells():
    html = "<table><tr><td rowspan='2'>Lamp</td><td colspan=2>Price</td></tr><tr><td>new</td><td>old</td></tr></table>"
    cells = parsers.grid(html)
    assert cells[1, 0] == "Lamp" and cells[0, 2] == "Price" and cells[1, 2] == "old"
    gold = {"text": [], "tables": [cells], "other": []}
    assert parsers.score(gold, parsers.given([["table", html]])) == {"tables": 1}
    swapped = parsers.score(gold, parsers.given([["table", html.replace("new", "x").replace("old", "new")]]))["tables"]
    assert 0 < swapped < 1 and parsers.score(gold, {"text": [], "tables": []}) == {"tables": 0}


def test_the_pages_of_a_section_are_found_by_its_words():
    pages = ["othertext" * 20, parsers.plain("The heron eats fish at dawn beside the slow brown river. " * 3), "granite" * 30]
    assert page_images.pages_of(["The heron eats fish at dawn beside the slow brown river."], pages) == [2]
    assert page_images.pages_of(["Nothing here is on any of the pages of this paper at all."], pages) == []


def test_pictures_help_only_if_they_bring_the_right_page():
    asked = {f"q{n}": {"doc": f"d{n}", "source": "text-image" if n % 2 else "text"} for n in range(8)}
    right = {q: {(i["doc"], 1)} for q, i in asked.items()}
    text = {q: [(i["doc"], p) for p in range(2, 9)] for q, i in asked.items()}  # Never the right page among the first five.
    image = {q: [(i["doc"], 1)] for q, i in asked.items()}
    got = page_images.judge(asked, right, text, image, {q: [] for q in asked})
    assert got["kept"] and got["against_text"]["all"]["control"]["mean"] == 0
    got = page_images.judge(asked, right, text, image, image)  # The free way finds the same pages, so the pictures are not what helps.
    assert [k for k, v in got["rules"].items() if not v] == ["better_than_the_free_way"]


def test_the_free_way_finds_a_page_by_its_words():
    pages = {"a": ["Owls hunt mice at night.", "The heron eats fish at dawn."], "b": ["Granite holds quartz."]}
    assert page_images.by_words({"q": {"query": "What do herons eat?"}}, pages)["q"][0] == ("a", 2)


def test_every_kind_of_page_gets_its_row_and_only_english_ones_decide():
    def page(key, kind, english):
        return {"key": key, "type": kind, "english": english, "gold": {"text": ["The heron eats fish at dawn."], "tables": [], "other": []}}
    pages, full = [page("1", "book", True), page("2", "slides", False)], {"text": ["The heron eats fish at dawn."], "tables": [], "seconds": 1, "error": None}
    got = parsers.judge(pages, {"docling": {"1": {**full, "text": []}, "2": full}, "paddle": {"1": full, "2": full}})
    assert got["by_type"]["book"]["text"] == {"pages": 1, "docling": 0, "paddle": 1} and got["against_docling"]["every English page"]["paddle"]["text"]["mean"] == 1
