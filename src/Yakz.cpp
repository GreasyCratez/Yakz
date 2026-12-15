// Yakz.cpp - Yakz: an envelope filter / auto-wah insert effect for standalone MPCs, modelled on the Q-Tron+
// (Mu-Tron III lineage), with Vowel and Formant voices of our own and a sidechain trigger.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/quack_engine.h (signal flow in its header), the parameter list in src/quack_params.h, the
// defaults / settings map / factory programs in src/quack_map.h (shared with the tests). This file feeds the engine,
// reads the sidechain bus and formats the values for the screen.
//
// Threads (the MoodRing 0.1.3 way): Yakz never calls the host, never writes its own parameters and starts no
// threads. prepare() / reset() can arrive on the UI thread while process() runs (host contract), so they only raise a
// flag and the engine is reset at the start of the next block, on the audio thread.
//
// Sidechain: put "DualBank SC Send" on the track that should drive the sweep (a kick, a hi-hat, a vocal), pick SC 1-4
// there, and pick the same SC as TRIGGER here. The bus is mapped once in the constructor (src/scbus.h, the same file as
// DualBank 2's, so the three plugins share it); process() only reads lock-free atomics.
//
// MIDI: the MPC gives effects no MIDI and the real pedal has none, so there is no MIDI code.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "quack_engine.h"
#include "quack_map.h"
#include "quack_params.h"
#include "scbus.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace qkp;

class Yakz : public mpc::Plugin
{
public:
    Yakz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        auto ch = [&](const char* id, const char* name, std::vector<std::string> c, int idx) { addParam(choiceParam(id, name, c, (int)kDef[idx])); };
        knob("level", "Level", kLevel);
        // pedal face, left to right as printed
        ch("mode", "Mode", { "LP", "BP", "HP", "MIX" }, kMode);
        ch("response", "Response", { "Fast", "Slow" }, kResponse);
        ch("range", "Range", { "Hi", "Lo" }, kRange);
        knob("peak", "Peak", kPeak);
        knob("gain", "Gain", kGain);
        sw("boost", "Boost", kBoost);
        ch("sweep", "Sweep", { "Up", "Down" }, kSweep);
        sw("engage", "Engage", kEngage);
        // ours, on the desk
        ch("voice", "Voice", { "Filter", "Vowel", "Formant" }, kVoice);
        ch("trigger", "Trigger", { "Input", "SC 1", "SC 2", "SC 3", "SC 4" }, kTrigger);
        knob("mix", "Mix", kMix);
        // BENT page: circuit bends on the envelope filter's board. Plugin-only; inert while Bend is down.
        knob("b_squeal", "Squeal", kBSqueal);       // PEAK trimpot shorted past its stop: the filter wants to sing
        knob("b_lamplag", "Lamp Lag", kBLampLag);   // hot glue round the photocell: the sweep hangs and falls slowly
        knob("b_wobble", "Wobble", kBWobble);       // a finger on the LED leg: the cutoff drifts on its own
        knob("b_gobble", "Gobble", kBGobble);       // the follower's cap swapped for a sample-and-hold: steps
        knob("b_sag", "Sag", kBSag);                // starved rails: hard clip, quiet notes sputter out
        knob("b_talk", "Talkback", kBTalk);         // the output bodged back into the envelope detector
        addParam(choiceParam("b_caps", "Caps", { "Stock", "Big", "Tiny" }, 0));   // the integrator caps swapped
        addParam(boolParam("b_bend", "Bend", false));                             // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Yakz: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        const qkl::Settings s = toSettings(v);
        engine_.set(s);

        const int n = ctx.numFrames;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        if (!inL || !outL || n <= 0) return;
        if (!outR) outR = outL;
        if (!inR) inR = inL;

        // Sidechain: read the chosen bus channel once per host block (the sender writes whole blocks; see scbus.h).
        const int sc = s.trigger;   // 0 = input, 1..4 = SC 1..4
        if (sc != lastSc_) { reader_ = dualbank::ScReader(); lastSc_ = sc; }
        for (int done = 0; done < n;)
        {
            const int blk = std::min(kMaxHostBlock, n - done);
            const float* scp = nullptr;
            if (sc >= 1 && sc <= dualbank::kScChannels)
            {
                reader_.read(bus_.bus(), sc - 1, scBuf_, blk);
                scp = scBuf_;
            }
            engine_.process(inL + done, inR + done, outL + done, outR + done, scp, blk);
            done += blk;
        }
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        const int iv = (int)std::lround(v);
        switch (index)
        {
            case kLevel:
            {
                const float g = qkl::levelGain(v);
                if (g <= 0.0f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%+.1f dB", 20.0 * std::log10((double)g));
                out = buf; return true;
            }
            case kPeak: case kGain:
                std::snprintf(buf, sizeof buf, "%.1f", (double)qkl::dial11(v)); out = buf; return true;
            case kMix:
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(qkl::clamp127(v) / 127.0f * 100.0f)); out = buf; return true;
            case kBSqueal: case kBLampLag: case kBWobble: case kBGobble: case kBSag: case kBTalk:
                if (iv <= 0) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(qkl::clamp127(v) / 127.0f * 100.0f)); out = buf; return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static constexpr int kMaxHostBlock = 1024;

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Yakz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('Q', 'c', 'k', 'z');   // == "uid" in plugin.json
        i.version = 1020;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    void addPrograms()
    {
        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    qkl::Engine engine_;
    dualbank::ScBus bus_;
    dualbank::ScReader reader_;
    int lastSc_ = 0;
    float scBuf_[kMaxHostBlock] = {};
    double fs_ = 48000.0;
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Yakz)
