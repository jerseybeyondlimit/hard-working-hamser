"""The original soft gradient illustrations, sharing the new timing and expression cues."""

from dataclasses import dataclass
from math import sin

from .drawing import box, fade, gradient, line, local, oval, shadow, shape

INK = "#292537"
MILK = "#fff8ed"
PINK = "#e98784"
TOE = "#ffcdb8"
TAIL = "#e6a093"
TEAL = "#78c9b1"


@dataclass(frozen=True)
class Coat:
    top: str
    base: str
    shade: str
    cream: str
    accent: str
    ear_r: float
    ear_x: float
    ear_y: float
    cheeks: float
    brow: str


# Ear placement, muzzle, silhouette and markings vary independently of coat color.
COATS = {
    "mouse": Coat("#b2b9cf", "#969cb8", "#727a9c", "#fff1dd", "#94d4ca", 40, 65, 68, 1.0, "#626783"),
    "fancy": Coat("#676876", "#454558", "#343342", "#fff7ef", "#e9b39c", 35, 73, 86, 1.02, "#ecded5"),
    "golden": Coat("#ffc86d", "#e79940", "#bf7339", "#fff2d7", "#86c3ac", 26, 62, 70, 1.12, "#935725"),
    "dwarf": Coat("#d3c1b4", "#b5a096", "#8c766e", "#fff6e8", "#b3a5d8", 24, 68, 70, 1.13, "#766359"),
    "gerbil": Coat("#e6bb8b", "#cc925a", "#ad713e", "#fff1d9", "#81c7dd", 26, 59, 61, 0.93, "#845432"),
    "jerboa": Coat("#efc396", "#cb8d66", "#a45e42", "#fff5e2", "#ed9f99", 24, 53, 50, 0.9, "#915339"),
}


def spark(p, x, y, r=1.0, ink="#ffb236"):
    with local(p, x, y, sx=r, sy=r):
        shape(p, ink, (0, -12), (2, -2, 10, 0), (2, 2, 0, 12), (-2, 2, -10, 0), (-2, -2, 0, -12))


def heart(p, x, y, size, opacity=1):
    with local(p, x, y, sx=size, sy=size, alpha=opacity):
        shape(
            p,
            gradient(-14, 30, "#ffaca2", "#ec6868"),
            (0, 15),
            (-36, -3, -12, -24, 0, -8),
            (12, -24, 36, -3, 0, 15),
        )
        oval(p, -10, -6, 3, 2, fade(MILK, 0.7))


def cheese(p, x, y, angle=0, size=1):
    with local(p, x, y, angle, size, size):
        shape(
            p,
            gradient(-6, 23, "#ffcc4e", "#efa126"),
            (-25, -3),
            (8, -21),
            (21, -16, 25, -5),
            (25, 10),
            (25, 15, 20, 15),
            (-23, 15),
            (-25, 15, -25, 12),
        )
        shape(p, "#ffe595", (-25, -3), (8, -21), (22, -16, 25, -5))
        for cx, cy, r in [(-13, 7, 2.7), (11, 3, 4.6), (19, 11, 2)]:
            oval(p, cx, cy, r, r, "#de8522")
        oval(p, 6, -12, 5, 2, "#f4b336")


def paw(p, x, y, angle=0, size=1.0):
    with local(p, x, y, angle, size, size):
        shape(
            p,
            gradient(-12, 23, "#ffe1cb", "#f9bda6"),
            (-17, -3),
            (-15, -13, 7, -15, 16, -5),
            (22, 6, 12, 12, 5, 10),
            (0, 14, -8, 11, -10, 9),
            (-18, 11, -21, 4, -17, -3),
        )
        line(p, "#df9886", 1.6, (-9, 9), (-9, 5, -8, 4))
        line(p, "#df9886", 1.6, (4, 10), (4, 6, 5, 4))


