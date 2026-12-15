// quack_engine.h - Yakz DSP: an envelope-controlled filter (auto-wah) in the style of the Q-Tron+ / Mu-Tron III,
// with two voices of our own (Vowel, Formant) and a sidechain trigger.
//
// SPDX-License-Identifier: MIT
//
// Signal flow (stereo; one envelope drives both channels):
//   in -> preamp (BOOST on: GAIN raises the level into the filter, 0..+18 dB) -> soft-clipping drive (the "chewy"
//      saturation a hot signal gets in the real filter) -> VOICE:
//        Filter   a 2-pole state-variable filter, MODE picks LP / BP / HP / MIX (MIX = band-pass + the dry signal)
//        Vowel    three formant band-passes that slide through a vowel path (LP oo-oh-ah, BP oo-ah-eh = the quack,
//                 HP ah-eh-ee, MIX the BP path + dry)
//        Formant  two band-passes a fixed ratio apart that sweep together (a throat; MODE sets the ratio)
//      -> rail (the op-amps' soft ceiling) -> MIX (dry / wet) -> LEVEL -> the footswitch (crossfaded true bypass).
//   Control: |input| (or |sidechain| from "DualBank SC Send", TRIGGER) x GAIN -> envelope follower -> photocell
//      (vactrol) model: fast on, slow and non-linear off. RESPONSE picks fast or slow times. SWEEP UP: louder = higher
//      cutoff; DOWN: louder = lower. RANGE HI / LO sets where the sweep sits. PEAK sets the resonance.
// BENT: six bends + a cap-swap switch, all gated by the Bend master; their random source is their own, so the stock path
// is bit-identical while Bend is Off.
//
// Realtime: nothing is allocated, locked or read in process(). Control work runs every 16 samples (exp2 / log2 / tan
// for the filters in use, at most six); per sample only multiplies, adds and two divisions.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace qkl {

constexpr float kPi = 3.14159265358979f;
constexpr int kBlk = 16;              // control-rate step (samples)

inline float clamp127(float v) { return v < 0.0f ? 0.0f : (v > 127.0f ? 127.0f : v); }
inline float levelGain(float v) { v = clamp127(v); return v <= 64.0f ? std::pow(v / 64.0f, 1.6f) : 1.0f + (v - 64.0f) / 63.0f; }

// --- parameter maps (shared by the plugin's value text and the tests) -------------------------------------------------
inline float dial11(float v) { return clamp127(v) / 127.0f * 11.0f; }                               // the pedal's 0-11 dials
inline float peakQ(float p) { return 0.7f * std::pow(16.0f, clamp127(p) / 127.0f); }                // Q 0.7 .. 11.2
inline float sensK(float g) { return 0.5f * std::pow(144.0f, clamp127(g) / 127.0f); }               // envelope gain 0.5 .. 72
inline float boostDb(float g) { return 18.0f * clamp127(g) / 127.0f; }                              // BOOST on: 0 .. +18 dB
constexpr float kRangeLoHz[2] = { 330.0f, 150.0f };     // RANGE HI, LO: bottom of the sweep
constexpr float kRangeHiHz[2] = { 3500.0f, 1600.0f };   //               top of the sweep
// RESPONSE FAST, SLOW: envelope follower attack / release and photocell attack / release (seconds; our reading)
constexpr float kFolA[2] = { 0.0015f, 0.012f };
constexpr float kFolR[2] = { 0.030f, 0.110f };
constexpr float kVacA[2] = { 0.003f, 0.010f };
constexpr float kVacR[2] = { 0.050f, 0.140f };

