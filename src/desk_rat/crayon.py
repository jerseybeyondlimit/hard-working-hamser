"""Original pencil-and-pastel mice. Each animal has its own silhouette and facial landmarks."""

from dataclasses import dataclass
from math import atan2, degrees, hypot, sin
from random import Random

from .drawing import box, fade, line, local, oval, shadow
from .pastel import pencil, rough, rub, stamp

INK = "#191928"
PAPER = "#fff6e6"
BERRY = "#ec4d40"
PAW = "#ff9282"
INDIGO = "#28375f"
BLUE = "#628bd7"
HONEY = "#ffcb48"


@dataclass(frozen=True)
class Pelt:
    fur: str
    shade: str
    light: str
    ear: int
    ear_x: int
    ear_y: int
    eye_x: int
    eye_y: int
    crown: int
    cheek: int


PELTS = {
    # The tiny ears of the hamsters sit high. The black rat's ears sit low and wide.
    "mouse": Pelt("#9c928f", "#706670", "#f9e7d4", 40, 66, 64, 34, 94, 40, 84),
    "fancy": Pelt("#212334", "#14172b", "#fff2e4", 34, 76, 80, 36, 96, 44, 83),
    "golden": Pelt("#e89b48", "#bc6230", "#fff1ce", 25, 63, 50, 38, 96, 37, 90),
    "dwarf": Pelt("#e9daca", "#aa948e", "#fff5e9", 23, 61, 55, 31, 98, 41, 85),
    "gerbil": Pelt("#c78e61", "#8c543b", "#ffeacb", 30, 57, 58, 34, 94, 34, 80),
    "jerboa": Pelt("#efbd8c", "#af6846", "#fff3db", 21, 52, 64, 38, 104, 55, 80),
}


@stamp(-49, -65, 98, 117)
def _ear(p, name):
    c = PELTS[name]
    if name == "jerboa":
        rough(p, c.fur, (2, 38), (-21, 20, -31, -53, -3, -53), (25, -56, 22, -6, 10, 33), fuzz=3.2)
        rough(p, "#f48975", (1, 26), (-14, 1, -21, -43, -3, -44), (14, -47, 12, -1, 4, 28), fuzz=2.2)
        pencil(p, "#ffc5a1", 3, (-10, -28), (-8, -42, -3, -40))
        return
    r = c.ear
    rub(p, 0, 0, r, r * 0.98, c.fur, fuzz=3.0)
    rub(p, -1, 1, r * 0.68, r * 0.7, "#ffa18a", fuzz=2, seed=68)
    rub(p, 2, 6, r * 0.46, r * 0.41, "#fa796c", fuzz=2)
    pencil(p, "#ffd2b5", 2.3, (-r * 0.53, -r * 0.19), (-r * 0.36, -r * 0.58, -r * 0.08, -r * 0.54))


def _stripes(p, x, y, side=False):
    for i in (-1, 0, 1):
        with local(p, x + i * 19, y + 3 * abs(i), -15 if side else i * 12):
            rough(
                p,
                "#897775",
                (-6, 0),
                (-5, -2, 5, -2, 6, 0),
                (8, 13, 1, 31 - 8 * abs(i)),
                (-4, 20, -6, 8, -6, 0),
                fuzz=2.8,
            )


def _tufts(p, c, y):
    # Wisps along the crown bend in different directions like a scuffed pencil.
    for x, dx, h in ((-12, -9, 7), (-6, 4, 10), (0, 12, 8), (5, 16, 4)):
        pencil(p, c.fur, 3.2, (x, y + 6), (x, y - h + 2, x + dx, y - h))


