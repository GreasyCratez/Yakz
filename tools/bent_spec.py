"""bent_spec.py - Yakz's BENT page: the envelope filter's board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Yakz's board).

The board: an input preamp (U1) with the BOOST / GAIN pot, a state-variable filter (U2: two integrators with their caps
C1 / C2, and the PEAK pot), an envelope follower (U3) with its hold cap (C3), and the photocell (an LED and a
light-dependent resistor in a heat-shrink sleeve) that turns the follower into the filter's cutoff. The bends:
  SQUEAL     the PEAK trimpot shorted past its stop             -> the filter wants to sing (self-oscillation)
  GOBBLE     the hold cap swapped for a sample-and-hold          -> the sweep moves in steps: gobble gobble
  TALKBACK   a lead from the output back into the follower       -> the filter's own resonance pushes the sweep
  LAMP LAG   hot glue round the photocell                         -> the sweep hangs open and falls slowly
  WOBBLE     a brass body contact on the LED's leg                -> a finger on it: the cutoff drifts on its own
  SAG        a 10k pot in series with the supply rail             -> starved op-amps: hard clip, quiet notes sputter
  CAPS       the integrator caps on a rotary switch               -> Stock / Big (an octave down) / Tiny (an octave up)
  BEND       the toggle that switches all of it in (down = the stock pedal)
Tangerine solder mask (the pedal's orange lettering), a talking mouth in the copper, REV GC-50.

Q-Links in COLUMNS (the house direction): left column (bank 1) Squeal, Gobble, Talkback, Lamp Lag; right column
(bank 2) Wobble, Sag, Caps, BEND. The two-column layout is registered here at import (the Lost Hertz / Puddlez way), so
bent_board.py stays identical to MoodRing's master. The tangerine mask and the mouth are registered here too.
"""

import bent_board as bb

# ---- Yakz's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("tangerine", dict(sub=(70, 30, 6), pour=(196, 98, 22), hi=(214, 116, 34), hi2=(236, 146, 58),
                                      hatch=(230, 138, 50), panel=(44, 20, 6), line=(255, 246, 232),
                                      dim=(250, 222, 190), edge=(56, 24, 6), bevel=(212, 124, 44)))

_mascot_mask = bb.mascot_mask


def _mouth_mask(kind, x, y, s=1.0):
    """A talking mouth: a thick ring of lip round a dark cavity with four teeth and a tongue, and three sound waves
    coming out of it (the same mouth as the pedal's face; ours)."""
    if kind != "mouth":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def rrect(x0, y0, x1, y1, r, fill=255):
        (ax, ay), (bx, by) = T(x0, y0), T(x1, y1)
        d.rounded_rectangle([bb.P(ax), bb.P(ay), bb.P(bx), bb.P(by)], radius=bb.P(r * s), fill=fill)

    def ell(cx, cy, rx, ry, fill=255):
        (ax, ay) = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    ell(90, 84, 72, 76)                                                          # the lips
    ell(90, 88, 50, 54, 0)                                                       # the open mouth, cut out
    for i in range(4):                                                           # upper teeth
        rrect(58 + i * 17, 38, 72 + i * 17, 58, 4)
    ell(90, 120, 40, 22)                                                         # the tongue
    rrect(88, 108, 91, 134, 1, 0)                                                # its crease, cut out
    ell(52, 44, 14, 5, 0)                                                        # a highlight on the lip, cut out
    for k in range(3):                                                           # the talk
        r = 26 + 18 * k
        extras.append((bb.bezier(T(176 + k * 12, 84 - r), T(194 + r * 0.6, 84 - r * 0.5), T(194 + r * 0.6, 84 + r * 0.5),
                                 T(176 + k * 12, 84 + r), 30), 2.2))
    dots.append((T(262, 150)[0], T(262, 150)[1], 3.5 * s))
    return m, extras, dots


