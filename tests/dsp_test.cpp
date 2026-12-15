// DSP tests for src/quack_engine.h (no plugin framework). Build: python tools/run_tests.py (or tools/build_all.py).
//
// Measures the core effect (the sweep range per RANGE and SWEEP, the filter's response per MODE, the envelope / photocell
// times per RESPONSE, the vowel path, the sidechain trigger), checks bypass / Mix 0 bit-exactness and Bend Off,
// level-matches Init and every program against bypass on a plucked saw and a drum-like loop, renders every factory
// program and stresses every voice and mode with random parameters. Prints a PC CPU figure.
#include "quack_map.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <functional>
#include <vector>

using namespace qkl;
using qkp::kDef;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    Engine e;
    std::vector<float> L, R;
    Run() { e.prepare(FS); }
    void feed(int n, const std::function<float(int)>& f, const std::function<Settings(int)>& g,
              const std::function<float(int)>* sc = nullptr)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), sb(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) { a[k] = f(i + k); sb[k] = sc ? (*sc)(i + k) : 0.0f; }
            e.set(g(i));
            e.process(a.data(), a.data(), oa.data(), ob.data(), sc ? sb.data() : nullptr, m);
            for (int k = 0; k < m; ++k) { L[i + k] = oa[k]; R[i + k] = ob[k]; }
        }
    }
    void feed(int n, const std::function<float(int)>& f, const Settings& s) { feed(n, f, [&](int) { return s; }); }
    float rms(int from, int to) const
    {
        double s = 0; int c = 0;
        for (int i = from; i < to && i < (int)L.size(); ++i) { s += (double)L[i] * L[i] + (double)R[i] * R[i]; c += 2; }
        return (float)std::sqrt(s / std::max(1, c));
    }
    float peak() const { float p = 0; for (size_t i = 0; i < L.size(); ++i) p = std::max(p, std::max(std::fabs(L[i]), std::fabs(R[i]))); return p; }
    bool finite(float lim) const
    {
        for (size_t i = 0; i < L.size(); ++i)
            if (!std::isfinite(L[i]) || !std::isfinite(R[i]) || std::fabs(L[i]) > lim || std::fabs(R[i]) > lim) return false;
        return true;
    }
};

static Settings base() { return qkp::toSettings(kDef); }

static Settings fromProgram(const qkp::ProgDef& pd)
{
    float v[qkp::kNumParams];
    for (int i = 0; i < qkp::kNumParams; ++i) v[i] = kDef[i];
    for (const qkp::KV& x : pd.kv) v[x.p] = x.v;
    return qkp::toSettings(v);
}

static std::function<float(int)> sine(float hz, float amp) { return [=](int i) { return amp * std::sin(2.0f * kPi * hz * (float)i / FS); }; }
static float noiseAt(int i) { uint32_t x = (uint32_t)i * 2654435761u; x ^= x >> 15; x *= 2246822519u; x ^= x >> 13; return (float)(x & 0xFFFF) / 32768.0f - 1.0f; }

// a plucked saw: four notes a second, each decaying (the family's level-check signal)
static std::function<float(int)> pluck(float amp = 0.45f)
{
    return [=](int i) {
        static const float notes[4] = { 110.0f, 146.83f, 196.0f, 130.81f };
        const int per = (int)FS / 2;
        const int n = i / per;
        const float t = (float)(i % per) / FS;
        const float f = notes[n & 3];
        const float ph = std::fmod(f * t, 1.0f);
        return amp * (2.0f * ph - 1.0f) * std::exp(-t * 5.0f);
    };
}

// a drum-ish loop: a kick (falling sine) on 1 and 3, noise snares on 2 and 4, 120 bpm
static std::function<float(int)> drums()
{
    return [=](int i) {
        const int beat = (int)(FS * 0.5f);
        const int b = (i / beat) & 3;
        const float t = (float)(i % beat) / FS;
        if (b == 0 || b == 2) { const float ph = 2.0f * kPi * (45.0f * t + 60.0f * (1.0f - std::exp(-t * 30.0f)) / 30.0f); return 0.8f * std::sin(ph) * std::exp(-t * 9.0f); }
        return 0.45f * noiseAt(i) * std::exp(-t * 18.0f);
    };
}


