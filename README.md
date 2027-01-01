# Yakz

![Yakz](docs/screenshots/yakz.png)

An envelope filter / auto-wah insert effect for Akai MPC standalones, by GreasyCratez. It is modelled on the
Q-Tron+ style of envelope filter (the Mu-Tron III lineage): play harder and a resonant filter opens and closes with
you, through an optical (photocell) response. On top of the real pedal's controls it adds two voices of our own,
**Vowel** (three formant peaks gliding through vowels) and **Formant** (two throat peaks riding the sweep), and a
**sidechain trigger**: the sweep can follow another track through the DualBank SC Send.

Version 0.3.1 · formerly Quackz (the uid is unchanged) · uid `Qckz` · effect · 20 parameters · 19 programs.

## Controls

The pedal face, left to right as printed:

| Control | What it does |
|---|---|
| **Mode** | LP / BP / HP / MIX. MIX is the band-pass blended with the dry signal, as on the real pedal. |
| **Response** | Fast (snappy, the original box's feel) or Slow (smooth, vowel-like glide). |
| **Range** | Hi sweeps about 330 Hz to 3.5 kHz; Lo sweeps 150 Hz to 1.6 kHz and brings out the vowels. |
| **Peak** | Resonance (Q), 0 to 11 as printed. |
| **Gain** | How hard the envelope follower is driven (sensitivity), 0 to 11. With Boost on it is also the input level. |
| **Boost** | Off / On: up to 18 dB of front-end gain into a soft clipper, for the chewy overdriven quack. |
| **Sweep** | The mini toggle: Up (the filter opens as you play) or Down (it closes). |
| **Bypass** | The footswitch, with the red LED above it. |

Ours, on the Q-Link desk beside the pedal:

| Control | What it does |
|---|---|
| **Voice** | Filter (the pedal), Vowel (three formants walking a vowel path set by Mode: LP oo-oh-ah, BP oo-ah-eh, HP ah-eh-ee, MIX oo-ah-eh), Formant (two peaks at a fixed spacing that the sweep moves). |
| **Trigger** | Input (the pedal), or SC 1 to SC 4: the sweep follows that sidechain bus instead of the audio going through. |
| **Mix** | Dry/wet. |
| **Level** | Output level (parameter 0, harmless, as the MPC nudges it on load). |

The OVERLOAD LED is printed on the face but not lit: the plugin never writes to the host, so it has nothing to drive it.

## Pages and Q-Links (MPC Key 61)

Two pages: **PEDAL** and **BENT**. The real pedal's six knobs sit in one row across its face, so the face is drawn as
it is and the Q-Links live on a desk beside it, in three vertical columns bound to the same parameters:

| Q-Link column | Top to bottom |
|---|---|
| A: FILTER | Gain, Peak, Mode, Range |
| B: ENVELOPE | Response, Boost, Sweep, Bypass |
| C: VOICE | Voice, Trigger, Mix, Level |
| D (BENT page) | the BENT columns: Squeal, Gobble, Talkback, Lamp Lag / Wobble, Sag, Caps, Bend |

Every control on the face is also touchable directly.

## Sidechain: make the quack follow your kick

1. Put **DualBank SC Send** on the track that should drive the sweep (a kick, a hi-hat, a vocal) and set it to SC 1.
2. On the track with Yakz, set **Trigger** to **SC 1**.
3. Turn **Gain** to taste: higher Gain means a smaller hit opens the filter.

With no sender running, the filter sits at rest. The program **Sidechain Yak SC1** is set up for this. Yakz reads
the same shared bus as DualBank 2 and QuadBank (`src/scbus.h`, an identical copy), so any of them can listen to the
same send.

## BENT (REV GC-50)

The BENT page is a tangerine circuit board with a talking mouth in the copper. Its bends are plugin-only and silent while
the **Bend** toggle is down (Bend Off is bit-identical to stock; tested).

| Bend | The mod it pretends to be | What you hear |
|---|---|---|
| Squeal | PEAK trimpot shorted past its stop | the filter wants to sing and self-oscillate |
| Gobble | the follower's cap swapped for a sample-and-hold | the sweep moves in steps |
| Talkback | the output bodged back into the envelope detector | the filter listens to itself and chatters |
| Lamp Lag | hot glue round the photocell | the sweep hangs open and falls slowly |
| Wobble | a finger on the LED leg | the cutoff drifts on its own |
| Sag | starved supply rails | hard clip, quiet notes sputter out |
| Caps | the integrator caps swapped: Stock / Big / Tiny | the whole range an octave down or up |

## Programs (19)

Init · Funk Yak · Chewy Seventies · Bass Bubble · Talking Keys · Yap Lead · Throat Sweep · Clav Snap ·
Rubber Synth · Wah Wow Drums · Mix Mode Bass · Yak Talk · Half Cocked · Sidechain Yak SC1 · Bent: Squealer ·
Bent: Gobble Gobble · Bent: Lamp Hangover · Bent: Sagging Rails · Bent: Big Caps Talkback.

Every program is level-matched to the dry signal (house BS.1770 check): all within -4.2 to +3.9 dB, Init at 0.0 dB on a
pluck. Sidechain Yak SC1 is the exception when no sender is running (its filter then sits at rest).

## MPC Sample (Knob FX)

On the MPC Sample the plugin is six knobs and nothing else:

| Knob | Normal | With SHIFT |
|---|---|---|
| 1 | Gain | Mode |
| 2 | Peak | Voice |
| 3 | Mix | Range |

Init (BP, Slow, Lo, Peak 8.3, Gain 5.5) quacks with those six alone. It needs MPC Sample firmware v1.4.0 or later with
MIDI Config → Dev Enhancements (Beta) → Custom Plug-In Support turned on, and is installed from the microSD card in
SD Card Access mode.

## How it works, and what is measured

Input → soft-clipping preamp (Boost) → state-variable filter (LP/BP/HP/MIX), or three vowel band-passes, or two
formant band-passes → soft ceiling → Mix → Level. The envelope follower reads the input (or a sidechain bus), squashes
it, and drives a photocell model (fast attack, slow nonlinear release); the photocell sets the cutoff on a log scale
across the Range. Control rate is 16 samples with interpolated coefficients.

Measured by `tests/dsp_test.cpp` (48 kHz):

- Range Hi sweeps 330 Hz → 3.3 kHz, Lo 150 Hz → 1.5 kHz; Sweep Down runs the other way.
- Response Fast: photocell 8 ms up, 215 ms down. Slow: 48 ms up, 649 ms down.
- Peak 0 → 11 adds about 18 dB at the cutoff.
- Vowel (BP path): at rest F1/F2 350/600 Hz ("oo"), loud 409/1594 Hz (towards "eh").
- Sidechain SC 1 with a kick: the cutoff swings 284 → 776 Hz.
- Bypass and Mix 0 are bit-exact; Bend Off is bit-identical to stock.

## CPU and memory

About 0.4-0.5 % of one PC core (200-260x real time) for every voice; expect a few percent of one core on the MPC.
No allocation in the audio path; a 4 KB sidechain read buffer. Not measured on the MPC yet.

## Not implemented / our reading

- The OVERLOAD LED is printed, not lit.
- The real pedal's FX loop (between the preamp and the filter) is not there: the MPC has no send/return inside a plugin.
- Ranges, times and Q are our reading of the manual and of the sound of the lineage, not circuit measurements.

## Look

0.3.0 adds detail to the 0.2.0 face: cel-shaded lips with a halftone shadow and gloss streaks, gums, upper and
lower teeth, a uvula and a shaded tongue inside the mouth; YAKZ with a stepped magenta extrusion, a black keyline, a
sunset gradient, a cream inline and sunset stripes; faint sound rings across the enamel, scale arcs round the knobs,
sparkles and small print; on the model, four Phillips screws, chrome collars on the knobs, a knurled footswitch bushing
and an orange-peel texture in the enamel.

0.2.0 is the pedal as a 3D object, in the house style of Howlz and Junkz: a die-cast box in bare aluminium under a black
enamel top, six ribbed black knobs in one row with their positions printed round them, the SWEEP mini toggle, a printed
OVERLOAD lamp, a red bypass lamp and a chrome footswitch, our own mouth mark and YAKZ in flared 1970s poster letters
with a magenta shadow, and the Greasy.wtf mark. The plate is path-traced from our own model (`tools/render_pedal.py`,
Blender, checked in under `tools/chassis/`); the print is painted from code (`tools/face_paint.py`). The knob pointers,
the SWEEP toggle and the bypass lamp are live on the pedal. The Q-Links are on the desk beside it. No brand names or
copied artwork on the skin.

## Status

0.3.0 (2026-12-14): skin only, a more detailed face (see Look). Parameters, programs and Q-Links unchanged. Built and tested offline, and tested on an MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-14.

0.2.0 (2026-12-14): renamed from Quackz (a better name for what it does: it talks) and a new 3D skin. Plugin, parameters, programs and Q-Links are unchanged (`Q-Links.json` is byte-identical to 0.1.2); the uid stays `Qckz`, so saved projects load. Built and tested offline (validator 0 errors / 0 warnings, host_sim PASS, desktop snapshot); not installed on an MPC, not seen there yet. An MPC that still has Quackz installed has the old folder next to the new one: remove the old one.

0.1.1 (2026-12-10): skin only: the status LEDs glow when on and stay dark when off, so a footswitch's state reads at a glance (`tools/led_glow.py`). Built and tested offline 2026-12-10 (validator 0 errors / 0 warnings, host_sim PASS, Q-Links unchanged); not installed on an MPC, not seen there yet.

Built and tested offline on 2026-12-09 (DSP tests, native + arm32 + arm64, validator 0 errors / 0 warnings, host_sim
PASS, level check, Knob FX check, desktop editor). Installed on an MPC Key 61 (MPC 3.10.1.12) on 2026-12-09;
tested on the Key 61 again on 2026-12-14 (0.3.0).

Needs MPC OS 3.10.1 or later with External plugins enabled: Preferences → Enhancements (Beta) → Enable Enhancements and
External Plugin Support.

## Build

```
python tools/build_all.py
```

## Changes

- 0.3.1 (2026-12-31): skin only: the pedal and its control deck lie on a butcher-block desk. No sound change.
- 0.3.0 (2026-12-14): first public release. More detailed pedal graphics (mouth, letters, print, screws, knob collars, enamel). No sound change.
- 0.2.0 (2026-12-14): renamed to Yakz; 3D pedal skin (Blender plate, live pointers), Q-Link desk redrawn. No sound change.
- 0.1.0 (2026-12-09): first build.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT licence. Copyright (c) 2026 GreasyCratez. No third-party DSP code; the filter is the textbook TPT state-variable
filter (Zavalishin, "The Art of VA Filter Design"). Fonts used for the skin art: Barlow and Sedgwick Ave (OFL;
licences in tools/fonts). The face lettering is hand-drawn in code.

* **0.1.2** (2026-12-13): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