def _hatching(p, c, w, y):
    """Broken patches of colour follow the cheeks instead of a smooth gradient."""
    rng = Random(287 + c.eye_x)
    for side in (-1, 1):
        with local(p, sx=side):
            for x, top, slope in (
                (18, y + 12, 0.45),
                (43, y + 23, 0.48),
                (w - 19, 99, 0.32),
                (w - 8, 130, -0.18),
                (w - 21, 151, -0.75),
                (23, 168, -1.45),
            ):
                for _ in range(13):
                    u, v = x + rng.uniform(-8, 8), top + rng.uniform(-6, 6)
                    length = rng.uniform(2.2, 9)
                    ink = c.shade if rng.random() < 0.68 else c.light
                    line(
                        p,
                        fade(ink, rng.uniform(0.08, 0.24)),
                        rng.uniform(0.6, 1.8),
                        (u, v),
                        (u + length * slope + rng.uniform(-2, 2), v + length),
                    )


@stamp(-107, 15, 214, 191)
def _head(p, name):
    c = PELTS[name]
    w, y = c.cheek, c.crown
    round_face = name in ("dwarf", "golden")
    temple = w - (8 if round_face else 20)
    rough(
        p,
        c.fur,
        (-w, 127),
        (-w, 107, -temple, y, -2, y),
        (temple, y - 2, w - 11, 92, w, 121),
        (w + 10, 152, w - 13, 178, 1, 179),
        (-w + 14, 180, -w - 6, 153, -w, 127),
        fuzz=5.8 if round_face else 4.8,
    )
    if name in ("mouse", "golden", "gerbil", "jerboa"):
        _tufts(p, c, y)
    if name == "fancy":
        # A crooked white blaze runs right into the bib.
        rough(
            p,
            c.light,
            (-5, y),
            (-7, 73, -13, 99, -27, 125),
            (3, 154, 28, 120),
            (16, 99, 8, 79, 16, y),
            (8, y - 1, -5, y),
            fuzz=3,
        )
    if name == "dwarf":
        _stripes(p, 0, y + 1)
    if name == "golden":
        for s in (-1, 1):
            with local(p, sx=s):
                rough(p, "#cb762f", (55, 66), (78, 80, 92, 119, 87, 138), (66, 129, 64, 97, 55, 66), fuzz=3)
    if name == "jerboa":
        for s in (-1, 1):
            with local(p, sx=s):
                rub(p, 39, 107, 23, 26, c.light, fuzz=3)
    # Loose, light cheek patches blend into the belly. No hard chin contour.
    rim = 106 if name in ("golden", "dwarf", "gerbil") else 124
    rough(
        p,
        c.light,
        (-w + 4, rim),
        (-w + 23, rim + 23, -48, 141, -27, 117),
        (-13, 104, 9, 103, 24, 114),
        (44, 135, w - 16, rim + 15, w - 4, rim - 3),
        (w + 8, 163, 40, 177, -1, 180),
        (-42, 179, -w - 6, 158, -w + 4, rim),
        fuzz=4.2,
    )
    _hatching(p, c, w, y)
    for s in (-1, 1):
        with local(p, sx=s):
            rub(p, w - 25, 122, 16, 12.2, "#fd816f" if name == "fancy" else "#ffa291", fuzz=3)
            for x in (0, 5):
                line(p, "#ee776a", 1.6, (w - 28 + x, 119), (w - 30 + x, 125))


@stamp(-20, -20, 40, 40, grain=0.42)
def _iris(p):
    rub(p, 0, 0, 10.2, 11.1, "#14141e", fuzz=0.92)
    rub(p, -2.8, -4, 1.7, 1.6, PAPER, fuzz=0.3)


@stamp(-24, -24, 48, 48)
def _white(p):
    rub(p, 0, 0, 16.6, 17.6, "#fffdf5", fuzz=1.45)