bb.mascot_mask = _mouth_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
U1 = (470, 100)          # input preamp
U2 = (700, 100)          # the state-variable filter
CAPS = ((640, 200), (720, 200))      # its integrator caps (CAPS switch)
RV1 = (830, 196)         # PEAK trimpot (SQUEAL)
U3 = (480, 330)          # envelope follower
C3 = (420, 410)          # the follower's hold cap (GOBBLE)
VTL = (640, 460)         # the photocell: LED + LDR
CONTACT = (580, 500)     # WOBBLE body contact on the LED's leg
U4 = (870, 330)          # output buffer
RAIL = (880, 470)        # SAG: the pot in the supply rail
GAINPOT = (380, 216)     # the GAIN pot


def parts(d, lyr):
    _ = lyr
    bb.dip(d, U1[0], U1[1], 8, 96, 44, ["PREAMP", "4558"], print_size=13)
    bb.silk_text(d, (U1[0] - 70, U1[1] - 40), "U1", 14)
    bb.dip(d, U2[0], U2[1], 14, 168, 52, ["SVF  LP BP HP", "TL074"], print_size=14)
    bb.silk_text(d, (U2[0] - 106, U2[1] + 36), "U2", 14)
    for k, c in enumerate(CAPS):
        bb.film_box(d, c[0], c[1], 40, 22, "10n")
        bb.silk_text(d, (c[0] - 12, c[1] + 18), "C%d" % (1 + k), 12)
    bb.silk_text(d, (CAPS[0][0] - 20, CAPS[0][1] - 34), "SW1  STOCK BIG TINY", 12)
    bb.trimpot(d, RV1[0], RV1[1], 28, 150)
    bb.silk_text(d, (RV1[0] - 16, RV1[1] + 22), "RV1 PEAK", 12)
    bb.pot(d, GAINPOT[0], GAINPOT[1], 22, "GAIN")
    bb.dip(d, U3[0], U3[1], 8, 96, 44, ["ENV", "FOLLOWER"], print_size=13)
    bb.silk_text(d, (U3[0] - 74, U3[1] - 40), "U3", 14)
    bb.electrolytic(d, C3[0], C3[1], 16, "1u")
    bb.silk_text(d, (C3[0] - 10, C3[1] + 24), "C3", 12)
    bb.ldr(d, VTL[0], VTL[1], 18)
    bb.led(d, VTL[0] - 44, VTL[1], 9, (222, 30, 38))
    bb.silk_text(d, (VTL[0] - 50, VTL[1] + 26), "PC1  PHOTOCELL", 12)
    bb.body_contact(d, CONTACT[0], CONTACT[1])
    bb.dip(d, U4[0], U4[1], 8, 90, 38, ["OUT", "4558"], print_size=13)
    bb.silk_text(d, (U4[0] + 54, U4[1] - 6), "U4", 14)
    bb.trimpot(d, RAIL[0], RAIL[1], 26, 60)
    bb.silk_text(d, (RAIL[0] - 14, RAIL[1] + 20), "V+", 12)
    bb.film_box(d, 560, 560, 34, 18, "100n")
    bb.silk_text(d, (556, 584), "C7", 12)
    bb.resistor(d, 380, 450, 540)
    bb.silk_text(d, (410, 516), "R9", 13)
    bb.resistor(d, 700, 770, 540)