def _ear(p, coat, long=False):
    if long:
        shape(
            p,
            gradient(-48, 80, coat.top, coat.base),
            (0, 31),
            (-24, 11, -33, -52, -5, -52),
            (22, -52, 25, -3, 9, 29),
        )
        shape(
            p,
            gradient(-43, 71, "#ed8a82", "#ffcfb6"),
            (1, 22),
            (-12, -1, -23, -43, -5, -43),
            (15, -43, 14, -3, 5, 25),
        )
        line(p, fade(MILK, 0.5), 2.8, (-17, -27), (-16, -42, -8, -44))
    else:
        r = coat.ear_r
        oval(p, 0, 0, r, r, gradient(-r, r * 2, coat.top, coat.shade))
        oval(p, 0, 1, r * 0.75, r * 0.76, gradient(-r, r * 1.75, "#ee8787", "#ffcfbb"))
        with local(p, sx=r / 40, sy=r / 40):
            line(p, fade(MILK, 0.55), 3, (-32, -8), (-24, -32, 0, -33))
            shape(p, fade("#df7f80", 0.4), (-3, 13), (-22, 8, -21, -10, -4, -9), (7, -8, 9, 2))


def _eye(p, x, y, blink, look, large, dark=False):
    w = 14.3 if large else 12.1
    if blink > 0.72:
        line(p, MILK if dark else INK, 4.4, (x - 12, y + 2), (x, y + 12, x + 12, y + 2))
        return
    with local(p, x + look * 3.4, y, sy=max(0.15, 1 - blink)):
        if dark:
            oval(p, 0, 0, w + 1.5, w + 4.8, fade(MILK, 0.46))
        oval(p, 0, 0, w, w + 3.5, gradient(-12, 27, "#171623", "#3c2f3f"))
        shape(p, "#b17767", (-7, 7), (-1, 12, 7, 5), (3, 15, -4, 11))
        oval(p, -4, -6.3, 4.6, 4.7, "#ffffff")
        oval(p, 4.8, -0.5, 2, 2, "#fff8eb")


def face(p, species, t=0.0, blink=0.0, look=0.0, chew=0.0, happy=False, sneak=0, perk=0):
    c = COATS[species]
    long = species == "jerboa"
    for side in (-1, 1):
        flick = sin(14 * t) * max(0, sin(1.8 * t + side)) ** 11
        # Long ears flick outwards on the rebound to stay inside the window.
        spring = 10 * perk if long else -11 * perk
        angle = (31 if long else 2) + 7 * flick + 12 * sneak + spring
        with local(p, side * c.ear_x, c.ear_y, side * angle, sx=-side):
            _ear(p, c, long)
    w = c.cheeks
    with local(p, sx=w):
        shape(
            p,
            gradient(43, 143, c.top, c.base),
            (-84, 119),
            (-81, 98, -71, 48, -12, 45),
            (-24, 36, -15, 36),
            (-5, 35, 7, 43),
            (25, 33, 26, 40),
            (22, 46),
            (65, 51, 76, 86, 84, 117),
            (101, 148, 64, 175, 0, 175),
            (-62, 175, -101, 151, -84, 119),
        )
        if species == "fancy":
            shape(
                p,
                c.cream,
                (-7, 45),
                (-10, 77, -18, 99, -39, 132),
                (-8, 153, 36, 144, 43, 131),
                (17, 99, 11, 66, 17, 45),
                (6, 35, -7, 45),
            )
        if species == "dwarf":
            for offset in (-21, 0, 21):
                with local(p, offset, 48, offset * 0.26):
                    shape(p, c.shade, (-6, 1), (0, -4, 6, 1), (4, 16, 0, 28 - abs(offset) * 0.5))
        if species in ("golden", "gerbil"):
            for side in (-1, 1):
                with local(p, sx=side):
                    shape(
                        p,
                        fade(c.cream, 0.78),
                        (20, 138),
                        (56, 122, 66, 105, 76, 97),
                        (98, 142, 76, 159, 37, 166),
                    )
        shape(
            p,
            c.cream,
            (-82, 135),
            (-67, 152, -52, 145, -39, 133),
            (-24, 114, 0, 121),
            (25, 114, 39, 133),
            (58, 154, 82, 135),
            (72, 185, -72, 185, -82, 135),
        )
        for side in (-1, 1):
            oval(p, side * 59, 133, 12, 6, fade("#ffa69b", 0.87))
            if blink < 0.55:
                with local(p, 0, 4 * sneak * side * look - 6 * perk, sx=side):
                    line(p, c.brow, 3.1, (33, 86), (41, 82, 47, 86))
            with local(p, sx=side):
                hair = fade("#564756" if species != "fancy" else "#ddd2ce", 0.75)
                line(p, hair, 1.9, (69, 136), (89, 130, 104, 132))
                line(p, hair, 1.9, (66, 141), (86, 143, 100, 150))
    for side in (-1, 1):
        with local(p, side * 39 * w, 111, -side * 8 * sneak, sy=1 - 0.29 * sneak + 0.12 * perk):
            _eye(p, 0, 0, blink, look * (1 + 1.1 * sneak), long or species == "gerbil", species == "fancy")
    with local(p, look * 2.5, 1.7 * sin(t * 3.4)):
        if sneak:
            with local(p, 2, 142, -8, 1, sneak, alpha=sneak):
                oval(p, 0, 3, 10, 6.3, "#763d48")
                oval(p, 0, 6, 5.8, 2.7, "#ffb4a7")
                box(p, -3, -1, 5, 5, 1.3, MILK)
        if happy or chew:
            oval(p, 0, 143, 8, 5 + 3 * sin(t * 15) * chew, "#9f5256")
            oval(p, 0, 146, 5, 2.7, "#ffb4a7")
        line(p, INK, 2.5, (0, 133), (0, 140), (-7, 149, -14, 141))
        line(p, INK, 2.5, (0, 140), (7, 149, 14 + 4 * sneak, 141 - 7 * sneak))
        shape(p, PINK, (-8, 129), (-10, 122, 10, 122, 8, 129), (0, 141, -8, 129))
        oval(p, -2.5, 126.8, 2.6, 1.35, fade(MILK, 0.8))