def _eye(p, name, side, blink, look, sneak, perk):
    dark = name == "fancy"
    if blink > 0.78:
        pencil(p, PAPER if dark else INK, 3.1, (-10, 2), (0, 10, 10, 1))
        return
    size = 0.87 if name == "dwarf" else 1.12 if name == "jerboa" else 1.0
    wide = min(1.0, sneak * 1.5 + 0.48 * perk)
    slant = -9 * sneak * side
    with local(p, 0, -3 * perk, slant, size, size * (1 - 0.83 * blink) * (1 - 0.32 * sneak + 0.18 * perk)):
        if wide or dark:
            with local(p, alpha=1 if dark else wide):
                _white(p)
        scale = (0.73 if dark else 1.0) - 0.12 * wide + 0.10 * perk
        with local(p, look * (4 + 4 * wide), 1 + 3 * sneak - 2 * perk, sx=scale, sy=scale):
            _iris(p)
    if sneak > 0.04 or perk > 0.04:
        with local(
            p, 0, -18 - 10 * perk - 6 * side * look, side * (-10 + 14 * perk), alpha=max(sneak, perk)
        ):
            pencil(p, PAPER if dark else INK, 2.9, (-9, 1), (0, -3 - perk * 6, 8, 1))


def _spectacles(p, side=0):
    # Fine round reading glasses leave the moving eyes visible.
    for s in (side,) if side else (-1, 1):
        with local(p, 34 * s if not side else 0, 0):
            oval(p, 0, 0, 24, 23, fade("#57abd0", 0.14), INK, 3.5)
            pencil(p, PAPER, 2.1, (-17, -7), (-15, -13, -10, -15))
            pencil(p, INK, 3.5, (s * 23, 0), (s * 40, -5))
    if not side:
        pencil(p, INK, 3.2, (-10, -4), (0, -10, 10, -4))


@stamp(-16, -12, 32, 24)
def _nose(p):
    rough(
        p,
        "#f25749",
        (-8, -2),
        (-8, -9, 8, -8, 8, -3),
        (8, 2, 2, 6, -1, 6),
        (-6, 5, -9, 0, -8, -2),
        fuzz=0.85,
    )
    oval(p, -2.8, -3.1, 1.95, 1.15, "#ffccaf")


@stamp(-28, -9, 56, 44, grain=0.66)
def _grin(p):
    rough(
        p,
        INK,
        (-16, 1),
        (-8, 5, 7, 1, 15, -3),
        (15, 12, 8, 24, 0, 24),
        (-10, 24, -15, 13, -16, 1),
        fuzz=0.9,
    )
    rough(p, BERRY, (-10, 16), (-1, 10, 4, 14, 10, 16), (5, 28, -6, 27, -10, 16), fuzz=0.74)
    for x in (-7.2, 0):
        box(p, x, 1.4 - x * 0.11, 6.5, 7, 1.25, "#fffcf0")


def _whiskers(p, name, y, t):
    c = PELTS[name]
    for side in (-1, 1):
        with local(p, (c.cheek - 19) * side, y, side * sin(t * 6) * 2.3, sx=side):
            ink = "#ffefe0" if name in ("fancy", "mouse") else "#533843"
            for a, b, d in ((-8, -31, 38), (-2, -10, 53), (4, 10, 43)):
                pencil(p, ink, 1.5, (0, a), (d * 0.57, b - 3, d, b))


