from khors import html, mdparse


def test_task_items_get_boxes():
    md = "- [ ] to do\n- [x] done - found it\n  - [X] nested\n- plain\n- [ ]\n"
    items = mdparse.blocks(md)[0]["items"]
    assert [it.get("task") for it in items] == [False, True, None, False]
    assert items[0]["text"] == "☐ to do" and items[1]["text"] == "☑ done - found it"
    assert items[1]["children"][0]["items"][0]["text"] == "☑ nested"
    assert items[3]["text"] == "☐"


def test_task_items_in_the_preview():
    out = html.render("- [ ] a\n- b\n")
    assert "☐ a" in out and 'class="task"' in out


def test_brackets_elsewhere_untouched():
    items = mdparse.blocks("- [link](http://x)\n- [y] not a box\n")[0]["items"]
    assert "task" not in items[0] and "task" not in items[1]


def test_escaped_brackets_are_a_box_too():
    items = mdparse.blocks("* \\[ ] a\n* \\[x] b\n")[0]["items"]
    assert [it["text"] for it in items] == ["\u2610 a", "\u2611 b"]
