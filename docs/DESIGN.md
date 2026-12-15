# Quackz: design notes

Quackz is modelled on the Q-Tron+ envelope filter (itself a descendant of the Mu-Tron III), with two voices and a
sidechain trigger of our own. Brand names appear only here and in the README's "modelled on" line, never in the
plugin, its skin, parameters or programs.

## Sources (read 2026-12-09)

- The maker's Q-Tron+ user manual (PDF): controls, modes, the Mu-Tron-like setting, the FX loop, the overload LED.
- A front photo of the pedal, captured from the maker's product page as browser screenshots
  (`briefs/Quackz-ref/`, reference only, never shipped; `SOURCES.txt` lists them).
- General knowledge of the lineage: optical (LED + photocell) envelope response, state-variable filter.

## What the pedal is (from the manual)

| Control | The manual | Quackz |
|---|---|---|
| Gain 0-11 | sensitivity of the envelope; with Boost, also the input level | `gain`: follower drive 0.5 → 72 (×144 over the knob); Boost adds up to 18 dB |
| Boost | Normal / Boost | `boost`: front-end gain into a Padé tanh soft clip, output compensated by gain^-0.75 |
| Response | Fast (the original's snappy response) / Slow (smooth, vowel-like) | `response`: photocell 8/215 ms (Fast) or 48/649 ms (Slow), rise/fall to 90/10 % |
| Drive (Sweep) | Up / Down: sweep direction | `sweep`: Up opens with level, Down closes |
| Range | Hi / Lo; Lo emphasises vowels | `range`: Hi 330 Hz-3.5 kHz, Lo 150 Hz-1.6 kHz (the smaller box tops out near 3.5 kHz) |
| Peak 0-11 | Q | `peak`: Q 0.7 → 11.2 (×16 over the knob) |
| Mode | LP / BP / HP / Mix (Mix = BP + dry) | `mode`, MIX = 1.2 × BP + 0.55 × dry |
| Bypass | footswitch, red LED | `engage`, crossfaded, bit-exact when bypassed |
| FX loop | send/return between preamp and filter | not modelled (no send/return inside an MPC plugin) |
| Overload LED | lights on clipping | printed, unlit (the plugin never writes to the host) |

The manual's Mu-Tron-like setting (Sweep Down, Fast, Lo, BP, Peak mid, Boost on) is the program **Chewy Seventies**.

## Our reading of the numbers

These are our reading of the manual and of how the lineage sounds, not measurements of a circuit:

- **Sweep law**: the photocell value (0..1) maps to the cutoff on a log scale between the Range ends; the cutoff is
  smoothed in the log2 domain (0.6 per 16-sample block) so it never zips.
- **Follower**: rectified input averaged, squashed with d/(1+d) so a loud hit cannot pin it, then the photocell model:
  fast attack, a release that slows as the cell darkens ((0.5 + 0.5v) × the release time), which is the "bloom and
  hang" of an optical envelope.
- **Makeup gains** were set by the house level check (BS.1770 K-weighted pluck and pad signals), not by ear.

## Ours: Vowel, Formant, Trigger, Mix

- **Vowel**: three band-passes at the first three formants of a vowel table (A, E, I, O, U), walked along a path set by
  Mode (LP oo-oh-ah, BP oo-ah-eh, HP ah-eh-ee, MIX oo-ah-eh) by the photocell. Peak sets their Q.
- **Formant**: two band-passes, the second at a fixed ratio above the first (1.7 / 2.5 / 3.6 / 2.5 by Mode), both
  moved by the sweep: a throatier wah.
- **Trigger**: SC 1-4 reads DualBank 2's shared-memory sidechain bus (`/dev/shm/dualbank2-scbus-v1`, `src/scbus.h`
  copied verbatim so the plugins interoperate). Mapped once in the constructor; read once per host block. With no
  sender the filter rests.
- **Mix**: dry/wet after the soft ceiling.

## Why the Q-Links are on a desk

The house rule is vertical Q-Link columns of four. The real pedal prints its six knobs in one horizontal row, and the
user has rejected faces redrawn into rows or columns that the real pedal does not have. So the face is drawn as it is,
and a desk beside it carries three framed columns (FILTER, ENVELOPE, VOICE) bound to the same parameters. The desk is
labelled "ours, not on the pedal".

## The face (photo against ours)

| The real face | Ours |
|---|---|
| Black die-cast landscape box, bare silver rim | same |
| Six black ribbed knobs with white pointers; legends LP BP HP MIX, FAST SLOW, HI LO, OFF ON; bold white labels | same, same order and legends |
| SWEEP mini toggle with up/down arrows; OVERLOAD red LED | same (LED unlit) |
| Jack legends OUTPUT / FX SEND left, INPUT / FX RETURN right; DC jack on top | same, "24V" kept as printed |
| Maker's white script | "greasycratez" in the same place |
| Big magenta Q with a tongue-like tail | magenta duck-head Q (crest, eye) with an orange bill as its tail |
| Orange flared psychedelic product name | "UACKZ" hand-drawn in code: fat strokes swelling into curled spurs |
| White cross after the name | a white duck foot |
| Red bypass LED left of the name, hex-nut footswitch below | same places |

Look-and-fix rounds (2026-12-09): the first draw used a western woodtype font for the letters (read as "IIACKZ"), the
bill ran into the footswitch and off the face, the bypass LED sat on the first letter. Round 2 hand-drew the letters
and drooped the bill; round 3 packed the letters narrow with a round nib (too fat, counters closed); round 4 thinned
the nib and moved the footswitch under the letters, clear of the bill.

## BENT (REV GC-50, tangerine board, a duck call in the copper)

Rev GC-50 was reserved for Quackz in the 2026-12-09 wave brief. Six bends and a cap-swap switch, all gated by Bend;
their random sources are their own, so Bend Off is bit-identical to stock and Bend On with every bend at zero is stock
too (both tested). The bounding clip only runs while Squeal, Sag or Talkback is up.

| Bend | Pretend mod | Code |
|---|---|---|
| Squeal | PEAK trimpot shorted past its stop | Q × (1 + 14x²) |
| Lamp Lag | hot glue round the photocell | photocell release slowed up to ×66 |
| Wobble | finger on the LED leg | random drift of the cutoff, up to 1.4 octaves |
| Gobble | follower cap swapped for a sample-and-hold | the photocell value is held in steps |
| Sag | starved rails | hard clip and sputter on quiet notes |
| Talkback | output bodged into the detector | up to 2 × the output added to the follower |
| Caps | integrator caps swapped | Big one octave down, Tiny one octave up |

## Measured (tests/dsp_test.cpp, 48 kHz)

See the README. Also: a 25 s stress run with random parameters every block peaks at 1.31 (soft ceiling holds);
CPU 0.38-0.49 % of a PC core per voice.

## Not modelled / doubtful

- The FX loop and the live overload LED.
- Exact circuit values: the ranges, times and Q are our reading. The Fast/Slow times are plausible for an LED/LDR
  cell; not checked against a real unit.