def face(p, name, t=0, blink=0, look=0, chew=0, happy=False, sneak=0, perk=0):
    c = PELTS[name]
    for side in (-1, 1):
        flick = sin(14 * t) * max(0, sin(1.8 * t + side)) ** 11
        angle = (24 if name == "jerboa" else 9) + 6 * flick + (18 if side < 0 else 8) * sneak - 16 * perk
        with local(p, c.ear_x * side, c.ear_y + 6 * sneak - 4 * perk, side * angle, sx=-side):
            _ear(p, name)
    with local(p, sx=1 + sneak * 0.02, sy=1 - perk * 0.025):
        _head(p, name)
    _whiskers(p, name, 125 + 2 * sneak, t)
    with local(p, 4 * look, 3.2 * sneak - 3 * perk):
        for s in (-1, 1):
            with local(p, s * c.eye_x, c.eye_y + (2 if s < 0 else -1) * sneak):
                _eye(p, name, s, blink, look, sneak, perk)
        if name == "gerbil":
            with local(p, 0, c.eye_y + 1 + 7 * sneak, 2 - 6 * sneak):
                _spectacles(p)
        with local(p, look * 3, 115 + sin(t * 4.3) * 1.3):
            pencil(p, INK, 2.1, (0, 3), (0, 11))
            if happy or chew or name in ("fancy", "golden", "jerboa"):
                scale = (1 if happy else 0.86 if name == "fancy" else 0.69) + 0.25 * sneak
                with local(p, 0, 10, -5 - 9 * sneak, scale, scale * (1 + chew * sin(17 * t) * 0.3)):
                    _grin(p)
            else:
                with local(p, 0, 10, -7 * sneak):
                    if sneak:
                        # One corner opens first, like a suppressed giggle.
                        with local(p, 2, 2, -8, 0.86, 0.63 * sneak, alpha=sneak):
                            _grin(p)
                    box(p, -5, 3, 9, 7 + 2 * sneak, 1.6, "#fffefa", "#9e776c", 1)
                    pencil(p, INK, 2.65, (-13, 0), (-9, 7, -2, 5, 0, 1), (5, 7, 12, 4, 15, -2 - 5 * sneak))
            _nose(p)


@stamp(-108, 103, 216, 127)
def body(p, name):
    c = PELTS[name]
    rough(
        p,
        c.fur,
        (-78, 200),
        (-85, 172, -66, 124, -5, 120),
        (58, 119, 83, 164, 78, 207),
        (39, 220, -55, 218, -78, 200),
        fuzz=5,
    )
    rub(p, 0, 181, 51, 32, c.light, fuzz=4)
    if name == "mouse":
        # A striped sailor's jersey peeks out below the cheeks.
        for y in (173, 187, 201):
            pencil(p, INDIGO, 6.7, (-54, y - 5), (0, y + 8, 54, y - 6))
    if name == "jerboa":
        for s in (-1, 1):
            rub(p, s * 73, 184, 20, 22, c.fur, fuzz=4)
            rub(p, s * 86, 203, 15, 8, PAW)


@stamp(-18, -18, 36, 36)
def _bobtail(p):
    rub(p, 0, 0, 12, 11, PAPER, fuzz=3.2)


@stamp(-20, -16, 43, 32)
def _tassel(p, name):
    c = PELTS[name]
    rough(p, c.shade, (-14, 0), (-2, -11, 10, -9, 18, -2), (8, -4, 10, 8, -14, 2), fuzz=2.7)


def tail(p, name, t, lean, sneak):
    if name in ("golden", "dwarf"):
        with local(p, 73 - lean * 42, 182 - 6 * sneak):
            _bobtail(p)
        return
    tuft = name in ("jerboa", "gerbil")
    tip = 145 + 9 * sin(2.2 * t)
    y = 168 + 8 * sin(t * 2.8) - 18 * sneak
    shade = PELTS[name].shade if tuft else PAW
    pencil(
        p,
        shade,
        5 if tuft else 4.4,
        (46 - lean * 41, 196),
        (120, 229, 191, 188, 173, y - 13),
        (164, y - 27, tip - 11, y - 18, tip, y),
    )
    if tuft:
        with local(p, tip, y, 61):
            _tassel(p, name)


@stamp(-94, -25, 111, 55)
def _sleeve(p, name):
    c = PELTS[name]
    rough(
        p,
        c.fur if name != "mouse" else INDIGO,
        (-80, -4),
        (-88, -26, -56, -21, -36, -14),
        (-16, -8, -4, -10, 1, -6),
        (5, 2, 2, 9, -4, 9),
        (-26, 13, -71, 22, -80, -4),
        fuzz=3,
    )
    if name == "mouse":
        for x in (-58, -34, -13):
            pencil(p, PAPER, 7.2, (x, -11), (x - 5, -2, x - 1, 10))
    else:
        for x in (-53, -48, -23):
            line(p, fade(c.shade, 0.55), 1.65, (x, 5), (x + 9, 6))