SPEC = dict(
    mask="tangerine",
    title="YAKZ",
    rev="REV GC-50",
    mascot=("mouth", 560, 240, 0.80),
    seed=50,
    top=[
        dict(kind="knob", param="Squeal", name="Squeal", pad_dx=LPAD, to=(RV1[0] - 14, RV1[1] + 10),
             path=bb.route_hv(lpad(0), (RV1[0] - 14, RV1[1] + 10))),
        dict(kind="knob", param="Gobble", name="Gobble", pad_dx=LPAD, to=(C3[0] - 10, C3[1] - 14),
             path=bb.route_hv(lpad(1), (C3[0] - 10, C3[1] - 14))),
        dict(kind="knob", param="Talkback", name="Talkback", pad_dx=LPAD, to=(U3[0] - 50, U3[1] + 10),
             path=bb.route_hv(lpad(2), (U3[0] - 50, U3[1] + 10))),
        dict(kind="knob", param="Lamp Lag", name="Lamp Lag", pad_dx=LPAD, to=(VTL[0] - 20, VTL[1] + 14),
             path=bb.route_hv(lpad(3), (VTL[0] - 20, VTL[1] + 14))),
    ],
    bottom=[
        dict(kind="knob", param="Wobble", name="Wobble", pad_dx=RPAD, to=(CONTACT[0] + 14, CONTACT[1]),
             path=bb.route_hv(rpad(0), (CONTACT[0] + 14, CONTACT[1]))),
        dict(kind="knob", param="Sag", name="Sag", pad_dx=RPAD, to=(RAIL[0] + 14, RAIL[1] - 6),
             path=bb.route_hv(rpad(1), (RAIL[0] + 14, RAIL[1] - 6))),
        dict(kind="seg", param="Caps", name="Caps", options=["Stock", "Big", "Tiny"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(U1[0] + 48, U1[1]), (U2[0] - 84, U2[1])],                                   # preamp -> SVF
        [(U2[0] + 84, U2[1] + 12), (U4[0] - 46, U4[1] - 10)],                         # SVF -> out buffer
        [(U2[0] - 40, U2[1] + 26), (CAPS[0][0], CAPS[0][1] - 11)],                    # integrator 1 -> C1
        [(U2[0] + 20, U2[1] + 26), (CAPS[1][0], CAPS[1][1] - 11)],                    # integrator 2 -> C2
        [(U1[0], U1[1] + 22), (U3[0], U3[1] - 22)],                                   # preamp -> follower
        [(U3[0] + 48, U3[1]), (VTL[0] - 44, VTL[1] - 10)],                            # follower -> LED
        [(VTL[0] + 18, VTL[1]), (780, 460), (780, 190), (U2[0] + 60, U2[1] + 26)],    # LDR -> SVF cutoff
    ],
    parts=parts,
    tape=[(520, 395, 70, 20, -8, 50)],
    wires=[
        ((RV1[0] - 12, RV1[1] - 6), (860, 150), (800, 150), (U2[0] + 70, U2[1] - 26), (226, 60, 60)),            # SQUEAL: trim past the stop
        ((RAIL[0] - 12, RAIL[1] - 6), (900, 420), (920, 380), (U4[0] + 40, U4[1] + 18), (240, 200, 40)),         # SAG: the rail
        ((C3[0] + 14, C3[1] - 8), (440, 380), (456, 360), (U3[0] - 40, U3[1] + 22), (60, 160, 236)),             # GOBBLE: S&H on the hold cap
    ],
    leads=[((U4[0] + 40, U4[1] + 10), (U3[0] + 40, U3[1] + 26), 20, 160, (220, 40, 40), 50)],                    # TALKBACK: out -> follower
    glue=[(VTL[0], VTL[1], 40, 30)],
    kapton=[(CAPS[0][0] + 40, CAPS[0][1] + 30, 56, 14, 8, 21)],
    sticker=(1190, 396),
    notes=[
        (860, 240, "let it sing", 19, -3),
        (370, 446, "gobble gobble", 19, 3),
        (560, 290, "it hears itself", 19, -3),
        (700, 410, "glue the lamp", 19, -4),
        (520, 530, "touch the leg", 19, 3),
        (884, 520, "starve it", 19, 3),
        (620, 236, "swap the caps", 19, 4),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(360, 250), (944, 500)],
    tag=(840, 395),
    legend=(360, 570),
)

PRODUCT = "Yakz"
TABS = ["PEDAL", "BENT"]
ACTIVE = 1
DEMO = {"Squeal": (0.4, "40 %"), "Gobble": (0.0, "Off"), "Talkback": (0.25, "25 %"), "Lamp Lag": (0.35, "35 %"),
        "Wobble": (0.5, "50 %"), "Sag": (0.15, "15 %"), "Caps": (1, ""), "Bend": (1, "")}