// Vowel formants (Hz) and relative amplitudes, a common bass-voice table. RANGE HI scales them by 1.35.
struct Vowel { float f[3]; float a[3]; };
constexpr Vowel kVowels[5] = {
    { { 600.0f, 1040.0f, 2250.0f }, { 1.0f, 0.45f, 0.35f } },   // 0 A (ah)
    { { 400.0f, 1620.0f, 2400.0f }, { 1.0f, 0.25f, 0.30f } },   // 1 E (eh)
    { { 250.0f, 1750.0f, 2600.0f }, { 1.0f, 0.08f, 0.18f } },   // 2 I (ee)
    { { 400.0f, 750.0f, 2400.0f }, { 1.0f, 0.30f, 0.08f } },    // 3 O (oh)
    { { 350.0f, 600.0f, 2400.0f }, { 1.0f, 0.12f, 0.04f } },    // 4 U (oo)
};
constexpr int kVowelPath[4][3] = { { 4, 3, 0 }, { 4, 0, 1 }, { 0, 1, 2 }, { 4, 0, 1 } };   // per MODE: LP, BP, HP, MIX
constexpr float kFormantRatio[4] = { 1.7f, 2.5f, 3.6f, 2.5f };                             // F2 / F1 per MODE

// Output makeups per mode / voice, so every setting sits near the bypass level (measured with tools/level_check).
constexpr float kGainLP = 1.0f, kGainBP = 1.9f, kGainHP = 1.0f, kGainMixBP = 1.2f, kGainMixDry = 0.55f;
constexpr float kGainVowel = 4.6f, kGainFormant = 4.0f;

struct Settings
{
    float level = 64;
    int mode = 1, response = 1, range = 1;
    float peak = 88, gain = 64;
    bool boost = false;
    int sweep = 0;                  // 0 up, 1 down
    bool engage = true;
    int voice = 0;                  // 0 filter, 1 vowel, 2 formant
    int trigger = 0;                // 0 input, 1..4 SC 1..4
    float mix = 127;
    bool bend = false;
    float bSqueal = 0, bLampLag = 0, bWobble = 0, bGobble = 0, bSag = 0, bTalk = 0;
    int bCaps = 0;                  // 0 stock, 1 big caps (an octave down), 2 tiny caps (an octave up)
};

// Soft clipper (Pade tanh), clamped: no transcendental.
inline float chew(float x)
{
    if (x > 3.0f) return 1.0f;
    if (x < -3.0f) return -1.0f;
    const float x2 = x * x;
    return x * (27.0f + x2) / (27.0f + 9.0f * x2);
}

// The op-amps' ceiling: linear up to 0.9, then a soft knee that never passes 1.4.
inline float rail(float x)
{
    const float a = std::fabs(x);
    if (a <= 0.9f) return x;
    const float y = 0.9f + 0.5f * chew((a - 0.9f) * 2.0f);
    return x < 0.0f ? -y : y;
}

class Engine
{
public:
    static constexpr int kNF = 6;   // filters per channel: 0 main, 1-3 vowel formants, 4-5 formant pair

    Engine() { prepare(48000.0f); }

    void prepare(float fs)
    {
        fs_ = fs < 8000.0f ? 8000.0f : fs;
        auto per = [&](float sec) { return 1.0f - std::exp(-1.0f / (sec * fs_)); };
        auto perBlk = [&](float sec) { return 1.0f - std::exp(-(float)kBlk / (sec * fs_)); };
        for (int r = 0; r < 2; ++r)
        {
            cFolA_[r] = per(kFolA[r]); cFolR_[r] = per(kFolR[r]);
            cVacA_[r] = per(kVacA[r]); cVacR_[r] = per(kVacR[r]);
        }
        cEng_ = per(0.004f);
        cSw_ = perBlk(0.008f);       // switch crossfades / jumps
        cPar_ = perBlk(0.015f);      // knob smoothing
        cWob_ = perBlk(0.090f);
        reset();
    }

    void reset()
    {
        for (int c = 0; c < 2; ++c)
            for (int f = 0; f < kNF; ++f) svf_[c][f] = Svf();
        for (int f = 0; f < kNF; ++f) co_[f] = Coef();
        e_ = 0.0f; v_ = 0.0f; wetAbs_ = 0.0f;
        rng_ = 0x51A7C0DEu; wob_ = 0.0f; wobT_ = 0.0f; wobCnt_ = 0; gobCnt_ = 0; gobPos_ = 0.0f;
        first_ = true;                                          // the next block snaps every smoothed value
    }