@stamp(-24, -17, 48, 38)
def _paw(p):
    rub(p, 0, 0, 13, 8.5, PAW)
    for x, y, bend in ((-10, 9, -4), (-4, 13, -2), (3, 12, 1), (9, 8, 4)):
        pencil(p, "#fa8a79", 5.1, (x, 1), (x + bend, y))
        oval(p, x + bend, y, 2.4, 2.4, "#ff9880")
    pencil(p, "#ffb4a2", 2.3, (-9, -2), (-6, -6, -1, -5))


def arm(p, name, ax, ay, x, y, side, angle, press, reach, bend=179):
    # Anchor the elbow at the shoulder and the wrist just behind the fingertips.
    dx, dy = x - ax, y - ay - 4
    length = hypot(dx, dy)
    with local(p, x, y - 4, degrees(atan2(dy, dx)), max(0.24, length / 70), 0.70 + 0.13 * reach):
        _sleeve(p, name)
    with local(p, x, y - 1, angle, side * (1 + 0.1 * press), 1 - 0.18 * press):
        _paw(p)


@stamp(-32, -28, 64, 52)
def _cheese(p):
    rough(p, "#ffa128", (-25, -4), (8, -21), (22, -16, 25, -5), (25, 14), (-25, 15), fuzz=1.3)
    rough(p, "#ffdc64", (-25, -4), (8, -21), (22, -15, 25, -5), fuzz=0.9)
    for x, y, r in [(-14, 7, 3), (7, 4, 5), (20, 10, 2)]:
        rub(p, x, y, r, r, "#d96127", fuzz=0.8)
    rub(p, 4, -12, 5, 2.5, "#f39724", fuzz=0.6)


def cheese(p, x, y, angle=0, size=1):
    with local(p, x, y, angle, size, size):
        _cheese(p)


@stamp(-27, -25, 54, 50)
def _heart(p):
    rough(p, "#fa5555", (1, 17), (-34, -5, -12, -25, 0, -8), (12, -27, 35, -5, 1, 17), fuzz=1.8)
    pencil(p, "#ffb89f", 2.6, (-12, -4), (-11, -8, -8, -9))


def heart(p, x, y, size, opacity=1):
    with local(p, x, y, -7, size, size, alpha=opacity):
        _heart(p)


def spark(p, x, y, r=1.0, ink=HONEY):
    with local(p, x, y, 7, r, r):
        pencil(p, ink, 3.6, (-1, -10), (0, 11))
        pencil(p, ink, 3.4, (-8, 1), (9, -1))
        oval(p, 0, 0, 3, 2.9, PAPER)


@stamp(-141, 175, 282, 85)
def _board(p):
    # A worn cobalt case, four hand-set rows, and a broad butter-yellow space bar.
    rough(
        p,
        INDIGO,
        (-105, 187),
        (102, 185),
        (110, 184, 113, 192),
        (126, 233),
        (130, 245, 113, 245),
        (-117, 247),
        (-129, 246, -126, 233),
        fuzz=2,
    )
    rough(
        p,
        BLUE,
        (-103, 185),
        (102, 184),
        (111, 183, 113, 193),
        (124, 229),
        (126, 238, 114, 238),
        (-113, 240),
        (-128, 239, -123, 229),
        (-112, 192),
        (-110, 185, -103, 185),
        fuzz=1.8,
    )
    rng = Random(748)
    for row in range(4):
        pitch = 17 + row * 0.79
        units = (1.35, 1, 1, 5.3, 1, 1, 1.35) if row == 3 else (1,) * 12
        x = -pitch * 6
        for i, unit in enumerate(units):
            w = unit * pitch
            ink = PAPER
            if (row, i) in ((0, 0), (2, 11)):
                ink = "#ff7962"
            elif (row, i) in ((3, 3), (0, 11)):
                ink = HONEY
            elif (row, i) in ((2, 0), (3, 6), (0, 1)):
                ink = "#94ded8"
            with local(p, x + w / 2, 193 + 11.2 * row + rng.uniform(-0.6, 0.6), rng.uniform(-3, 3)):
                box(p, -w / 2 + 1, -2.4, w - 1.4, 9.2, 2.9, INDIGO)
                box(p, -w / 2 + 1, -4.8, w - 1.8, 8.5, 2.7, ink)
                if unit > 5:
                    pencil(p, "#ed9237", 1.6, (-20, 0), (-4, 1.7, 21, -0.2))
                elif (row + i) % 3:
                    line(p, fade(INDIGO, 0.28), 1.42, (-2.4, -1), (0.8, -1.4))
            x += w
    pencil(p, "#a9ccf4", 1.4, (-102, 237), (-37, 236))
    pencil(p, "#a9ccf4", 1.4, (75, 235), (105, 235))