// ---- the house level check (handbook tools/level_check.cpp): its signals and BS.1770 K-weighted loudness ----------
static void houseSignal(int n, bool pad, std::vector<float>& x)
{
    x.assign((size_t)n, 0.0f);
    const float notes[4] = { 110.0f, 146.83f, 164.81f, 98.0f };
    for (int i = 0; i < n; ++i)
    {
        const double t = i / (double)FS;
        if (pad) { double v = 0; for (double f : { 220.0, 277.18, 329.63 }) { double ph = std::fmod(t * f, 1.0); v += 2 * ph - 1; } x[(size_t)i] = (float)(0.18 * v); }
        else { const int k = (int)(t / 0.5); const double tt = t - k * 0.5; const double ph = std::fmod(tt * notes[k % 4], 1.0);
               x[(size_t)i] = (float)(0.5 * (2 * ph - 1) * std::exp(-tt / 0.12)); }
    }
}
struct Biquad { double b0, b1, b2, a1, a2, z1 = 0, z2 = 0;
    double run(double x) { double y = b0 * x + z1; z1 = b1 * x - a1 * y + z2; z2 = b2 * x - a2 * y; return y; } };
static void kWeight(Biquad& s1, Biquad& s2)
{
    const double pi = 3.14159265358979323846, SR = FS;
    { double f0 = 1681.974450955533, G = 3.999843853973347, Q = 0.7071752369554196;
      double K = std::tan(pi * f0 / SR), Vh = std::pow(10.0, G / 20.0), Vb = std::pow(Vh, 0.4996667741545416);
      double a0 = 1.0 + K / Q + K * K;
      s1.b0 = (Vh + Vb * K / Q + K * K) / a0; s1.b1 = 2.0 * (K * K - Vh) / a0; s1.b2 = (Vh - Vb * K / Q + K * K) / a0;
      s1.a1 = 2.0 * (K * K - 1.0) / a0; s1.a2 = (1.0 - K / Q + K * K) / a0; }
    { double f0 = 38.13547087602444, Q = 0.5003270373238773, K = std::tan(pi * f0 / SR);
      double a0 = 1.0 + K / Q + K * K;
      s2.b0 = 1.0; s2.b1 = -2.0; s2.b2 = 1.0; s2.a1 = 2.0 * (K * K - 1.0) / a0; s2.a2 = (1.0 - K / Q + K * K) / a0; }
}
static double loudness(const std::vector<float>& L, const std::vector<float>& R, size_t from)
{
    Biquad a1, a2, b1, b2; kWeight(a1, a2); kWeight(b1, b2);
    double s = 0.0; size_t n = 0;
    for (size_t i = 0; i < L.size(); ++i)
    {
        const double l = a2.run(a1.run(L[i])), r = b2.run(b1.run(R[i]));
        if (i >= from) { s += l * l + r * r; ++n; }
    }
    return -0.691 + 10.0 * std::log10(s / (double)std::max<size_t>(1, n) + 1e-20);
}

static float dbOf(float a, float b) { return 20.0f * std::log10(std::max(a, 1e-9f) / std::max(b, 1e-9f)); }