    void set(const Settings& s)
    {
        s_ = s;
        s_.mode = std::clamp(s_.mode, 0, 3);
        s_.response = std::clamp(s_.response, 0, 1);
        s_.range = std::clamp(s_.range, 0, 1);
        s_.sweep = std::clamp(s_.sweep, 0, 1);
        s_.voice = std::clamp(s_.voice, 0, 2);
        s_.trigger = std::clamp(s_.trigger, 0, 4);
        s_.bCaps = std::clamp(s_.bCaps, 0, 2);
    }

    // Test / screen readouts
    float cutoffHz() const { return std::exp2(lfF_); }
    float vactrol() const { return v_; }
    float envelope() const { return e_; }
    float vowelHz(int j) const { return std::exp2(lfV_[j]); }

    // sc: the sidechain (mono) for this block when TRIGGER is SC 1-4, else may be nullptr (reads as silence).
    void process(const float* inL, const float* inR, float* outL, float* outR, const float* sc, int n)
    {
        if (first_) applyFirst();
        int i = 0;
        while (i < n)
        {
            const int m = std::min(kBlk, n - i);
            control(m);
            run(inL + i, inR + i, outL + i, outR + i, sc ? sc + i : nullptr, m);
            i += m;
        }
    }

private:
    struct Svf
    {
        float ic1 = 0.0f, ic2 = 0.0f;
        void flush() { if (std::fabs(ic1) < 1e-15f) ic1 = 0.0f; if (std::fabs(ic2) < 1e-15f) ic2 = 0.0f; }
    };
    // Coefficients now (per sample, interpolated linearly across the control block) and their step.
    struct Coef { float a1 = 0, a2 = 0, a3 = 0, k = 1, d1 = 0, d2 = 0, d3 = 0, dk = 0; bool on = false; };

    void target(Coef& c, float hz, float k, int m, bool snap)
    {
        const float g = std::tan(kPi * std::clamp(hz, 20.0f, 0.45f * fs_) / fs_);
        const float a1 = 1.0f / (1.0f + g * (g + k));
        const float a2 = g * a1, a3 = g * a2;
        if (snap || !c.on)
        {
            c.a1 = a1; c.a2 = a2; c.a3 = a3; c.k = k; c.d1 = c.d2 = c.d3 = c.dk = 0.0f;
        }
        else
        {
            const float r = 1.0f / (float)m;
            c.d1 = (a1 - c.a1) * r; c.d2 = (a2 - c.a2) * r; c.d3 = (a3 - c.a3) * r; c.dk = (k - c.k) * r;
        }
        c.on = true;
    }

    float rnd() { rng_ = rng_ * 1664525u + 1013904223u; return (float)(rng_ >> 8) * (2.0f / 16777216.0f) - 1.0f; }

    void applyFirst()
    {
        // snap every smoothed value to its target (first block after a reset)
        for (int v = 0; v < 3; ++v) wVoice_[v] = (v == s_.voice) ? 1.0f : 0.0f;
        for (int k = 0; k < 4; ++k) wMode_[k] = (k == s_.mode) ? 1.0f : 0.0f;
        kS_ = 1.0f / peakQ(s_.peak);
        mixS_ = clamp127(s_.mix) / 127.0f;
        lvlS_ = levelGain(s_.level);
        engF_ = s_.engage ? 1.0f : 0.0f;
        bgS_ = s_.boost ? std::pow(10.0f, boostDb(s_.gain) / 20.0f) : 1.0f;
        sensS_ = sensK(s_.gain);
        lfF_ = std::log2(kRangeLoHz[s_.range]);
        const Vowel& v0 = kVowels[kVowelPath[s_.mode][0]];
        for (int j = 0; j < 3; ++j) { lfV_[j] = std::log2(v0.f[j]); ampV_[j] = v0.a[j]; }
        lfR_ = std::log2(kFormantRatio[s_.mode]);
        snap_ = true;
        first_ = false;
    }

