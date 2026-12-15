// quack_map.h - parameter defaults, the plain-value -> engine Settings map and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.

#pragma once

#include "quack_engine.h"
#include "quack_params.h"

#include <algorithm>
#include <cmath>
#include <initializer_list>

namespace qkp {

// Plain defaults, in parameter order (knobs 0..127, choices = index, switches 0/1). The manual's "auto-wah" starting
// point: SWEEP UP, RESPONSE SLOW, RANGE LO, MODE BP, PEAK high, BOOST OFF, GAIN to taste.
constexpr float kDef[kNumParams] = {
    64,                       // Level: unity
    1, 1, 1,                  // Mode BP, Response Slow, Range Lo
    96, 64,                   // Peak (8.3 on the dial), Gain (5.5)
    0, 0, 1,                  // Boost off, Sweep up, Engage on
    0, 0, 127,                // Voice Filter, Trigger Input, Mix 100 %
    0, 0, 0, 0, 0, 0, 0, 0,   // BENT
};

inline qkl::Settings toSettings(const float* v)
{
    auto i = [&](int k) { return (int)std::lround(v[k]); };
    auto b = [&](int k) { return v[k] >= 0.5f; };
    qkl::Settings s;
    s.level = v[kLevel];
    s.mode = std::clamp(i(kMode), 0, 3);
    s.response = std::clamp(i(kResponse), 0, 1);
    s.range = std::clamp(i(kRange), 0, 1);
    s.peak = v[kPeak]; s.gain = v[kGain];
    s.boost = b(kBoost);
    s.sweep = std::clamp(i(kSweep), 0, 1);
    s.engage = b(kEngage);
    s.voice = std::clamp(i(kVoice), 0, 2);
    s.trigger = std::clamp(i(kTrigger), 0, 4);
    s.mix = v[kMix];
    s.bend = b(kBend);
    s.bSqueal = v[kBSqueal]; s.bLampLag = v[kBLampLag]; s.bWobble = v[kBWobble]; s.bGobble = v[kBGobble];
    s.bSag = v[kBSag]; s.bTalk = v[kBTalk];
    s.bCaps = std::clamp(i(kBCaps), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

// Factory programs, each built around a different part of the pedal. The last five carry bends.
// Choice values: Mode 0 LP / 1 BP / 2 HP / 3 MIX; Response 0 Fast / 1 Slow; Range 0 Hi / 1 Lo; Sweep 0 Up / 1 Down;
// Voice 0 Filter / 1 Vowel / 2 Formant; Trigger 0 Input / 1-4 SC 1-4; Caps 0 Stock / 1 Big / 2 Tiny.
inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Funk Yak", { { kMode, 1 }, { kResponse, 0 }, { kRange, 1 }, { kPeak, 110 }, { kGain, 72 } } },
        { "Chewy Seventies", { { kMode, 1 }, { kResponse, 0 }, { kRange, 1 }, { kSweep, 1 }, { kPeak, 64 }, { kBoost, 1 }, { kGain, 48 }, { kLevel, 60 } } },
        { "Bass Bubble", { { kMode, 0 }, { kResponse, 1 }, { kRange, 1 }, { kSweep, 1 }, { kPeak, 104 }, { kGain, 58 } } },
        { "Talking Keys", { { kVoice, 1 }, { kMode, 1 }, { kResponse, 1 }, { kRange, 1 }, { kPeak, 84 }, { kGain, 66 } } },
        { "Yap Lead", { { kVoice, 1 }, { kMode, 2 }, { kResponse, 0 }, { kRange, 0 }, { kPeak, 100 }, { kGain, 70 } } },
        { "Throat Sweep", { { kVoice, 2 }, { kMode, 1 }, { kResponse, 1 }, { kRange, 1 }, { kPeak, 80 }, { kGain, 64 } } },
        { "Clav Snap", { { kMode, 2 }, { kResponse, 0 }, { kRange, 0 }, { kPeak, 92 }, { kGain, 78 } } },
        { "Rubber Synth", { { kMode, 0 }, { kResponse, 1 }, { kRange, 0 }, { kPeak, 118 }, { kGain, 54 } } },
        { "Wah Wow Drums", { { kVoice, 1 }, { kMode, 0 }, { kResponse, 0 }, { kRange, 1 }, { kPeak, 90 }, { kGain, 70 } } },
        { "Mix Mode Bass", { { kMode, 3 }, { kResponse, 1 }, { kRange, 1 }, { kSweep, 1 }, { kPeak, 116 }, { kGain, 60 } } },
        { "Yak Talk", { { kVoice, 2 }, { kMode, 2 }, { kResponse, 0 }, { kRange, 0 }, { kPeak, 96 }, { kGain, 72 }, { kLevel, 78 } } },
        { "Half Cocked", { { kMode, 1 }, { kResponse, 1 }, { kRange, 0 }, { kPeak, 100 }, { kGain, 40 }, { kMix, 80 } } },
        { "Sidechain Yak SC1", { { kTrigger, 1 }, { kMode, 0 }, { kResponse, 1 }, { kRange, 1 }, { kPeak, 100 }, { kGain, 80 } } },
        { "Bent: Squealer", { { kBend, 1 }, { kBSqueal, 90 }, { kMode, 1 }, { kResponse, 0 }, { kPeak, 100 }, { kGain, 64 }, { kLevel, 52 } } },
        { "Bent: Gobble Gobble", { { kBend, 1 }, { kBGobble, 100 }, { kVoice, 1 }, { kMode, 1 }, { kGain, 72 } } },
        { "Bent: Lamp Hangover", { { kBend, 1 }, { kBLampLag, 110 }, { kBWobble, 40 }, { kMode, 0 }, { kPeak, 110 } } },
        { "Bent: Sagging Rails", { { kBend, 1 }, { kBSag, 90 }, { kBoost, 1 }, { kGain, 70 }, { kMode, 1 }, { kResponse, 0 } } },
        { "Bent: Big Caps Talkback", { { kBend, 1 }, { kBCaps, 1 }, { kBTalk, 70 }, { kVoice, 2 }, { kMode, 0 }, { kPeak, 90 }, { kLevel, 58 } } },
    };
    return p;
}

}  // namespace qkp
