// Random numbers of numpy: PCG64 seeded by SeedSequence, and MT19937 of the old interface.
// The state is an uint64 array: PCG64 = {0, state hi, lo, inc hi, lo, has32, next32}; MT19937 = {1, position, has gauss, gauss, key[624]}.
#include "nd_ziggurat.inc"
static double zd(const uint64_t* t, int i) { double d; std::memcpy(&d, t + i, 8); return d; }
struct Rng {
    uint64_t* s; bool old;
    Rng(const V& a) : s((uint64_t*)nd(a).data), old(s[0] == 1) {}
    uint32_t mt() {
        uint64_t* k = s + 4;
        if (s[1] == 624) { for (int i = 0; i < 624; ++i) { uint32_t y = (k[i] & 0x80000000u) | (k[(i + 1) % 624] & 0x7fffffffu); k[i] = (uint32_t)k[(i + 397) % 624] ^ (y >> 1) ^ (y & 1 ? 0x9908b0dfu : 0); } s[1] = 0; }
        uint32_t y = (uint32_t)k[s[1]++]; y ^= y >> 11; y ^= (y << 7) & 0x9d2c5680u; y ^= (y << 15) & 0xefc60000u; return y ^ (y >> 18);
    }
    static unsigned __int128 mult() { return ((unsigned __int128)2549297995355413924ULL << 64) | 4865540595714422341ULL; }
    void step() { unsigned __int128 v = ((unsigned __int128)s[1] << 64) | s[2], c = ((unsigned __int128)s[3] << 64) | s[4]; v = v * mult() + c; s[1] = (uint64_t)(v >> 64); s[2] = (uint64_t)v; }
    uint64_t u64() { if (old) { uint64_t h = mt(); return h << 32 | mt(); } step(); uint64_t x = s[1] ^ s[2]; int r = (int)(s[1] >> 58); return r ? x >> r | x << (64 - r) : x; }
    uint32_t u32() { if (old) return mt(); if (s[5]) { s[5] = 0; return (uint32_t)s[6]; } uint64_t v = u64(); s[5] = 1; s[6] = v >> 32; return (uint32_t)v; }
    double dbl() { if (old) { int32_t a = mt() >> 5, b = mt() >> 6; return (a * 67108864.0 + b) / 9007199254740992.0; } return (double)(u64() >> 11) * (1.0 / 9007199254740992.0); }
    float flt() { return (float)(u32() >> 8) * (1.0f / 16777216.0f); }
    // integers in [0, r]
    uint64_t masked(uint64_t r) { if (!r) return 0; uint64_t m = ~0ULL >> __builtin_clzll(r), v; if (r <= 0xffffffffULL) while ((v = u32() & m) > r) {} else while ((v = u64() & m) > r) {} return v; }
    uint32_t lemire32(uint32_t r) { uint32_t n = r + 1; uint64_t m = (uint64_t)u32() * n; uint32_t l = (uint32_t)m; if (l < n) { uint32_t t = (0xffffffffu - r) % n; while (l < t) { m = (uint64_t)u32() * n; l = (uint32_t)m; } } return (uint32_t)(m >> 32); }
    uint64_t bounded(uint64_t r) {
        if (!r) return 0; if (old) return r == ~0ULL ? u64() : masked(r);
        if (r == 0xffffffffULL) return u32(); if (r < 0xffffffffULL) return lemire32((uint32_t)r); if (r == ~0ULL) return u64();
        uint64_t n = r + 1; unsigned __int128 m = (unsigned __int128)u64() * n; uint64_t l = (uint64_t)m;
        if (l < n) { uint64_t t = (~0ULL - r) % n; while (l < t) { m = (unsigned __int128)u64() * n; l = (uint64_t)m; } }
        return (uint64_t)(m >> 64);
    }
    double gauss_old() {
        if (s[2]) { double g; std::memcpy(&g, s + 3, 8); s[2] = 0; s[3] = 0; return g; }
        double x, y, r; do { x = 2.0 * dbl() - 1.0; y = 2.0 * dbl() - 1.0; r = x * x + y * y; } while (r >= 1.0 || r == 0.0);
        double f = std::sqrt(-2.0 * std::log(r) / r), g = f * x; std::memcpy(s + 3, &g, 8); s[2] = 1; return f * y;
    }
    double gauss() {
        if (old) return gauss_old();
        const double nr = 3.6541528853610087963519472518, inv = 0.27366123732975827203338247596;
        for (;;) {
            uint64_t r = u64(); int i = r & 0xff; r >>= 8; bool neg = r & 1; uint64_t a = (r >> 1) & 0x000fffffffffffffULL; double x = a * zd(zig_wi, i); if (neg) x = -x;
            if (a < zig_ki[i]) return x;
            if (!i) { for (;;) { double p = -inv * std::log1p(-dbl()), q = -std::log1p(-dbl()); if (q + q > p * p) return (a >> 8) & 1 ? -(nr + p) : nr + p; } }
            else if ((zd(zig_fi, i - 1) - zd(zig_fi, i)) * dbl() + zd(zig_fi, i) < std::exp(-0.5 * x * x)) return x;
        }
    }
    double expo() {
        if (old) return -std::log(1.0 - dbl());
        for (;;) { uint64_t r = u64() >> 3; int i = r & 0xff; r >>= 8; double x = r * zd(zig_we, i); if (r < zig_ke[i]) return x; if (!i) return 7.69711747013104972 - std::log1p(-dbl()); if ((zd(zig_fe, i - 1) - zd(zig_fe, i)) * dbl() + zd(zig_fe, i) < std::exp(-x)) return x; }
    }
    double gamma(double k) {
        if (k == 1.0) return expo(); if (k == 0.0) return 0.0;
        if (k < 1.0) for (;;) { double u = dbl(), v = expo(); if (u <= 1.0 - k) { double x = std::pow(u, 1. / k); if (x <= v) return x; } else { double y = -std::log((1 - u) / k), x = std::pow(1.0 - k + k * y, 1. / k); if (x <= v + y) return x; } }
        double b = k - 1. / 3., c = 1. / std::sqrt(9 * b);
        for (;;) { double x, v; do { x = gauss(); v = 1.0 + c * x; } while (v <= 0.0); v = v * v * v; double u = dbl(); if (u < 1.0 - 0.0331 * (x * x) * (x * x)) return b * v; if (std::log(u) < 0.5 * x * x + b * (1. - v + std::log(v))) return b * v; }
    }
    double beta(double a, double b) {
        if (a <= 1.0 && b <= 1.0) for (;;) {
            double u = dbl(), v = dbl(), x = std::pow(u, 1.0 / a), y = std::pow(v, 1.0 / b), q = x + y;
            if (q <= 1.0 && u + v > 0.0) { if (q > 0) return x / q; double lx = std::log(u) / a, ly = std::log(v) / b, lm = std::max(lx, ly); lx -= lm; ly -= lm; return std::exp(lx - std::log(std::exp(lx) + std::exp(ly))); }
        }
        double x = gamma(a), y = gamma(b); return x / (x + y);
    }
    static double loggam(double x) {
        static const double a[10] = {8.333333333333333e-02, -2.777777777777778e-03, 7.936507936507937e-04, -5.952380952380952e-04, 8.417508417508418e-04, -1.917526917526918e-03, 6.410256410256410e-03, -2.955065359477124e-02, 1.796443723688307e-01, -1.39243221690590e+00};
        if (x == 1.0 || x == 2.0) return 0.0; int64_t n = x < 7.0 ? (int64_t)(7 - x) : 0; double y = x + n, z = 1.0 / y / y, g = a[9]; for (int k = 8; k >= 0; --k) g = g * z + a[k];
        double r = g / y + 0.5 * 1.8378770664093453 + (y - 0.5) * std::log(y) - y; if (x < 7.0) for (int64_t k = 1; k <= n; ++k) { r -= std::log(y - 1.0); y -= 1.0; } return r;
    }
    int64_t poisson(double lam) {
        if (lam == 0) return 0;
        if (lam < 10) { double e = std::exp(-lam), p = 1.0; int64_t n = 0; for (;;) { p *= dbl(); if (p > e) ++n; else return n; } }
        double sl = std::sqrt(lam), ll = std::log(lam), b = 0.931 + 2.53 * sl, a = -0.059 + 0.02483 * b, ia = 1.1239 + 1.1328 / (b - 3.4), vr = 0.9277 - 3.6224 / (b - 2);
        for (;;) { double u = dbl() - 0.5, v = dbl(), us = 0.5 - std::fabs(u); int64_t k = (int64_t)std::floor((2 * a / us + b) * u + lam + 0.43); if (us >= 0.07 && v <= vr) return k; if (k < 0 || (us < 0.013 && v > us)) continue; if (std::log(v) + std::log(ia) - std::log(a / (us * us) + b) <= -lam + k * ll - loggam(k + 1)) return k; }
    }
    int64_t binom(int64_t n, double p) {
        if (n == 0 || p == 0.0) return 0; if (p > 0.5) return n - binom_low(n, 1.0 - p); return binom_low(n, p);
    }
    int64_t binom_low(int64_t n, double p) {
        double q = 1.0 - p;
        if (p * n <= 30.0) {
            double qn = std::exp(n * std::log(q)), np = n * p; int64_t top = (int64_t)std::min((double)n, np + 10.0 * std::sqrt(np * q + 1)), x = 0; double px = qn, u = dbl();
            while (u > px) { ++x; if (x > top) { x = 0; px = qn; u = dbl(); } else { u -= px; px = ((n - x + 1) * p * px) / (x * q); } } return x;
        }
        double r = p, fm = n * r + r; int64_t m = (int64_t)std::floor(fm); double p1 = std::floor(2.195 * std::sqrt(n * r * q) - 4.6 * q) + 0.5, xm = m + 0.5, xl = xm - p1, xr = xm + p1, c = 0.134 + 20.5 / (15.3 + m);
        double a = (fm - xl) / (fm - xl * r), ll = a * (1.0 + a / 2.0); a = (xr - fm) / (xr * q); double lr = a * (1.0 + a / 2.0), p2 = p1 * (1.0 + 2.0 * c), p3 = p2 + c / ll, p4 = p3 + c / lr;
        for (;;) {
            double nrq = n * r * q, u = dbl() * p4, v = dbl(); int64_t y;
            if (u <= p1) return (int64_t)std::floor(xm - p1 * v + u);
            if (u <= p2) { double x = xl + (u - p1) / c; v = v * c + 1.0 - std::fabs(m - x + 0.5) / p1; if (v > 1.0) continue; y = (int64_t)std::floor(x); }
            else if (u <= p3) { y = (int64_t)std::floor(xl + std::log(v) / ll); if (y < 0 || v == 0.0) continue; v = v * (u - p2) * ll; }
            else { y = (int64_t)std::floor(xr - std::log(v) / lr); if (y > n || v == 0.0) continue; v = v * (u - p3) * lr; }
            int64_t k = std::llabs(y - m);
            if (!(k > 20 && k < nrq / 2.0 - 1)) { double z = r / q, w = z * (n + 1), f = 1.0; if (m < y) for (int64_t i = m + 1; i <= y; ++i) f *= (w / i - z); else if (m > y) for (int64_t i = y + 1; i <= m; ++i) f /= (w / i - z); if (v > f) continue; return y; }
            double rho = (k / nrq) * ((k * (k / 3.0 + 0.625) + 0.16666666666666666) / nrq + 0.5), t = -(double)k * k / (2 * nrq), A = std::log(v); if (A < t - rho) return y; if (A > t + rho) continue;
            double x1 = y + 1, f1 = m + 1, z = n + 1 - m, w = n - y + 1, x2 = x1 * x1, f2 = f1 * f1, z2 = z * z, w2 = w * w; auto g = [](double s2, double s) { return (13680. - (462. - (132. - (99. - 140. / s2) / s2) / s2) / s2) / s / 166320.; };
            if (A > xm * std::log(f1 / x1) + (n - m + 0.5) * std::log(z / w) + (y - m) * std::log(w * r / (x1 * q)) + g(f2, f1) + g(z2, z) + g(x2, x1) + g(w2, w)) continue; return y;
        }
    }
    int64_t geometric(double p) {
        if (p >= 0.333333333333333333333333) { int64_t x = 1; double s = p, pr = p, q = 1.0 - p, u = dbl(); while (u > s) { pr *= q; s += pr; ++x; } return x; }
        if (old) return (int64_t)std::ceil(std::log(1.0 - dbl()) / std::log(1.0 - p));
        double z = std::ceil(-expo() / std::log1p(-p)); return z >= 9.223372036854776e18 ? INT64_MAX : (int64_t)z;
    }
    double laplace() { double u; do u = dbl(); while (u <= 0); return u >= 0.5 ? -std::log(2.0 - u - u) : std::log(u + u); }
    double gumbel() { double u; do u = 1.0 - dbl(); while (u >= 1.0); return -std::log(-std::log(u)); }
    double logistic() { double u; do u = dbl(); while (u <= 0); return std::log(u / (1.0 - u)); }
    double draw(int kind, double a, double b) {
        switch (kind) {
        case 0: return dbl(); case 1: return a + b * gauss(); case 2: return a + b * dbl(); case 3: return a * expo(); case 4: return b * gamma(a); case 5: return beta(a, b);
        case 6: return 2.0 * gamma(a / 2.0); case 7: return std::exp(a + b * gauss()); case 8: return a + b * laplace(); case 9: return a == 0.0 ? 0.0 : std::pow(expo(), 1. / a);
        case 10: return a + b * logistic(); case 11: { double n = gauss(), g = gamma(a / 2); return std::sqrt(a / 2) * n / std::sqrt(g); } case 12: return a + b * gumbel();
        case 13: return old ? std::exp(expo() / a) - 1 : std::expm1(expo() / a); case 14: return old ? a * std::sqrt(-2.0 * std::log(1.0 - dbl())) : a * std::sqrt(2.0 * expo());
        case 15: return std::pow(old ? 1.0 - std::exp(-expo()) : -std::expm1(-expo()), 1. / a); case 16: { double n = gauss(); return n / gauss(); }
        case 20: return (double)poisson(a); case 21: return (double)binom((int64_t)a, b); case 22: return (double)geometric(a);
        }
        raise(E_NotImplementedError, "unknown distribution");
    }
};
static void rng_functions(const V& m) {
    // seed_words(entropy words, spawn key words, count): 32 bit words of numpy's SeedSequence
    def(m, "seed_words", FN {
        std::vector<uint32_t> e; for (auto& x : to_vec(a[0])) e.push_back((uint32_t)integer(x)); auto key = to_vec(a[1]); if (!key.empty()) { while (e.size() < 4) e.push_back(0); for (auto& x : key) e.push_back((uint32_t)integer(x)); }
        uint32_t h = 0x43b0d7e5u, pool[4]; auto mixin = [&](uint32_t v) { v ^= h; h *= 0x931e8875u; v *= h; return v ^ (v >> 16); }; auto mix = [](uint32_t x, uint32_t y) { uint32_t r = 0xca01f9ddu * x - 0x4973f715u * y; return r ^ (r >> 16); };
        for (size_t i = 0; i < 4; ++i) pool[i] = mixin(i < e.size() ? e[i] : 0); for (int s = 0; s < 4; ++s) for (int d = 0; d < 4; ++d) if (s != d) pool[d] = mix(pool[d], mixin(pool[s])); for (size_t s = 4; s < e.size(); ++s) for (int d = 0; d < 4; ++d) pool[d] = mix(pool[d], mixin(e[s]));
        std::vector<V> out; h = 0x8b51f9ddu; for (int64_t i = 0, n = integer(a[2]); i < n; ++i) { uint32_t v = pool[i % 4] ^ h; h *= 0x58f38dedu; v *= h; out.push_back(V::Int(v ^ (v >> 16))); } return list(out); });
    def(m, "pcg64", FN { uint64_t w[4]; auto v = to_vec(a[0]); for (int i = 0; i < 4; ++i) w[i] = (uint64_t)integer(v[2 * i]) | (uint64_t)integer(v[2 * i + 1]) << 32; V r = make({7}, U8); uint64_t* s = (uint64_t*)nd(r).data; unsigned __int128 q = ((unsigned __int128)w[2] << 64) | w[3], st = ((unsigned __int128)w[0] << 64) | w[1]; q = q << 1 | 1; s[3] = (uint64_t)(q >> 64); s[4] = (uint64_t)q; Rng g(r); g.step(); unsigned __int128 c = ((unsigned __int128)s[1] << 64 | s[2]) + st; s[1] = (uint64_t)(c >> 64); s[2] = (uint64_t)c; g.step(); return r; });
    def(m, "mt19937", FN {
        V r = make({628}, U8); uint64_t* s = (uint64_t*)nd(r).data; s[0] = 1; s[1] = 624; uint64_t* k = s + 4; auto init = [&](uint32_t v) { for (int i = 0; i < 624; ++i) { k[i] = v; v = 1812433253u * (v ^ (v >> 30)) + i + 1; } };
        if (a[0].t == INT) { init((uint32_t)a[0].i); return r; }
        auto e = to_vec(a[0]); init(19650218u); int i = 1; size_t j = 0; for (size_t n = std::max<size_t>(624, e.size()); n; --n) { k[i] = (uint32_t)((k[i] ^ ((uint32_t)(k[i - 1] ^ (k[i - 1] >> 30)) * 1664525u)) + (uint32_t)integer(e[j]) + j); if (++i >= 624) { k[0] = k[623]; i = 1; } if (++j >= e.size()) j = 0; }
        for (int n = 623; n; --n) { k[i] = (uint32_t)((k[i] ^ ((uint32_t)(k[i - 1] ^ (k[i - 1] >> 30)) * 1566083941u)) - i); if (++i >= 624) { k[0] = k[623]; i = 1; } } k[0] = 0x80000000u; return r; });
    // rng_draw(state, kind, a, b, shape): a and b are arrays of doubles that stretch to shape
    def(m, "rng_draw", FN { Rng g(a[0]); int kind = (int)integer(a[1]); V x = convert(arr(a[2]), F8), y = convert(arr(a[3]), F8); Dims s = dims_of(a[4]); V r = make(s, kind >= 20 ? I8 : F8); Nd& o = nd(r); int64_t at = 0; char* d = o.data;
        walk(s, {nd(x).data, nd(y).data}, {stretch(nd(x), s), stretch(nd(y), s)}, [&](char** p, const int64_t* q, int64_t n) { for (int64_t i = 0; i < n; ++i, ++at) { double v = g.draw(kind, *(double*)(p[0] + i * q[0]), *(double*)(p[1] + i * q[1])); if (kind >= 20) ((int64_t*)d)[at] = (int64_t)v; else ((double*)d)[at] = v; } }); return r; });
    def(m, "rng_float32", FN { Rng g(a[0]); V r = make(dims_of(a[1]), F4); for (int64_t i = 0, n = nd(r).size(); i < n; ++i) ((float*)nd(r).data)[i] = g.flt(); return r; });
    // rng_integers(state, low, range, shape, code): low is int64 bits, range = high - low included
    def(m, "rng_integers", FN { Rng g(a[0]); V x = convert(arr(a[1]), I8), y = convert(arr(a[2]), U8); Dims s = dims_of(a[3]); int t = (int)integer(a[4]); V r = make(s, t); Nd& o = nd(r); int64_t at = 0; int z = o.isz; uint32_t buf = 0; int left = 0;
        auto part = [&](int bits) { if (!left) { buf = g.u32(); left = 32 / bits; } else buf >>= bits; --left; return buf & ((1u << bits) - 1); };
        walk(s, {nd(x).data, nd(y).data}, {stretch(nd(x), s), stretch(nd(y), s)}, [&](char** p, const int64_t* q, int64_t n) { for (int64_t i = 0; i < n; ++i, ++at) {
            int64_t lo = *(int64_t*)(p[0] + i * q[0]); uint64_t e = *(uint64_t*)(p[1] + i * q[1]), v;
            if (t == B1) v = !e ? 0 : part(1) & 1;
            else if (z <= 2) { int bits = 8 * z; uint32_t top = (1u << bits) - 1; if (!e) v = 0; else if (e == top) v = part(bits); else if (g.old) { uint32_t mask = ~0u >> __builtin_clz((uint32_t)e); while ((v = part(bits) & mask) > e) {} } else { uint32_t k = (uint32_t)e + 1, w = part(bits) * k, l = w & top; if (l < k) { uint32_t h = (top - (uint32_t)e) % k; while (l < h) { w = part(bits) * k; l = w & top; } } v = w >> bits; } }
            else v = g.bounded(e);
            v += (uint64_t)lo; std::memcpy(o.data + at * z, &v, z); } }); return r; });
    // rng_shuffle(state, n, first): the swaps of a shuffle, as a permutation of range(n); masked chooses the way of drawing
    def(m, "rng_shuffle", FN { Rng g(a[0]); int64_t n = integer(a[1]), f = integer(a[2]); bool mk = truth(a[3]); V r = a.n > 4 && !a[4].none() ? a[4] : V(); if (!r.set()) { r = make({n}, I8); for (int64_t i = 0; i < n; ++i) ((int64_t*)nd(r).data)[i] = i; } int64_t* d = (int64_t*)nd(r).data; for (int64_t i = n - 1; i >= f; --i) std::swap(d[i], d[mk ? g.masked(i) : g.bounded(i)]); return r; });
    def(m, "rng_floyd", FN { Rng g(a[0]); int64_t n = integer(a[1]), k = integer(a[2]); V r = make({k}, I8); std::unordered_set<int64_t> seen; for (int64_t j = n - k; j < n; ++j) { int64_t v = (int64_t)g.bounded(j); if (!seen.insert(v).second) { v = j; seen.insert(j); } ((int64_t*)nd(r).data)[j - n + k] = v; } return r; });
    def(m, "rng_bytes", FN { Rng g(a[0]); int64_t n = integer(a[1]); std::string s; while ((int64_t)s.size() < n) { uint32_t v = g.u32(); s.append((char*)&v, 4); } s.resize(n); return bytes(s); });
}