@stamp(-34, -34, 68, 68)
def _mouse(p):
    rub(p, 0, 4, 25, 21, INDIGO, fuzz=2)
    rough(p, PAPER, (-24, 2), (-23, -30, 19, -33, 23, 0), (25, 24, -26, 25, -24, 2), fuzz=1.9)
    pencil(p, BLUE, 2.25, (-22, -1), (-6, -5, 9, -3, 22, -1))
    pencil(p, BLUE, 1.9, (0, -22), (-1, -4))
    rub(p, 0, -12, 3.4, 5.7, "#ef6459", fuzz=0.8)
    pencil(p, "#f0a47d", 1.6, (-11, 9), (-9, 11, -4, 11))


def desk(p, frame, mx):
    shadow(p, 0, 240, 142, 17)
    _board(p)
    for s, press in ((-1, frame.left), (1, frame.right)):
        if press > 0.10:
            with local(p, s * 46.5, 215.5 + 1.75 * press, alpha=min(1, press * 2)):
                box(p, -8.6, -5.4, 17.2, 9.2, 2.5, "#ff7156")
                line(p, HONEY, 2, (-5, 1), (4, 1))
    shadow(p, mx, 237, 35, 9)
    with local(p, mx, 214 + 3 * frame.click, -10 + 5 * frame.click):
        _mouse(p)
    if frame.click > 0.04:
        with local(p, mx - 25, 195 - frame.click * 7, -10, alpha=frame.click):
            for x, y in ((-12, -15), (2, -21), (-20, -1)):
                pencil(p, HONEY, 4, (0.55 * x, 0.55 * y), (x, y))


@stamp(-89, -97, 172, 166)
def _side_coat(p, name):
    c = PELTS[name]
    round_face = name in ("golden", "dwarf")
    y = -79 + (c.crown - 40) * 0.55
    cheek = 52 if round_face else 43
    # Cheeks and back are one silhouette. The tip of the nose, not a wedge,
    # is the point of contact with the other mouse.
    rough(
        p,
        c.fur,
        (-66, 6),
        (-71, -51, -47, y, -7, y),
        (cheek - 11, y, 54, -52, 62, -23),
        (70, 5, 50, 17, 39, 22),
        (32, 62, -6, 61, -29, 56),
        (-60, 52, -72, 36, -66, 6),
        fuzz=4,
    )
    if name in ("mouse", "gerbil", "golden", "jerboa"):
        _tufts(p, c, y)
    if name == "fancy":
        rough(
            p,
            c.light,
            (14, y + 2),
            (35, -68, 37, -32, 39, -17),
            (48, 6, 65, -10),
            (60, -46, 37, -70, 14, y + 2),
            fuzz=2.6,
        )
    elif name == "dwarf":
        _stripes(p, 5, y + 2, True)
    elif name == "jerboa":
        rub(p, 21, -28, 18, 22, c.light, fuzz=3)
    elif name == "golden":
        rough(p, c.shade, (-49, -43), (-31, -36, -30, -16, -35, -8), (-49, -9, -50, -38, -49, -43), fuzz=2)
    rough(
        p,
        c.light,
        (-36, 8),
        (-16, 18, 16, 2, 31, -11),
        (42, -22, 61, -24, 63, -12),
        (66, 2, 53, 13, 37, 21),
        (29, 49, -5, 64, -24, 52),
        (-42, 43, -40, 25, -36, 8),
        fuzz=2.9,
    )
    if name == "mouse":
        for i in range(3):
            pencil(p, INDIGO, 6, (-60 + 4 * i, 14 + i * 12), (-21, 29 + i * 12, 31 - 8 * i, 22 + i * 12))
    rub(p, -1, -7, 13.4, 10.5, "#ff8f82", fuzz=2.5)
    with local(p, -7, -113, sx=0.72, sy=0.94):
        _hatching(p, c, c.cheek, c.crown)