def keyboard(p, accent, frame):
    # Perspective key rows share the same vanishing direction as the case.
    shadow(p, 0, 238, 138, 16)
    shape(
        p,
        "#9cabb9",
        (-106, 190),
        (106, 190),
        (122, 230),
        (126, 242, 113, 242),
        (-113, 242),
        (-126, 242, -122, 230),
    )
    shape(
        p,
        gradient(187, 48, "#fbfdfd", "#d3dce5"),
        (-104, 187),
        (104, 187),
        (109, 187, 111, 194),
        (122, 228),
        (124, 236, 114, 236),
        (-114, 236),
        (-124, 236, -122, 228),
        (-111, 194),
        (-109, 187, -104, 187),
        stroke="#bdc9d4",
        width=1.2,
    )
    for row in range(4):
        pitch = 16.8 + row * 0.66
        units = (1.4, 1, 1, 5.2, 1, 1, 1.4) if row == 3 else (1,) * 12
        x, y = -pitch * 6, 190 + row * 10.6
        for i, unit in enumerate(units):
            w = pitch * unit
            hit = row == 2 and ((i == 3 and frame.left > 0.35) or (i == 8 and frame.right > 0.35))
            key = accent if hit or (row, i) in ((0, 0), (2, 11)) else "#ffffff"
            box(p, x + 0.8, y + 0.8, w - 1.6, 8.7, 2.3, "#a8b5c1")
            box(p, x + 1, y + int(hit) * 1.4, w - 2, 7.7, 2.2, key, "#c5cfd9", 0.65)
            x += w


