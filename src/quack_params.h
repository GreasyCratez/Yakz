// quack_params.h - Yakz parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The real pedal has no MIDI and no presets, so there is no CC map. Knob parameters are 0..127 (like the rest of the
// family); the screen shows them on the pedal's own 0-11 dial scale. The pedal's rotary switches (MODE, RESPONSE,
// RANGE, BOOST) and the SWEEP toggle are choices / switches in the order printed on the panel, left to right.

#pragma once

namespace qkp {

enum P
{
    kLevel,                                     // ours: output level (the host nudges parameter 0 on every load)
    // --- pedal face, left to right as printed: MODE, RESPONSE, RANGE, PEAK, GAIN, BOOST, then SWEEP and the footswitch
    kMode,                                      // rotary: LP / BP / HP / MIX (MIX = band-pass + the dry signal)
    kResponse,                                  // rotary: FAST / SLOW (envelope + photocell speed)
    kRange,                                     // rotary: HI / LO (where the sweep sits)
    kPeak,                                      // pot: resonance (Q)
    kGain,                                      // pot: envelope sensitivity (and level into the filter with BOOST on)
    kBoost,                                     // rotary: OFF / ON (gain into the filter: the "chewy" saturation)
    kSweep,                                     // mini toggle: UP / DOWN (the sweep direction; the manual's "Drive")
    kEngage,                                    // footswitch (true bypass) + the red LED beside it
    // --- ours, on the desk beside the pedal --------------------------------------------------------------------------
    kVoice,                                     // Filter (the pedal) / Vowel (a formant voice sliding through vowels) / Formant
    kTrigger,                                   // what drives the envelope: Input, or SC 1-4 from "DualBank SC Send"
    kMix,                                       // dry / wet
    // --- BENT page: circuit bends on the envelope filter's board, all inert while Bend is down ------------------------
    kBSqueal, kBLampLag, kBWobble, kBGobble, kBSag, kBTalk, kBCaps, kBend,
    kNumParams
};

}  // namespace qkp