    void control(int m)
    {
        const Settings& s = s_;
        // smoothed switches and knobs
        for (int v = 0; v < 3; ++v) wVoice_[v] += (((v == s.voice) ? 1.0f : 0.0f) - wVoice_[v]) * cSw_;
        for (int k = 0; k < 4; ++k) wMode_[k] += (((k == s.mode) ? 1.0f : 0.0f) - wMode_[k]) * cSw_;
        float q = peakQ(s.peak);
        if (s.bend && s.bSqueal > 0.0f) { const float x = clamp127(s.bSqueal) / 127.0f; q *= 1.0f + 14.0f * x * x; }
        kS_ += (1.0f / q - kS_) * cPar_;
        mixS_ += (clamp127(s.mix) / 127.0f - mixS_) * cPar_;
        if (std::fabs(clamp127(s.mix) / 127.0f - mixS_) < 1e-6f) mixS_ = clamp127(s.mix) / 127.0f;   // Mix 0 = dry, exactly
        lvlS_ += (levelGain(s.level) - lvlS_) * cPar_;
        if (std::fabs(levelGain(s.level) - lvlS_) < 1e-6f) lvlS_ = levelGain(s.level);
        const float bgT = s.boost ? std::pow(10.0f, boostDb(s.gain) / 20.0f) : 1.0f;
        bgS_ += (bgT - bgS_) * cPar_;
        sensS_ += (sensK(s.gain) - sensS_) * cPar_;

        // where the sweep is (0 = rest, 1 = fully swept)
        float pos = s.sweep == 0 ? v_ : 1.0f - v_;
        float oct = 0.0f;
        if (s.bend)
        {
            if (s.bGobble > 0.0f)
            {   // the follower's hold cap swapped for a sample-and-hold: the sweep moves in steps
                const float x = clamp127(s.bGobble) / 127.0f;
                if (--gobCnt_ <= 0)
                {
                    gobPos_ = pos;
                    gobCnt_ = std::max(1, (int)((0.090f - 0.075f * x) * fs_ / (float)kBlk));
                }
                pos = gobPos_;
            }
            if (s.bWobble > 0.0f)
            {   // a finger on the photocell: a slow, random drift of the cutoff
                if (--wobCnt_ <= 0) { wobT_ = rnd(); wobCnt_ = (int)((0.06f + 0.10f * (rnd() * 0.5f + 0.5f)) * fs_ / (float)kBlk); }
                wob_ += (wobT_ - wob_) * cWob_;
                oct += 1.4f * (clamp127(s.bWobble) / 127.0f) * wob_;
            }
            if (s.bCaps == 1) oct -= 1.0f;
            else if (s.bCaps == 2) oct += 1.0f;
        }
        const float lo = std::log2(kRangeLoHz[s.range]), hi = std::log2(kRangeHiHz[s.range]);
        lfF_ += (lo + pos * (hi - lo) + oct - lfF_) * (snap_ ? 1.0f : 0.6f);
        // the jump of a RANGE or caps switch is smoothed by the photocell-speed term above (0.6 per block = ~0.5 ms)
        const float fMain = std::exp2(lfF_);
        const float kF = 1.0f / (2.0f + 1.2f / std::max(kS_, 1e-3f));   // formant Q follows PEAK

        if (wVoice_[0] > 1e-4f) target(co_[0], fMain, kS_, m, snap_); else co_[0].on = false;
        if (wVoice_[1] > 1e-4f)
        {
            const int* path = kVowelPath[s.mode];
            const float t = pos * 2.0f;
            const int seg = t >= 1.0f ? 1 : 0;
            const float u = std::clamp(t - (float)seg, 0.0f, 1.0f);
            const Vowel& a = kVowels[path[seg]];
            const Vowel& b = kVowels[path[seg + 1]];
            const float mul = (s.range == 0 ? 0.433f : 0.0f) + oct;                         // log2(1.35) = 0.433
            for (int j = 0; j < 3; ++j)
            {
                const float lf = std::log2(a.f[j] + (b.f[j] - a.f[j]) * u) + mul;
                lfV_[j] += (lf - lfV_[j]) * (snap_ ? 1.0f : 0.6f);
                ampV_[j] += (a.a[j] + (b.a[j] - a.a[j]) * u - ampV_[j]) * (snap_ ? 1.0f : 0.6f);
                target(co_[1 + j], std::exp2(lfV_[j]), kF, m, snap_);
            }
        }
        else { co_[1].on = co_[2].on = co_[3].on = false; }
        if (wVoice_[2] > 1e-4f)
        {
            lfR_ += (std::log2(kFormantRatio[s.mode]) - lfR_) * (snap_ ? 1.0f : cSw_);
            target(co_[4], fMain, kF, m, snap_);
            target(co_[5], fMain * std::exp2(lfR_), kF, m, snap_);
        }
        else { co_[4].on = co_[5].on = false; }
        snap_ = false;
        for (int c = 0; c < 2; ++c)
            for (int f = 0; f < kNF; ++f)
            {
                if (!co_[f].on) svf_[c][f] = Svf();      // idle filters rest at zero and fade in cleanly
                else svf_[c][f].flush();
            }
    }