def computer_mouse(p, mx, click):
    shadow(p, mx, 234, 31, 10)
    with local(p, mx, 215 + 2 * click, -9):
        oval(p, 0, 5, 24, 19, "#a7b5c4")
        shape(
            p,
            gradient(-20, 41, "#ffffff", "#d1dce6"),
            (-23, 4),
            (-20, -23, 0, -22),
            (20, -23, 23, 4),
            (22, 19, 0, 19),
            (-22, 19, -23, 4),
        )
        line(p, "#c1ccd6", 1.4, (0, -22), (0, -10))
        line(p, "#c1ccd6", 1.4, (-21, -3), (0, -6, 21, -3))
        box(p, -2.2, -17, 4.4, 9, 2.2, "#90a0b3")
    if click > 0.08:
        with local(p, mx, 193 - 5 * click, alpha=click):
            for x, y in ((-26, -8), (-11, -14), (-30, 2)):
                line(p, "#ffb234", 4, (x, y), (x * 1.42, y * 1.59))


def tail(p, species, t, lean, sneak):
    c = COATS[species]
    if species in ("golden", "dwarf"):
        oval(p, 76 - lean * 30, 192, 13, 10, c.cream)
        return
    end = 175 + 9 * sin(2.4 * t) - 13 * sneak
    tip = 127 + 5 * sin(t * 1.8)
    long = species in ("jerboa", "gerbil")
    line(
        p,
        c.base if long else TAIL,
        8.5 if species != "fancy" else 11,
        (47 - lean * 41, 201),
        (108, 231, 172, 203, 157, 166),
        (147, 143, 111, 152, tip, end),
    )
    if long:
        with local(p, tip, end, -25):
            shape(p, c.shade, (0, -5), (-11, -1, -6, 11, 9, 17), (10, 8, 6, -4, 0, -5))


def desk(p, frame, mx):
    name = frame.incoming if frame.act == "switch" and frame.progress > 0.54 else frame.character
    keyboard(p, COATS[name].accent, frame)
    computer_mouse(p, mx, frame.click)


def body(p, name):
    c = COATS[name]
    shape(
        p,
        gradient(125, 101, c.shade, c.base),
        (-73, 211),
        (-86, 178, -58, 114, -3, 112),
        (54, 112, 84, 169, 75, 212),
    )
    oval(p, 0, 187, 49, 41, c.cream)
    if name == "jerboa":
        for side in (-1, 1):
            oval(p, side * 78, 197, 25, 20, c.base)
            oval(p, side * 94, 203, 18, 10, TOE)


def arm(p, name, ax, ay, x, y, side, angle, press, reach, bend):
    c = COATS[name]
    curve = ax + side * 12 - (19 * reach if side == -1 else 0)
    line(p, c.shade if name != "fancy" else c.base, 26, (ax, ay), (curve, bend, x, y))
    shadow(p, x, y + 9, 23, 7, 0.18)
    paw(p, x, y, angle, 1 + 0.08 * press)


