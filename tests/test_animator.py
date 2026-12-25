from dataclasses import fields

import pytest

from desk_rat.core import BUBBLE, CHARACTERS, HANDOVER, Animator, Frame


def test_idle_cycle_and_wake():
    anim = Animator("mouse", 100)
    assert anim.frame(100).act == "idle"
    assert anim.frame(102.25).blink > 0.95
    assert anim.frame(110).snack == 1
    assert anim.frame(116).snack == 0
    asleep = anim.frame(130)
    assert asleep.sleep == asleep.blink == 1
    anim.tap(130.1)
    key = anim.frame(130.11)
    assert key.sleep == 0 and key.left > 0.65 and not key.right and key.act == "type"
    assert anim.frame(140).act == "snack"
    anim.pointer(140.2, dx=60)
    assert anim.frame(140.4).lean == 1
    assert anim.frame(140.4).look == 1
    assert anim.frame(141.2).act == "idle"
    anim.pet(142)
    assert anim.frame(142.49).blink > 0.95
    assert anim.frame(143.1).act == "idle"


def test_fast_typing_and_mouse_priority():
    a = Animator("dwarf", 0)
    for n in range(101):
        a.tap(n / 18)
        f = a.frame(n / 18 + 0.04)
        assert f.side == n % 2
        assert (f.left if n % 2 == 0 else f.right) > 0.95
        assert 0 <= f.burst < 0.1 and not f.caption
    end = 100 / 18
    a.pointer(end + 0.10, dx=4)
    assert a.frame(end + 0.11).act == "type"
    a.pointer(end + 0.14, clicked=True)
    click = a.frame(end + 0.20)
    assert click.act == "mouse" and click.click > 0.9 and click.burst == 1
    a.tap(end + 0.29)
    assert not a.frame(end + 0.30).click
    assert a.frame(end + 0.91).left == a.frame(end + 0.91).right == 0


def test_only_current_caption_has_a_short_lifetime():
    a = Animator("jerboa", 0)
    a.tap(1, "Space")
    f = a.frame(1.06)
    assert f.caption == "Space" and "Space" not in repr(f)
    assert not next(field for field in fields(Frame) if field.name == "caption").repr
    a.tap(1.1, "C")
    assert a.frame(1.16).caption == "C"
    assert "Space" not in str(vars(a))
    assert a.frame(1.101 + BUBBLE).caption == ""
    assert a._caption == ""
    for action in (lambda: a.pointer(4.31, clicked=True), lambda: a.pet(4.31), a.clear_caption):
        a.tap(4.2, "F3")
        action()
        assert a.frame(4.32).caption == ""


@pytest.mark.parametrize("species", CHARACTERS)
def test_each_animal_can_arrive_and_handover_clears_caption(species):
    a = Animator("mouse" if species != "mouse" else "fancy", 0)
    a.tap(0.9, "Esc")
    a.change(species, 1)
    assert not a._caption
    a.tap(1.1, "B")
    a.pointer(1.1, clicked=True)
    f = a.frame(1 + HANDOVER / 2)
    assert f.incoming == species and f.progress == pytest.approx(0.5)
    assert f.act == "switch" and not f.caption
    assert a.frame(1.01 + HANDOVER).character == species
    assert a.frame(1.1 + HANDOVER).act == "idle"


def test_switch_queue_finishes_the_visible_shift_and_uses_last_choice():
    a = Animator("mouse", 0)
    a.change("unknown", 1)
    assert not a.incoming
    a.change("dwarf", 1)
    for n in range(20):
        a.change(CHARACTERS[n % len(CHARACTERS)], 1.02 + n / 20)
    a.change("golden", 2.3)
    assert a.selected == "golden" and a.incoming == "dwarf"
    f = a.frame(1.01 + HANDOVER)
    assert f.character == "dwarf" and f.incoming == "golden"
    a.change("jerboa", 4.1)
    a.change("golden", 4.2)
    assert not a.queued
    assert a.frame(1.05 + HANDOVER * 2).character == "golden" and not a.incoming


def test_typing_glance_uses_burst_timing_then_recovers_without_delaying_input():
    a = Animator("gerbil", 0)
    a.tap(1, "A")
    instant = a.frame(1)
    assert instant.left and instant.sneak > 0 and instant.gaze > 0 and instant.caption == "A"
    for i in range(1, 17):
        t = 1 + i / 24
        a.tap(t)
        f = a.frame(t + 0.037)
        active, other = (f.left, f.right) if i % 2 == 0 else (f.right, f.left)
        assert active > 0.98 and other < 0.25
        assert f.perk == 0
    # The gaze can move while the paws alternate, without flipping on every key.
    assert f.gaze < -0.80
    release = a.frame(t + 0.32)
    assert release.perk > 0.99 and not release.sneak and not release.left and not release.right
    idle = a.frame(t + BUBBLE + 0.02)
    assert idle.act == "idle" and not idle.sneak and not idle.perk


def test_sneaking_click_reaches_button_and_rebounds_once():
    a = Animator("dwarf", 0)
    a.pointer(1, 2)
    glance = a.frame(1)
    assert glance.gaze < 0 and not glance.lean
    reaching = a.frame(1.08)
    assert 0 < reaching.lean < reaching.reach < 1
    a.reset(2)
    a.pointer(2.1, clicked=True)
    pressed = a.frame(2.165)
    assert pressed.reach == 1 and pressed.click > 0.99 and pressed.sneak > 0.95
    a.pointer(2.23, dx=1)
    assert a.frame(2.25).perk > 0.98
    a.tap(2.26)
    assert a.frame(2.27).reach == a.frame(2.27).perk == 0
    a.pet(2.28)
    assert a.frame(2.31).sneak == a.frame(2.31).perk == 0
