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
    assert len([b for b in bs if b.action == "file"]) == 8   # list capped at 8
    for b in bs:
        assert 0 <= b.x and b.x + b.w <= W and 0 <= b.y and b.y + b.h <= H
    for i, a in enumerate(bs):
        for b in bs[i + 1:]:
            assert (a.x + a.w <= b.x or b.x + b.w <= a.x or
                    a.y + a.h <= b.y or b.y + b.h <= a.y), (a, b)


def test_render_sizes():
    sel = Selector(["a.wav"])
    sel.warning = "No eye data"
    assert sel.render().size == (W, H)
    assert Selector([]).render().size == (W, H)
    assert render_message("Session saved").size == (W, 300)
