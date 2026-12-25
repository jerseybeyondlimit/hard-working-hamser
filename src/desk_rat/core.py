"""Animation state. All times are monotonic seconds supplied by the caller."""

from dataclasses import dataclass, field
from math import cos, pi, sin

HANDOVER = 2.8
BUBBLE = 0.48
CHARACTERS = ("mouse", "fancy", "golden", "dwarf", "gerbil", "jerboa")
NAMES = dict(zip(CHARACTERS, ("小家鼠", "花枝鼠", "金丝熊", "三线仓鼠", "沙鼠", "长耳跳鼠"), strict=True))


def clamp(value, low=0.0, high=1.0):
    return min(high, max(low, value))


def smooth(value):
    u = clamp(value)
    return u * u * (3 - 2 * u)


@dataclass(frozen=True, slots=True)
class Frame:
    character: str
    act: str
    time: float
    since: float = 0.0
    left: float = 0.0
    right: float = 0.0
    look: float = 0.0
    blink: float = 0.0
    lean: float = 0.0
    sleep: float = 0.0
    snack: float = 0.0
    click: float = 0.0
    side: int = 0
    burst: float = 1.0
    incoming: str = ""
    progress: float = 0.0
    # A label only lives long enough to draw the current bubble.
    caption: str = field(default="", repr=False)
    # Expression envelopes, independent of which illustration is in use.
    sneak: float = 0.0
    perk: float = 0.0

    @property
    def reach(self):
        """Fingertips lead the shoulder and land even on a stationary click."""
        return max(1 - (1 - self.lean) ** 2, smooth(self.click / 0.65))

    @property
    def gaze(self):
        if self.act == "mouse":
            # Look at the desk mouse first, then track pointer motion.
            bias = self.sneak * (1 - 0.62 * smooth(self.lean))
            return clamp(self.look - bias, -1, 1)
        return self.look


class Animator:
    def __init__(self, character: str, now: float):
        self.character = character
        self.start = self.last = now
        self.action = "idle"
        self.tap_times = [-100.0, -100.0]
        self.side = 1
        self.lean_time = -100.0
        self.lean_start = -100.0
        self.click_time = -100.0
        self.last_key = -100.0
        self.typing_start = now
        self.look = 0.0
        self.incoming = self.queued = ""
        self.change_time = now
        self._caption = ""

    @property
    def selected(self):
        return self.queued or self.incoming or self.character

    def change(self, which: str, now: float):
        if which not in CHARACTERS or which == self.selected:
            return
        if self.incoming:
            # Finish the visible handover and skip intermediate selections.
            self.queued = which if which != self.incoming else ""
            return
        self.reset(now)
        self.incoming = which
        self.change_time = now

    def reset(self, now):
        self.clear_caption()
        self.action = "idle"
        self.last = now
        self.tap_times[:] = [-100.0, -100.0]
        self.lean_time = self.click_time = self.last_key = -100.0
        self.look = 0.0

    def clear_caption(self):
        self._caption = ""

    def add_caption(self, now, label):
        """Complete the current stroke without restarting it or changing hands."""
        if self.action == "type" and not self.incoming and 0 <= now - self.last_key < BUBBLE:
            self._caption = label

    def tap(self, now: float, caption=""):
        if self.incoming:
            return
        if self.action != "type" or now - self.last_key >= 0.34:
            self.typing_start = now
        self.side = 1 - self.side
        self.tap_times[self.side] = self.last = self.last_key = now
        self.lean_time = self.click_time = -100.0
        self.action = "type"
        self._caption = caption

    def pointer(self, now: float, dx=0, clicked=False):
        if self.incoming:
            return
        if not clicked and now - self.last_key < 0.20:
            return
        if now - self.lean_time > 0.45:
            self.lean_start = now
        self.look = clamp(0.62 * self.look + dx * 0.035, -1, 1)
        self.last = self.lean_time = now
        if clicked:
            self.click_time = now
            # The paw must already be on the button at peak compression.
            self.lean_start = min(self.lean_start, now - 0.09)
        self.clear_caption()
        self.action = "mouse"

    def pet(self, now: float):
        if not self.incoming:
            self.reset(now)
            self.action = "love"

    def frame(self, now: float):
        t = now - self.start
        if self.incoming:
            progress = (now - self.change_time) / HANDOVER
            if progress < 1:
                return Frame(self.character, "switch", t, incoming=self.incoming, progress=clamp(progress))
            self.character = self.incoming
            self.incoming = ""
            self.reset(now)
            next_pet, self.queued = self.queued, ""
            if next_pet and next_pet != self.character:
                self.change(next_pet, now)
                return self.frame(now)
        elapsed = max(0, now - self.last)
        key_age = now - self.last_key
        if key_age >= BUBBLE:
            self.clear_caption()
        # Short/long intervals and a second blink keep long idle cycles natural.
        blink = max(0, 1 - abs(t % 4.68 - 2.25) / 0.095, 1 - abs(t % 10.23 - 7.18) / 0.086)
        lean = smooth((now - self.lean_start) / 0.165) * (1 - smooth((now - self.lean_time - 0.43) / 0.25))
        click = max(0, 1 - abs(now - self.click_time - 0.065) / 0.115)
        look = self.look * lean if lean else 0.13 * sin(t * 1.38)
        sneak = perk = 0.0
        burst = 1.0
        action = "idle"
        eat = sleep = 0.0
        if self.action == "love" and elapsed < 0.96:
            action = "love"
            blink = max(blink, sin(pi * elapsed / 0.96) ** 2)
        elif self.action == "type" and key_age < BUBBLE:
            action, burst = "type", key_age / BUBBLE
            # A whole run gets one sideways glance. Do not reverse the head
            # with every stroke, even if both paws are moving at once.
            run = now - self.typing_start
            sneak = (0.55 + 0.45 * smooth(run / 0.09)) * (1 - smooth((key_age - 0.16) / 0.13))
            look = cos(run * 3.9) * sneak
            perk = smooth((key_age - 0.20) / 0.10) * (1 - smooth((key_age - 0.33) / 0.15))
        elif lean > 0 or self.action == "mouse" and elapsed < 0.25:
            action = "mouse"
            after = now - self.click_time
            perk = smooth((after - 0.06) / 0.08) * (1 - smooth((after - 0.16) / 0.21))
            sneak = (0.56 + 0.44 * lean) * (1 - smooth((elapsed - 0.32) / 0.25)) * (1 - perk)
        else:
            phase = elapsed % 51
            if 8 <= phase < 13.3:
                action = "snack"
                eat = smooth((phase - 8) / 0.38) * smooth((13.3 - phase) / 0.4)
            elif 23 <= phase < 46:
                action = "sleep"
                sleep = smooth((phase - 23) / 1.25) * smooth((46 - phase) / 1.25)
                blink = max(blink, smooth(sleep * 1.6))

        def stroke(when):
            # Fast downstroke, slower lift, independent left and right paws.
            u = (now - when) / 0.18
            if not 0 <= u < 1:
                return 0.0
            press = 0.65 + 0.35 * smooth(u / 0.21) if u < 0.21 else (1 + cos((u - 0.21) * pi / 0.79)) * 0.5
            # At high rates, release the previous paw as its partner strikes.
            if when < self.last_key:
                press *= 1 - smooth(key_age / 0.052)
            return press

        return Frame(
            self.character,
            action,
            t,
            elapsed,
            stroke(self.tap_times[0]),
            stroke(self.tap_times[1]),
            look,
            blink,
            lean,
            sleep,
            eat,
            click,
            self.side,
            burst,
            caption=self._caption,
            sneak=sneak,
            perk=perk,
        )
