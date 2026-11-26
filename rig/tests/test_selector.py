from pupilrig.selector import H, MAX_MINUTES, MIN_MINUTES, W, Selector, render_message


def press(sel, action, arg=None):
    b = next(b for b in sel.buttons() if b.action == action and b.arg == arg)
    return sel.click(b.x + b.w // 2, b.y + b.h // 2)


def test_first_file_selected_by_default_and_click_selects():
    sel = Selector(["a.wav", "b.wav"])
    assert sel.selected == 0
    assert not press(sel, "file", 1)
    assert sel.selected == 1


def test_presets_and_adjust_with_clamping():
    sel = Selector(["a.wav"], minutes=20)
    press(sel, "minutes", 10)
    assert sel.minutes == 10
    press(sel, "adjust", -5)
    press(sel, "adjust", -5)
    assert sel.minutes == MIN_MINUTES
    sel.minutes = MAX_MINUTES
    press(sel, "adjust", 5)
    assert sel.minutes == MAX_MINUTES


def test_start_requires_a_file():
    assert press(Selector(["a.wav"]), "start")
    empty = Selector([])
    assert empty.selected is None and not press(empty, "start")


def test_click_outside_buttons_does_nothing():
    sel = Selector(["a.wav"])
    assert not sel.click(5, 5) and sel.selected == 0 and sel.minutes == 20


def test_buttons_fit_on_panel_and_do_not_overlap():
    sel = Selector([f"f{i}.wav" for i in range(20)])
    bs = sel.buttons()
    assert len([b for b in bs if b.action == "file"]) == 8   # 8 rows per page
    assert {b.action for b in bs} >= {"page"}
    for b in bs:
        assert 0 <= b.x and b.x + b.w <= W and 0 <= b.y and b.y + b.h <= H
    for i, a in enumerate(bs):
        for b in bs[i + 1:]:
            assert (a.x + a.w <= b.x or b.x + b.w <= a.x or
                    a.y + a.h <= b.y or b.y + b.h <= a.y), (a, b)


def test_paging_selection_is_global():
    sel = Selector([f"f{i}.wav" for i in range(20)])
    assert sel.pages == 3 and sel.page == 0
    assert [b.arg for b in sel.buttons() if b.action == "file"] == list(range(8))
    assert not press(sel, "page", 1) and sel.page == 1
    assert [b.arg for b in sel.buttons() if b.action == "file"] == list(range(8, 16))
    press(sel, "file", 9)
    assert sel.selected == 9
    press(sel, "page", 1)
    assert [b.arg for b in sel.buttons() if b.action == "file"] == list(range(16, 20))
    assert not any(b.action == "page" and b.arg == 1 for b in sel.buttons())   # no next on last page
    press(sel, "page", -1)
    press(sel, "page", -1)
    assert sel.page == 0 and sel.selected == 9
    assert press(sel, "start")


def test_no_page_buttons_for_a_single_page():
    sel = Selector([f"f{i}.wav" for i in range(8)])
    assert sel.pages == 1 and not any(b.action == "page" for b in sel.buttons())


def test_page_buttons_do_not_overlap_rows_or_title():
    sel = Selector([f"f{i}.wav" for i in range(20)])
    sel.page = 1
    bs = sel.buttons()
    assert {b.arg for b in bs if b.action == "page"} == {-1, 1}
    for i, a in enumerate(bs):
        for b in bs[i + 1:]:
            assert (a.x + a.w <= b.x or b.x + b.w <= a.x or
                    a.y + a.h <= b.y or b.y + b.h <= a.y), (a, b)


def test_render_with_pages_and_long_labels():
    files = ["naturalstories/" + "very_long_name_" * 8 + f"{i}.wav" for i in range(12)]
    sel = Selector(files)
    sel.page = 1
    assert sel.render().size == (W, H)


def test_render_with_markers_pages_and_long_labels():
    files = ["naturalstories/" + "very_long_name_" * 8 + f"{i}.wav" for i in range(12)]
    sel = Selector(files, statuses=["complete", "partial", None] * 4)
    sel.page = 1
    assert sel.render().size == (W, H)
    assert Selector(["a.wav"], statuses=["complete"]).render().size == (W, H)


def test_statuses_length_must_match_files():
    import pytest
    with pytest.raises(ValueError):
        Selector(["a.wav", "b.wav"], statuses=["complete"])


def test_marker_pixels_drawn_for_recorded_files_only():
    from pupilrig.selector import ROW_H
    def row_pixels(statuses):
        sel = Selector(["a.wav", "b.wav", "c.wav"], statuses=statuses)
        img = sel.render()
        return [img.crop((48, 90 + i * ROW_H, 88, 90 + i * ROW_H + ROW_H - 8)).tobytes() for i in range(3)]
    plain, marked = row_pixels(None), row_pixels(["complete", "partial", None])
    assert marked[0] != plain[0] and marked[1] != plain[1] and marked[2] == plain[2]
    assert marked[0] != marked[1]


def test_render_sizes():
    sel = Selector(["a.wav"])
    sel.warning = "No eye data"
    assert sel.render().size == (W, H)
    assert Selector([]).render().size == (W, H)
    assert render_message("Session saved").size == (W, 300)


def test_fit_truncates_with_ellipsis_to_width():
    from PIL import Image, ImageDraw
    from pupilrig.selector import ELLIPSIS, _fit, _font
    d, f = ImageDraw.Draw(Image.new("RGB", (10, 10))), _font(28)
    assert _fit(d, "a.wav", f, 400) == "a.wav"
    out = _fit(d, "x" * 100, f, 300)
    assert out.endswith(ELLIPSIS) and d.textlength(out, font=f) <= 300


def test_page_indicator_fits_between_page_buttons():
    from PIL import Image, ImageDraw
    from pupilrig.selector import PAGE_BTN_W, PREV_X, NEXT_X, _font
    d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    assert d.textlength("page 99/99", font=_font(28)) + 8 <= NEXT_X - (PREV_X + PAGE_BTN_W)


def test_selected_file_is_shown_even_when_its_page_is_not():
    sel = Selector([f"f{i}.wav" for i in range(20)])
    press(sel, "file", 3)
    before = sel.render().crop((40, 662, 728, 702)).tobytes()
    press(sel, "page", 1)
    assert sel.render().crop((40, 662, 728, 702)).tobytes() == before   # same "Selected: f3.wav" line
    press(sel, "file", 9)
    assert sel.render().crop((40, 662, 728, 702)).tobytes() != before
