"""Yakz face geometry, shared by the painter (face_paint.py) and the 3D bake (render_pedal.py). No dependencies.

Face units: 460 wide x 380 tall, origin top left, laid out from the old flat 0.1.x skin (which followed the reference
photo in briefs/Quackz-ref, never shipped): the wide envelope-filter box seen straight down.
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 460, 380
PED_W = 5.75                         # inches across
PED_L = PED_W * FH / FW              # 4.75 long
PED_H = 1.45                         # box height
UNIT = PED_W / FW                    # inches per face unit
RIM = 7                              # the bare die-cast rim round the black print, face units

# the six knobs in one row, left to right as on the real face
KNOB_ORDER = ["Mode", "Response", "Range", "Peak", "Gain", "Boost"]
KNOB_ROW = 78
KNOBS = {n: (56 + 70 * i, KNOB_ROW) for i, n in enumerate(KNOB_ORDER)}
KNOB_R = 27                          # face units (the skirt's radius)
# rotary switch positions, degrees from 12 o'clock clockwise; Peak and Gain are plain pots (300 degree sweep)
DETENTS = {"Mode": [-62, -24, 14, 52], "Response": [-30, 30], "Range": [-30, 30], "Boost": [-30, 30]}
LEGENDS = {"Mode": ["LP", "BP", "HP", "MIX"], "Response": ["FAST", "SLOW"], "Range": ["HI", "LO"], "Boost": ["OFF", "ON"]}
TOGGLE = (106, 152)                  # SWEEP
OVERLOAD = (372, 152)                # printed lamp, never lit
LED = (246, 334)                     # bypass lamp
FS = (344, 330)                      # footswitch
MARK = (104, 262)                     # centre of our mouth mark
JACKS_L = (206, 276)                 # OUTPUT, FX SEND (face units from the top)
JACKS_R = (206, 276)                 # INPUT, FX RETURN
LED_R = 9.0
SCREWS = [(17, 17), (FW - 17, 17), (17, FH - 17), (FW - 17, FH - 17)]   # 0.3.0: four top screws, Phillips heads
SCREW_R = 6.0


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