int main()
{
    const int N1 = (int)FS;

    // ---- 1. the sweep range: rest and full sweep per RANGE, UP and DOWN --------------------------------------------
    for (int range = 0; range < 2; ++range)
        for (int sweep = 0; sweep < 2; ++sweep)
        {
            Settings s = base(); s.range = range; s.sweep = sweep; s.gain = 127;
            Run q; q.feed(N1, [](int) { return 0.0f; }, s);
            const float rest = q.e.cutoffHz();
            Run r; r.feed(N1, sine(220.0f, 0.9f), s);
            const float swept = r.e.cutoffHz();
            const float lo = kRangeLoHz[range], hi = kRangeHiHz[range];
            std::printf("range %s sweep %s: rest %.0f Hz, loud %.0f Hz (range %.0f..%.0f)\n", range ? "LO" : "HI", sweep ? "DOWN" : "UP",
                        rest, swept, lo, hi);
            if (sweep == 0)
            {
                CHECK(std::fabs(rest / lo - 1.0f) < 0.02f, "UP rest %.1f vs %.1f", rest, lo);
                CHECK(std::log2(swept / lo) > 0.85f * std::log2(hi / lo), "UP loud reaches %.0f", swept);
            }
            else
            {
                CHECK(std::fabs(rest / hi - 1.0f) < 0.02f, "DOWN rest %.1f vs %.1f", rest, hi);
                CHECK(std::log2(hi / swept) > 0.85f * std::log2(hi / lo), "DOWN loud reaches %.0f", swept);
            }
        }

    // ---- 2. the filter's response per MODE (GAIN 0 and a quiet tone: the filter rests at the bottom of the range) ---
    {
        auto gainAt = [&](int mode, float hz) {
            Settings s = base(); s.mode = mode; s.range = 1; s.gain = 0; s.peak = 64; s.sweep = 0;
            Run r; r.feed(N1, sine(hz, 0.01f), s);
            return r.rms(N1 / 2, N1) / (0.01f / std::sqrt(2.0f));
        };
        const float f0 = kRangeLoHz[1];
        const float lpLow = gainAt(0, f0 / 4), lpHigh = gainAt(0, f0 * 8);
        const float bpPk = gainAt(1, f0), bpLow = gainAt(1, f0 / 8), bpHigh = gainAt(1, f0 * 8);
        const float hpLow = gainAt(2, f0 / 4), hpHigh = gainAt(2, f0 * 8);
        std::printf("MODE response at rest (fc %.0f Hz, PEAK 5.5): LP %.1f / %.1f dB, BP %.1f peak, %.1f / %.1f dB off, HP %.1f / %.1f dB\n",
                    f0, dbOf(lpLow, 1), dbOf(lpHigh, 1), dbOf(bpPk, 1), dbOf(bpLow, 1), dbOf(bpHigh, 1), dbOf(hpLow, 1), dbOf(hpHigh, 1));
        CHECK(lpLow > 10 * lpHigh, "LP does not low-pass");
        CHECK(hpHigh > 10 * hpLow, "HP does not high-pass");
        CHECK(bpPk > 8 * bpLow && bpPk > 8 * bpHigh, "BP has no peak");
        // PEAK raises the resonance
        Settings s = base(); s.mode = 0; s.range = 1; s.gain = 0;
        s.peak = 0; Run a; a.feed(N1, sine(f0, 0.01f), s);
        s.peak = 127; Run b; b.feed(N1, sine(f0, 0.01f), s);
        const float lpQlo = a.rms(N1 / 2, N1), lpQhi = b.rms(N1 / 2, N1);
        std::printf("PEAK 0 -> 11: LP gain at the cutoff %+.1f dB\n", dbOf(lpQhi, lpQlo));
        CHECK(dbOf(lpQhi, lpQlo) > 12.0f, "PEAK barely changes the resonance");
    }

    // ---- 3. RESPONSE: photocell rise and fall times on a tone burst ------------------------------------------------
    {
        float rise[2], fall[2];
        for (int resp = 0; resp < 2; ++resp)
        {
            Settings s = base(); s.response = resp; s.gain = 90;
            Engine e; e.prepare(FS); e.set(s);
            std::vector<float> in(B), o1(B), o2(B);
            int t90 = -1, t10 = -1; float vmax = 0;
            const int on = (int)(0.5f * FS), total = (int)(3.0f * FS);
            std::vector<float> vt;
            for (int i = 0; i < total; i += B)
            {
                for (int k = 0; k < B; ++k) in[k] = (i + k) < on ? 0.5f * std::sin(2.0f * kPi * 330.0f * (float)(i + k) / FS) : 0.0f;
                e.process(in.data(), in.data(), o1.data(), o2.data(), nullptr, B);
                vt.push_back(e.vactrol());
            }
            for (float v : vt) vmax = std::max(vmax, v);
            for (size_t k = 0; k < vt.size(); ++k)
            {
                const int t = (int)k * B;
                if (t90 < 0 && vt[k] >= 0.9f * vmax) t90 = t;
                if (t > on && t10 < 0 && vt[k] <= 0.1f * vmax) t10 = t - on;
            }
            rise[resp] = t90 * 1000.0f / FS; fall[resp] = t10 * 1000.0f / FS;
            std::printf("RESPONSE %s: photocell to 90 %% in %.1f ms, back to 10 %% in %.0f ms\n", resp ? "SLOW" : "FAST", rise[resp], fall[resp]);
        }
        CHECK(rise[0] < rise[1] && fall[0] < fall[1], "SLOW is not slower than FAST");
        CHECK(rise[0] < 15.0f && fall[0] > 40.0f && fall[1] < 1500.0f, "photocell times out of range");
    }

    // ---- 4. the vowel path (BP = the quack: oo -> ah -> eh) ----------------------------------------------------------
    {
        Settings s = base(); s.voice = 1; s.mode = 1; s.range = 1; s.gain = 127;
        Run q; q.feed(N1, [](int) { return 0.0f; }, s);
        const float f1r = q.e.vowelHz(0), f2r = q.e.vowelHz(1);
        Run r; r.feed(N1, sine(220.0f, 0.9f), s);
        const float f1l = r.e.vowelHz(0), f2l = r.e.vowelHz(1);
        std::printf("Vowel BP path: rest F1 %.0f F2 %.0f (oo 350/600), loud F1 %.0f F2 %.0f (towards eh 400/1620)\n", f1r, f2r, f1l, f2l);
        CHECK(std::fabs(f1r - 350.0f) < 10.0f && std::fabs(f2r - 600.0f) < 15.0f, "vowel rest is not oo");
        CHECK(f2l > 1200.0f, "vowel loud does not reach eh");
    }

    // ---- 5. sidechain TRIGGER: a silent track swept by the sidechain, and nothing without a sender ------------------
    {
        Settings s = base(); s.trigger = 1; s.gain = 64;
        std::function<float(int)> kick = [](int i) { const float t = (float)(i % 24000) / FS; return 0.9f * std::sin(2.0f * kPi * 60.0f * t) * std::exp(-t * 12.0f); };
        Run a; a.feed(N1, sine(330.0f, 0.2f), [&](int) { return s; }, &kick);
        float hi = 0;
        // the cutoff moves with the sidechain, not the (steady) input
        Run b; b.feed(N1, sine(330.0f, 0.2f), [&](int) { return s; }, nullptr);
        hi = a.e.cutoffHz();
        (void)hi;
        Engine e; e.prepare(FS); e.set(s);
        std::vector<float> in(B), sc(B), o1(B), o2(B);
        float cmin = 1e9f, cmax = 0;
        for (int i = 0; i < 2 * N1; i += B)
        {
            for (int k = 0; k < B; ++k) { in[k] = 0.2f * std::sin(2.0f * kPi * 330.0f * (float)(i + k) / FS); sc[k] = kick(i + k); }
            e.process(in.data(), in.data(), o1.data(), o2.data(), sc.data(), B);
            if (i > N1 / 2) { cmin = std::min(cmin, e.cutoffHz()); cmax = std::max(cmax, e.cutoffHz()); }
        }
        std::printf("Trigger SC 1: cutoff swings %.0f..%.0f Hz with the sidechain kick; no sender: %.0f Hz (rest)\n", cmin, cmax, b.e.cutoffHz());
        CHECK(cmax > 2.0f * cmin, "sidechain does not sweep");
        CHECK(std::fabs(b.e.cutoffHz() / kRangeLoHz[1] - 1.0f) < 0.02f, "no sender should rest");
    }

    // ---- 6. bypass and Mix 0 are bit-exact ---------------------------------------------------------------------------
    {
        Settings s = base(); s.engage = false;
        Run r; r.feed(N1, pluck(), s);
        bool exact = true; auto f = pluck();
        for (int i = 0; i < N1; ++i) if (r.L[i] != f(i) || r.R[i] != f(i)) { exact = false; break; }
        CHECK(exact, "bypass not bit-exact");
        s = base(); s.mix = 0;
        Run m; m.feed(N1, pluck(), s);
        exact = true;
        for (int i = N1 / 4; i < N1; ++i) if (m.L[i] != f(i)) { exact = false; break; }
        CHECK(exact, "Mix 0 not dry");
    }

    // ---- 7. Bend Off is bit-identical (random bend knobs, every voice and mode); Bend on with zero bends too ---------
    {
        uint32_t seed = 77;
        auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return (float)(seed >> 8) / 16777216.0f; };
        for (int voice = 0; voice < 3; ++voice)
            for (int mode = 0; mode < 4; ++mode)
            {
                Settings s = base(); s.voice = voice; s.mode = mode; s.gain = 80;
                Run a; a.feed(N1, drums(), s);
                Settings t = s;
                t.bSqueal = 127 * rnd(); t.bLampLag = 127 * rnd(); t.bWobble = 127 * rnd(); t.bGobble = 127 * rnd();
                t.bSag = 127 * rnd(); t.bTalk = 127 * rnd(); t.bCaps = (int)(rnd() * 3) % 3;
                Run b; b.feed(N1, drums(), t);
                Settings u = s; u.bend = true;
                Run c; c.feed(N1, drums(), u);
                bool same = true, same2 = true;
                for (int i = 0; i < N1; ++i) { if (a.L[i] != b.L[i]) same = false; if (a.L[i] != c.L[i]) same2 = false; }
                CHECK(same, "Bend Off not bit-identical (voice %d mode %d)", voice, mode);
                CHECK(same2, "Bend on with zero bends not stock (voice %d mode %d)", voice, mode);
            }
        // each bend changes the sound when Bend is on
        const char* names[7] = { "Squeal", "Lamp Lag", "Wobble", "Gobble", "Sag", "Talkback", "Caps" };
        for (int k = 0; k < 7; ++k)
        {
            Settings s = base(); s.gain = 80;
            Run a; a.feed(N1, drums(), s);
            Settings t = s; t.bend = true;
            switch (k) { case 0: t.bSqueal = 100; break; case 1: t.bLampLag = 100; break; case 2: t.bWobble = 100; break;
                         case 3: t.bGobble = 100; break; case 4: t.bSag = 100; break; case 5: t.bTalk = 100; break; default: t.bCaps = 1; }
            Run b; b.feed(N1, drums(), t);
            double d = 0; for (int i = 0; i < N1; ++i) d += std::fabs(a.L[i] - b.L[i]);
            CHECK(d > 1.0, "bend %s does nothing", names[k]);
            CHECK(b.finite(2.5f), "bend %s out of bounds", names[k]);
        }
    }

    // ---- 8. level match: Init and every program against bypass, the house way (tools/level_check in the handbook:
    //         BS.1770 K-weighted loudness of a plucked saw and of a saw pad, one instance, 2 s of silence before each) ---
    {
        const auto& progs = qkp::programs();
        int idx = 0;
        for (const auto& pd : progs)
        {
            Settings s = fromProgram(pd);
            const bool sc = s.trigger != 0;
            float db[2], pk = 0.0f;
            Engine e; e.prepare(FS); e.set(s);
            for (int pass = 0; pass < 2; ++pass)
            {
                const int n = 8 * N1;
                std::vector<float> x, L((size_t)n), R((size_t)n), z(B, 0.0f), o1(B), o2(B);
                houseSignal(n, pass == 1, x);
                for (int i = 0; i < 2 * N1; i += B) e.process(z.data(), z.data(), o1.data(), o2.data(), nullptr, B);
                for (int i = 0; i < n; i += B)
                {
                    e.process(x.data() + i, x.data() + i, L.data() + i, R.data() + i, sc ? x.data() + i : nullptr, std::min(B, n - i));
                }
                for (int i = 0; i < n; ++i) pk = std::max(pk, std::max(std::fabs(L[i]), std::fabs(R[i])));
                db[pass] = (float)(loudness(L, R, (size_t)N1) - loudness(x, x, (size_t)N1));
                bool fin = true; for (int i = 0; i < n; ++i) if (!std::isfinite(L[i]) || !std::isfinite(R[i])) fin = false;
                CHECK(fin, "%s: not finite", pd.name);
            }
            std::printf("  %-24s pluck %+5.1f dB  pad %+5.1f dB  peak %.2f%s\n", pd.name, db[0], db[1], pk, sc ? "  (sidechain: exempt)" : "");
            if (!sc)
            {
                if (idx == 0) CHECK(db[0] > -2.0f && db[0] < 2.5f && db[1] > -2.0f && db[1] < 2.5f, "Init level %+.1f / %+.1f dB", db[0], db[1]);
                CHECK(db[0] > -5.0f && db[0] < 4.0f && db[1] > -5.0f && db[1] < 4.0f, "%s level %+.1f / %+.1f dB", pd.name, db[0], db[1]);
                CHECK(pk < 0.95f, "%s peak %.2f", pd.name, pk);
            }
            ++idx;
        }
    }

    // ---- 9. stress: random parameters every block, every voice -------------------------------------------------------
    {
        uint32_t seed = 4242;
        auto rnd = [&]() { seed = seed * 1664525u + 1013904223u; return (float)(seed >> 8) / 16777216.0f; };
        Run r;
        const int N = 25 * N1;
        r.feed(N, drums(), [&](int) {
            Settings s;
            s.level = 127 * rnd(); s.mode = (int)(rnd() * 4) % 4; s.response = rnd() < 0.5f; s.range = rnd() < 0.5f;
            s.peak = 127 * rnd(); s.gain = 127 * rnd(); s.boost = rnd() < 0.5f; s.sweep = rnd() < 0.5f; s.engage = rnd() < 0.9f;
            s.voice = (int)(rnd() * 3) % 3; s.trigger = 0; s.mix = 127 * rnd(); s.bend = rnd() < 0.5f;
            s.bSqueal = 127 * rnd(); s.bLampLag = 127 * rnd(); s.bWobble = 127 * rnd(); s.bGobble = 127 * rnd(); s.bSag = 127 * rnd();
            s.bTalk = 127 * rnd(); s.bCaps = (int)(rnd() * 3) % 3;
            return s;
        });
        CHECK(r.finite(3.0f), "stress: not finite / out of bounds (peak %.2f)", r.peak());
        std::printf("stress 25 s random parameters every block: peak %.2f\n", r.peak());
    }

    // ---- 10. CPU (PC figure) ------------------------------------------------------------------------------------------
    {
        const char* vn[3] = { "Filter", "Vowel", "Formant" };
        for (int voice = 0; voice < 3; ++voice)
        {
            Settings s = base(); s.voice = voice;
            Engine e; e.prepare(FS); e.set(s);
            std::vector<float> in(B), o1(B), o2(B);
            auto f = drums();
            const int N = 20 * N1;
            const auto t0 = std::chrono::high_resolution_clock::now();
            for (int i = 0; i < N; i += B)
            {
                for (int k = 0; k < B; ++k) in[k] = f(i + k);
                e.process(in.data(), in.data(), o1.data(), o2.data(), nullptr, B);
            }
            const double sec = std::chrono::duration<double>(std::chrono::high_resolution_clock::now() - t0).count();
            std::printf("CPU %s: %.0fx real time on this PC (%.2f %% of a core)\n", vn[voice], 20.0 / sec, sec / 20.0 * 100.0);
        }
    }

    if (fails) { std::printf("%d FAILED\n", fails); return 1; }
    std::printf("all DSP tests passed\n");
    return 0;
}
