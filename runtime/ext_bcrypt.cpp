// _bcryptrt: the slow Blowfish of bcrypt, for pylib/bcrypt/_bcrypt.py.
#include "viper_ext.hpp"
#include <array>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
typedef uint32_t U; typedef std::vector<U> Words;
struct State { U p[18], s[4][256]; };
// Blowfish starts from the digits of pi: 1042 words after the point, found with Machin's formula in fixed point (the first word is the 3).
const State& start() {
    static const State state = [] {
        const size_t n = 1 + 1042 + 3; Words sum(n);
        auto divide = [n](Words& x, size_t from, U d) { uint64_t r = 0; for (size_t i = from; i < n; ++i) { r = r << 32 | x[i]; x[i] = (U)(r / d); r %= d; } };
        auto arctan = [&](U k, U times, bool minus) {                       // sum += times * arctan(1 / k)
            Words power(n), term; power[0] = times; divide(power, 0, k); size_t from = 0;
            for (U i = 1;; i += 2, minus = !minus) {
                while (from < n && !power[from]) ++from; if (from == n) return; term = power; divide(term, from, i); int64_t c = 0;
                for (size_t j = n; j-- > 0 && (j >= from || c);) { c += (int64_t)sum[j] + (minus ? -(int64_t)term[j] : (int64_t)term[j]); sum[j] = (U)c; c >>= 32; }
                divide(power, from, k * k); } };
        arctan(5, 16, false); arctan(239, 4, true); State r; std::memcpy(&r, &sum[1], sizeof r); return r; }();
    return state;
}
void encrypt(const State& t, U& l, U& r) {
    for (int i = 0; i < 16; i += 2) { l ^= t.p[i]; r ^= ((t.s[0][l >> 24] + t.s[1][l >> 16 & 255]) ^ t.s[2][l >> 8 & 255]) + t.s[3][l & 255]; r ^= t.p[i + 1]; l ^= ((t.s[0][r >> 24] + t.s[1][r >> 16 & 255]) ^ t.s[2][r >> 8 & 255]) + t.s[3][r & 255]; }
    U x = l ^ t.p[16]; l = r ^ t.p[17]; r = x;
}
struct Cyclic { const std::string& s; size_t i = 0; U next() { U r = 0; for (int k = 0; k < 4; ++k) { r = r << 8 | (unsigned char)s[i]; i = (i + 1) % s.size(); } return r; } };      // the bytes again and again
void expand(State& t, const std::string& key, const std::string* salt) {
    Cyclic k{key}; for (U& x : t.p) x ^= k.next(); U l = 0, r = 0; size_t n = sizeof t / 4; Cyclic c{salt ? *salt : key};
    for (size_t i = 0; i < n; i += 2) { if (salt) { l ^= c.next(); r ^= c.next(); } encrypt(t, l, r); if (i < 18) { t.p[i] = l; t.p[i + 1] = r; } else { (&t.s[0][0])[i - 18] = l; (&t.s[0][0])[i - 17] = r; } }
}
// The text encrypted 64 times under the key that `rounds` turns have made
std::string run(const std::string& key, const std::string& salt, uint64_t rounds, bool salt_first, const char* text, size_t size) {
    Unlocked u; State t = start(); expand(t, key, &salt); for (uint64_t i = 0; i < rounds; ++i) { expand(t, salt_first ? salt : key, nullptr); expand(t, salt_first ? key : salt, nullptr); }
    std::string s(text, size); Words w; Cyclic c{s}; for (size_t i = 0; i < size; i += 4) w.push_back(c.next()); for (int i = 0; i < 64; ++i) for (size_t j = 0; j < w.size(); j += 2) encrypt(t, w[j], w[j + 1]);
    for (size_t i = 0; i < size; ++i) s[i] = (char)(w[i / 4] >> (salt_first ? i % 4 * 8 : 24 - i % 4 * 8)); return s;
}
}
V mod_bcryptrt() {
    V m = new_module("_bcryptrt", {});
    def(m, "hash", FN { std::string key = data(a[0]) + '\0', salt = data(a[1]); int64_t cost = integer(a[2]); if (key.size() > 72) key.resize(72); return bytes(run(key, salt, 1ull << cost, false, "OrpheanBeholderScryDoubt", 24)); });
    def(m, "pbkdf", FN { return bytes(run(data(a[0]), data(a[1]), 64, true, "OxychromaticBlowfishSwatDynamite", 32)); });
    return m;
}
}