def _side_face(p, name, t, bounce, smiling, width):
    c = PELTS[name]
    ear_y = -68 + (c.ear_y - 64) * 0.65
    with local(p, 23, ear_y, 12, -0.68, 0.72):
        _ear(p, name)
    with local(p, sx=width):
        _side_coat(p, name)
        hair = "#fff6e9" if name in ("fancy", "mouse") else "#6c4849"
        for i in (-1, 0, 1):
            pencil(p, hair, 1.45, (9, -5 + i * 4), (-5, -6 + i * 9, -24 - i * 5, -6 + i * 14))
        with local(p, 19, -29, -8, 0.87, 0.89):
            if smiling:
                pencil(p, PAPER if name == "fancy" else INK, 3.3, (-9, 0), (0, -11, 10, -1))
            else:
                _eye(p, name, 1, 0, 0.53, 0, 0)
            if name == "gerbil":
                _spectacles(p, -1)
        pencil(p, INK, 2.3, (57, -7), (54, 4, 45, 8, 38, 0))
        if name in ("fancy", "golden", "jerboa"):
            box(p, 44, 3.1, 6.7, 5, 0.9, "#fffdf4", "#a37264", 0.8)
        with local(p, 59.6, -10 + sin(t * 7) * 0.5):
            _nose(p)
    with local(p, -0.67 * c.ear_x, ear_y + 6, (-23 if name == "jerboa" else -12) + bounce, 0.86, 0.84):
        _ear(p, name)


def profile(p, name, direction, t, stride, bounce, turn, side, grip, smiling, width):
    c = PELTS[name]
    with local(p, sx=max(0.10, side)):
        if name in ("golden", "dwarf"):
            with local(p, -66, 32):
                _bobtail(p)
        else:
            tuft = name in ("gerbil", "jerboa")
            end = 5 + sin(t * 4) * 9
            pencil(p, c.shade if tuft else PAW, 4.2, (-37, 40), (-104, 72, -99, end, -132, end))
            if tuft:
                with local(p, -130, end, 188 + sin(t * 5) * 11):
                    _tassel(p, name)
    for sign in (1, -1):
        dx = sign * 18 * stride
        heel = -13 * side + sign * 17 + dx
        lift = max(0, dx * 0.55)
        with local(p, heel, 60 + bounce - lift, -1.7 * dx, 1.35 if name == "jerboa" else 1, 1):
            pencil(p, PAW, 6.1, (0, -16), (-3, 0), (13, 0))
            pencil(p, PAW, 3.1, (6, -1), (14, -4))
    if turn > 0.65:
        with local(p, 0, -116, sx=direction * 0.76, sy=0.8):
            body(p, name)
            face(p, name, t, blink=1)
        with local(p, -24, 35, 10, 0.72, 0.72):
            _paw(p)
    else:
        _side_face(p, name, t, bounce, smiling, width)
    arm(p, name, -19, 22, grip, 38, 1, -11, 0, 0)