def _side_face(p, species, t, bounce, smiling):
    """A short, round muzzle, with the same ears, eyes and markings as face()."""
    c = COATS[species]
    long, dark = species == "jerboa", species == "fancy"
    # Let the far ear sit behind the skull. Both ears droop on the fancy rat.
    ear_y = -66 + (c.ear_y - 68) * 0.75
    if long:
        ear_y = -75
    with local(p, 38 if dark else 26, ear_y - 3, 13 + bounce * 0.52, -0.77, 0.81):
        _ear(p, c, long)
    with local(p, sx=c.cheeks):
        shape(
            p,
            gradient(-80, 108, c.top, c.base),
            (-66, -14),
            (-67, -52, -43, -77, -10, -79),
            (-18, -87, -11, -86),
            (-2, -86, 5, -80),
            (18, -86, 21, -82),
            (18, -77),
            (49, -72, 62, -47, 64, -20),
            (70, 8, 45, 26, 4, 26),
            (-37, 26, -66, 16, -66, -14),
        )
        if dark:
            shape(
                p,
                c.cream,
                (17, -77),
                (39, -74, 60, -54, 63, -26),
                (65, -7, 36, -8),
                (47, -33, 40, -58, 17, -77),
            )
        if species == "dwarf":
            for x, y, length in ((-12, -78, 15), (5, -78, 24), (22, -75, 14)):
                with local(p, x, y, -16):
                    shape(p, c.shade, (-5, 0), (-1, -3, 5, 1), (6, 12, 0, length), (-4, 12, -5, 0))
        if species in ("golden", "gerbil"):
            shape(
                p,
                fade(c.cream, 0.78),
                (-54, -22),
                (-47, -30, -24, 1, 10, -1),
                (28, 8, 20, 21, 0, 24),
                (-44, 23, -68, -8, -54, -22),
            )
        # Rounded cheek flows into the chin. The nose sits inside the silhouette.
        shape(
            p,
            c.cream,
            (-41, 6),
            (-11, 12, 12, 3, 30, -10),
            (43, -20, 66, -22, 64, -5),
            (61, 15, 35, 25, 4, 25),
            (-14, 25, -35, 18, -41, 6),
        )
        oval(p, -2, -11, 12, 6.1, fade("#ffa69b", 0.9))
        if smiling:
            line(p, MILK if dark else INK, 4, (13, -24), (23, -37, 34, -26))
        else:
            line(p, c.brow, 2.7, (15, -49), (22, -54, 29, -50))
        hair = fade("#ddd2ce" if dark else "#564756", 0.72)
        line(p, hair, 1.7, (20, -2), (2, -3, -20, 0))
        line(p, hair, 1.7, (20, 2), (2, 3, -15, 9))
        line(p, INK, 2.3, (58, -7), (57, -1), (49, 9, 42, 0))
        with local(p, 60, -10 + sin(6 * t) * 0.45):
            shape(p, PINK, (-7, -1), (-8, -8, 9, -8, 8, -1), (7, 7, -3, 8, -7, -1))
            oval(p, -2, -3, 2.4, 1.25, fade(MILK, 0.84))
    if not smiling:
        with local(p, 23 * c.cheeks, -29, sx=0.93, sy=0.93):
            _eye(p, 0, 0, 0, 0.24, long or species == "gerbil", dark)
    with local(p, -0.69 * c.ear_x, ear_y + 5, (-24 if long else -11) + bounce * 0.76, 0.88, 0.88):
        _ear(p, c, long)


def profile(p, species, direction, t, stride, bounce, turn, side, grip, smiling, width):
    c = COATS[species]
    with local(p, sx=max(0.1, side)):
        if species in ("golden", "dwarf"):
            oval(p, -65, 35, 12, 11, c.cream)
        elif species in ("jerboa", "gerbil"):
            end = 4 + sin(t * 4) * 9
            line(p, c.base, 6.5, (-45, 46), (-110, 64, -90, end + 8, -126, end))
            with local(p, -126, end, sin(t * 4) * 12):
                shape(p, c.shade, (6, 1), (-7, -15, -18, -3, -24, 2), (-12, 3, -9, 11, 6, 1))
        else:
            end = 17 + sin(t * 4) * 8
            line(
                p,
                TAIL,
                8 if species == "fancy" else 6.5,
                (-44, 44),
                (-88, 59, -88, end, -114, end),
                (-141, end, -134, 60, -111, 48),
            )
    for sign in (1, -1):
        dx = sign * 16 * stride
        oval(
            p,
            -15 * side + sign * 18 + dx,
            59 - max(0, dx * 0.65) + bounce,
            28 if species == "jerboa" else 17,
            8,
            TOE if sign < 0 else "#eba88f",
        )
    oval(p, -13 * side, 17, 49 * width, 47, gradient(0, 66, c.shade, c.base))
    oval(p, 8 * side, 30, 31, 30, c.cream)
    if turn > 0.65:
        with local(p, 0, -116, sx=direction * 0.78, sy=0.81):
            face(p, species, t, blink=1)
    else:
        _side_face(p, species, t, bounce, smiling)
    if turn > 0.4:
        paw(p, -24, 36, 10, 0.8)
    line(p, c.base, 20, (-23, 28), (-4, 47, grip, 37))
    paw(p, grip, 38, -9, 0.86)