    void run(const float* inL, const float* inR, float* outL, float* outR, const float* sc, int m)
    {
        const Settings& s = s_;
        const int r = s.response;
        // the bounding clip is part of the bends that can run away (Squeal, Sag, Talkback); Bend on with those at 0 is
        // the stock sound
        const bool clip = s.bend && (s.bSqueal > 0.0f || s.bSag > 0.0f || s.bTalk > 0.0f);
        const float lag = s.bend ? 1.0f - 0.985f * (clamp127(s.bLampLag) / 127.0f) : 1.0f;
        const float talk = s.bend ? 2.0f * (clamp127(s.bTalk) / 127.0f) : 0.0f;
        const float sag = s.bend ? clamp127(s.bSag) / 127.0f : 0.0f;
        const float drive = 0.5f * (1.0f + 3.0f * sag);
        const float invDrive = 1.0f / drive;
        const float outComp = 1.0f / std::pow(bgS_, 0.75f);       // BOOST: the level rises a quarter as fast as the boost
        const float wv0 = wVoice_[0], wv1 = wVoice_[1], wv2 = wVoice_[2];
        const float sqk = std::sqrt(co_[0].k);
        const float lpG = kGainLP * std::sqrt(sqk);                  // low-pass: tame the resonant peak's loudness
        const float wm0 = wMode_[0], wm1 = wMode_[1], wm2 = wMode_[2], wm3 = wMode_[3];
        const float tgtEng = s.engage ? 1.0f : 0.0f;
        const float mixT = mixS_, lvl = lvlS_;
        for (int i = 0; i < m; ++i)
        {
            const float xL = inL[i], xR = inR[i];
            // --- control: envelope follower and photocell
            float det = s.trigger == 0 ? 0.5f * (std::fabs(xL) + std::fabs(xR)) : (sc ? std::fabs(sc[i]) : 0.0f);
            if (talk > 0.0f) det += talk * wetAbs_;
            const float d = det * sensS_;
            const float dc = d / (1.0f + d);                    // the LED's drive saturates: 0..1
            e_ += (dc - e_) * (dc > e_ ? cFolA_[r] : cFolR_[r]);
            const float c = e_;
            if (c > v_) v_ += (c - v_) * cVacA_[r];
            else v_ += (c - v_) * cVacR_[r] * (0.5f + 0.5f * v_) * lag;   // the photocell lets go slower in the dark
            // --- audio, per channel
            float y[2];
            const float xs[2] = { xL, xR };
            for (int ch = 0; ch < 2; ++ch)
            {
                const float x = xs[ch];
                const float v0 = chew(x * bgS_ * drive) * invDrive;
                float wet = 0.0f;
                if (co_[0].on)
                {
                    Svf& f = svf_[ch][0];
                    const Coef& k = co_[0];
                    const float v3 = v0 - f.ic2;
                    const float v1 = k.a1 * f.ic1 + k.a2 * v3;
                    const float v2 = f.ic2 + k.a2 * f.ic1 + k.a3 * v3;
                    f.ic1 = 2.0f * v1 - f.ic1; f.ic2 = 2.0f * v2 - f.ic2;
                    const float bp = sqk * v1;                          // band-pass rises with PEAK (sqrt Q)
                    const float hp = v0 - k.k * v1 - v2;
                    wet += wv0 * (wm0 * lpG * v2 + wm1 * kGainBP * bp + wm2 * kGainHP * hp + wm3 * kGainMixBP * bp);
                }
                if (co_[1].on)
                {
                    float sum = 0.0f;
                    for (int j = 0; j < 3; ++j)
                    {
                        Svf& f = svf_[ch][1 + j];
                        const Coef& k = co_[1 + j];
                        const float v3 = v0 - f.ic2;
                        const float v1 = k.a1 * f.ic1 + k.a2 * v3;
                        const float v2 = f.ic2 + k.a2 * f.ic1 + k.a3 * v3;
                        f.ic1 = 2.0f * v1 - f.ic1; f.ic2 = 2.0f * v2 - f.ic2;
                        sum += ampV_[j] * k.k * v1;
                    }
                    wet += wv1 * kGainVowel * sum;
                }
                if (co_[4].on)
                {
                    float sum = 0.0f;
                    for (int j = 0; j < 2; ++j)
                    {
                        Svf& f = svf_[ch][4 + j];
                        const Coef& k = co_[4 + j];
                        const float v3 = v0 - f.ic2;
                        const float v1 = k.a1 * f.ic1 + k.a2 * v3;
                        const float v2 = f.ic2 + k.a2 * f.ic1 + k.a3 * v3;
                        f.ic1 = 2.0f * v1 - f.ic1; f.ic2 = 2.0f * v2 - f.ic2;
                        sum += (j == 0 ? 1.0f : 0.7f) * k.k * v1;
                    }
                    wet += wv2 * kGainFormant * sum;
                }
                wet += wm3 * kGainMixDry * v0;                     // MIX mode: the dry instrument beside the band-pass
                wet *= outComp;
                if (clip)
                {
                    if (sag > 0.0f && c < 0.12f * sag) wet *= c / (0.12f * sag);   // starved rails sputter on quiet notes
                    wet = 2.0f * chew(0.5f * wet);
                }
                wet = rail(wet);
                const float o = (x + (wet - x) * mixT) * lvl;
                y[ch] = x + (o - x) * engF_;
            }
            if (talk > 0.0f) wetAbs_ = 0.5f * (std::fabs(y[0]) + std::fabs(y[1]));
            outL[i] = y[0];
            outR[i] = y[1];
            engF_ += (tgtEng - engF_) * cEng_;
            if (std::fabs(tgtEng - engF_) < 1e-6f) engF_ = tgtEng;          // settle exactly: bypass is bit-exact
            for (int f = 0; f < kNF; ++f)
            {
                Coef& k = co_[f];
                k.a1 += k.d1; k.a2 += k.d2; k.a3 += k.d3; k.k += k.dk;
            }
        }
    }

    Settings s_;
    float fs_ = 48000.0f;
    float cFolA_[2] = {}, cFolR_[2] = {}, cVacA_[2] = {}, cVacR_[2] = {};
    float cEng_ = 0.0f, cSw_ = 0.0f, cPar_ = 0.0f, cWob_ = 0.0f;
    Svf svf_[2][kNF];
    Coef co_[kNF];
    float e_ = 0.0f, v_ = 0.0f, wetAbs_ = 0.0f;
    float wVoice_[3] = {}, wMode_[4] = {};
    float kS_ = 1.0f, mixS_ = 1.0f, lvlS_ = 1.0f, engF_ = 1.0f, bgS_ = 1.0f, sensS_ = 1.0f;
    float lfF_ = 8.0f, lfV_[3] = { 8.0f, 9.0f, 11.0f }, ampV_[3] = { 1.0f, 0.3f, 0.1f }, lfR_ = 1.3f;
    // bends (own random source)
    uint32_t rng_ = 1;
    float wob_ = 0.0f, wobT_ = 0.0f, gobPos_ = 0.0f;
    int wobCnt_ = 0, gobCnt_ = 0;
    bool first_ = true, snap_ = true;
};

}  // namespace qkl
