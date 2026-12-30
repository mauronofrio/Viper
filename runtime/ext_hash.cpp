// _hash: the engines of pylib/hashlib.py. Every hash takes its data piece by piece.
#pragma GCC optimize("O3", "unroll-loops")
#include "viper_ext.hpp"
#include <array>
#include <memory>
#if defined(__x86_64__)
#include <immintrin.h>
#endif
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
// The fractional bits of the cube and square roots of the first primes.
const uint64_t K[80] = {
    0x428a2f98d728ae22, 0x7137449123ef65cd, 0xb5c0fbcfec4d3b2f, 0xe9b5dba58189dbbc,
    0x3956c25bf348b538, 0x59f111f1b605d019, 0x923f82a4af194f9b, 0xab1c5ed5da6d8118,
    0xd807aa98a3030242, 0x12835b0145706fbe, 0x243185be4ee4b28c, 0x550c7dc3d5ffb4e2,
    0x72be5d74f27b896f, 0x80deb1fe3b1696b1, 0x9bdc06a725c71235, 0xc19bf174cf692694,
    0xe49b69c19ef14ad2, 0xefbe4786384f25e3, 0x0fc19dc68b8cd5b5, 0x240ca1cc77ac9c65,
    0x2de92c6f592b0275, 0x4a7484aa6ea6e483, 0x5cb0a9dcbd41fbd4, 0x76f988da831153b5,
    0x983e5152ee66dfab, 0xa831c66d2db43210, 0xb00327c898fb213f, 0xbf597fc7beef0ee4,
    0xc6e00bf33da88fc2, 0xd5a79147930aa725, 0x06ca6351e003826f, 0x142929670a0e6e70,
    0x27b70a8546d22ffc, 0x2e1b21385c26c926, 0x4d2c6dfc5ac42aed, 0x53380d139d95b3df,
    0x650a73548baf63de, 0x766a0abb3c77b2a8, 0x81c2c92e47edaee6, 0x92722c851482353b,
    0xa2bfe8a14cf10364, 0xa81a664bbc423001, 0xc24b8b70d0f89791, 0xc76c51a30654be30,
    0xd192e819d6ef5218, 0xd69906245565a910, 0xf40e35855771202a, 0x106aa07032bbd1b8,
    0x19a4c116b8d2d0c8, 0x1e376c085141ab53, 0x2748774cdf8eeb99, 0x34b0bcb5e19b48a8,
    0x391c0cb3c5c95a63, 0x4ed8aa4ae3418acb, 0x5b9cca4f7763e373, 0x682e6ff3d6b2b8a3,
    0x748f82ee5defb2fc, 0x78a5636f43172f60, 0x84c87814a1f0ab72, 0x8cc702081a6439ec,
    0x90befffa23631e28, 0xa4506cebde82bde9, 0xbef9a3f7b2c67915, 0xc67178f2e372532b,
    0xca273eceea26619c, 0xd186b8c721c0c207, 0xeada7dd6cde0eb1e, 0xf57d4f7fee6ed178,
    0x06f067aa72176fba, 0x0a637dc5a2c898a6, 0x113f9804bef90dae, 0x1b710b35131c471b,
    0x28db77f523047d84, 0x32caab7b40c72493, 0x3c9ebe0a15c9bebc, 0x431d67c49c100d4c,
    0x4cc5d4becb3e42b6, 0x597f299cfc657e2a, 0x5fcb6fab3ad6faec, 0x6c44198c4a475817};
const uint64_t ROOT[8] = {
    0x6a09e667f3bcc908, 0xbb67ae8584caa73b, 0x3c6ef372fe94f82b, 0xa54ff53a5f1d36f1,
    0x510e527fade682d1, 0x9b05688c2b3e6c1f, 0x1f83d9abfb41bd6b, 0x5be0cd19137e2179};
const uint64_t ROOT2[8] = {
    0xcbbb9d5dc1059ed8, 0x629a292a367cd507, 0x9159015a3070dd17, 0x152fecd8f70e5939,
    0x67332667ffc00b31, 0x8eb44a8768581511, 0xdb0c2e0d64f98fa7, 0x47b5481dbefa4fa4};
const uint32_t SINES[64] = {
    0xd76aa478, 0xe8c7b756, 0x242070db, 0xc1bdceee, 0xf57c0faf, 0x4787c62a, 0xa8304613, 0xfd469501,
    0x698098d8, 0x8b44f7af, 0xffff5bb1, 0x895cd7be, 0x6b901122, 0xfd987193, 0xa679438e, 0x49b40821,
    0xf61e2562, 0xc040b340, 0x265e5a51, 0xe9b6c7aa, 0xd62f105d, 0x02441453, 0xd8a1e681, 0xe7d3fbc8,
    0x21e1cde6, 0xc33707d6, 0xf4d50d87, 0x455a14ed, 0xa9e3e905, 0xfcefa3f8, 0x676f02d9, 0x8d2a4c8a,
    0xfffa3942, 0x8771f681, 0x6d9d6122, 0xfde5380c, 0xa4beea44, 0x4bdecfa9, 0xf6bb4b60, 0xbebfbc70,
    0x289b7ec6, 0xeaa127fa, 0xd4ef3085, 0x04881d05, 0xd9d4d039, 0xe6db99e5, 0x1fa27cf8, 0xc4ac5665,
    0xf4292244, 0x432aff97, 0xab9423a7, 0xfc93a039, 0x655b59c3, 0x8f0ccc92, 0xffeff47d, 0x85845dd1,
    0x6fa87e4f, 0xfe2ce6e0, 0xa3014314, 0x4e0811a1, 0xf7537e82, 0xbd3af235, 0x2ad7d2bb, 0xeb86d391};
template <class T> T rol(T x, int k) { return x << k | x >> (sizeof(T) * 8 - k); }
template <class T> T ror(T x, int k) { return x >> k | x << (sizeof(T) * 8 - k); }
template <class T> T big(const uint8_t* p) { T x = 0; for (size_t i = 0; i < sizeof(T); ++i) x = x << 8 | p[i]; return x; }
template <class T> void put(std::string& o, T x, bool be) { for (size_t i = 0; i < sizeof(T); ++i) o += (char)(x >> (8 * (be ? sizeof(T) - 1 - i : i))); }

struct Guard { std::mutex m; Guard() {} Guard(const Guard&) {} Guard& operator=(const Guard&) { return *this; } };       // a copy has its own
struct Hash {
    Guard guard;
    size_t block, size; uint8_t buf[200]; size_t have = 0; uint64_t total = 0;
    Hash(size_t b, size_t s) : block(b), size(s) {}
    virtual ~Hash() {}
    virtual void eat(const uint8_t* p, size_t blocks) = 0;
    virtual std::string end(size_t n) = 0;             // on a copy: the hash itself can go on
    virtual Hash* copy() const = 0;
    virtual bool lazy() const { return false; }        // keeps the last full block, whose handling differs
    void update(const char* s, size_t n) {
        auto p = (const uint8_t*)s; total += n; size_t keep = lazy() ? 1 : 0;
        if (have) { size_t k = std::min(n, block - have); std::memcpy(buf + have, p, k); have += k; p += k; n -= k; if (have < block || n < keep) return; eat(buf, 1); have = 0; }
        if (n >= block + keep) { size_t k = (n - keep) / block; eat(p, k); p += k * block; n -= k * block; }
        if (n) { std::memcpy(buf, p, n); have = n; }
    }
    void pad(size_t lenbytes, bool be) {               // 1 bit, zeros, length in bits
        uint64_t bits = total * 8; uint8_t t[512] = {0x80}; size_t n = have < block - lenbytes ? block - lenbytes - have : 2 * block - lenbytes - have; for (size_t i = 0; i < 8; ++i) t[n + (be ? lenbytes - 1 - i : i)] = (uint8_t)(bits >> (8 * i)); update((char*)t, n + lenbytes);
    }
};
struct Md5 : Hash {
    uint32_t h[4] = {0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476}; Md5() : Hash(64, 16) {}
    void eat(const uint8_t* p, size_t k) override {
        static const int R[] = {7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21};
        for (; k; --k, p += 64) {
            uint32_t w[16], a = h[0], b = h[1], c = h[2], d = h[3]; std::memcpy(w, p, 64);
            for (int i = 0; i < 64; ++i) { uint32_t f; int g; if (i < 16) { f = d ^ (b & (c ^ d)); g = i; } else if (i < 32) { f = c ^ (d & (b ^ c)); g = (5 * i + 1) & 15; } else if (i < 48) { f = b ^ c ^ d; g = (3 * i + 5) & 15; } else { f = c ^ (b | ~d); g = (7 * i) & 15; } f += a + SINES[i] + w[g]; a = d; d = c; c = b; b += rol(f, R[i / 16 * 4 + i % 4]); }
            h[0] += a; h[1] += b; h[2] += c; h[3] += d;
        }
    }
    std::string end(size_t) override { pad(8, false); std::string o; for (auto x : h) put(o, x, false); return o; }
    Hash* copy() const override { return new Md5(*this); }
};
struct Sha1 : Hash {
    uint32_t h[5] = {0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476, 0xc3d2e1f0}; Sha1() : Hash(64, 20) {}
    void eat(const uint8_t* p, size_t k) override {
        for (; k; --k, p += 64) {
            uint32_t w[80], a = h[0], b = h[1], c = h[2], d = h[3], e = h[4]; for (int i = 0; i < 80; ++i) w[i] = i < 16 ? big<uint32_t>(p + 4 * i) : rol(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
            auto step = [&](uint32_t f, uint32_t c0, int i) { uint32_t t = rol(a, 5) + f + e + c0 + w[i]; e = d; d = c; c = rol(b, 30); b = a; a = t; };
            for (int i = 0; i < 20; ++i) step(d ^ (b & (c ^ d)), 0x5a827999, i); for (int i = 20; i < 40; ++i) step(b ^ c ^ d, 0x6ed9eba1, i); for (int i = 40; i < 60; ++i) step((b & c) | (d & (b | c)), 0x8f1bbcdc, i); for (int i = 60; i < 80; ++i) step(b ^ c ^ d, 0xca62c1d6, i);
            h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e;
        }
    }
    std::string end(size_t) override { pad(8, true); std::string o; for (auto x : h) put(o, x, true); return o; }
    Hash* copy() const override { return new Sha1(*this); }
};
#if defined(__x86_64__)
__attribute__((target("sha,sse4.1,ssse3"))) void sha256_ni(uint32_t* h, const uint8_t* p, size_t n, const uint32_t* k) {
    const __m128i order = _mm_set_epi64x(0x0c0d0e0f08090a0bll, 0x0405060700010203ll);
    __m128i t = _mm_shuffle_epi32(_mm_loadu_si128((const __m128i*)h), 0xB1), s1 = _mm_shuffle_epi32(_mm_loadu_si128((const __m128i*)(h + 4)), 0x1B), s0 = _mm_alignr_epi8(t, s1, 8); s1 = _mm_blend_epi16(s1, t, 0xF0);
    for (; n; --n, p += 64) {
        __m128i a = s0, b = s1, m[4]; for (int i = 0; i < 4; ++i) m[i] = _mm_shuffle_epi8(_mm_loadu_si128((const __m128i*)(p + 16 * i)), order);
        for (int i = 0; i < 16; ++i) {
            __m128i w = m[i & 3];
            if (i >= 4) { w = _mm_add_epi32(_mm_sha256msg1_epu32(m[i & 3], m[(i + 1) & 3]), _mm_alignr_epi8(m[(i + 3) & 3], m[(i + 2) & 3], 4)); w = _mm_sha256msg2_epu32(w, m[(i + 3) & 3]); m[i & 3] = w; }
            __m128i x = _mm_add_epi32(w, _mm_loadu_si128((const __m128i*)(k + 4 * i))); s1 = _mm_sha256rnds2_epu32(s1, s0, x); s0 = _mm_sha256rnds2_epu32(s0, s1, _mm_shuffle_epi32(x, 0x0E));
        }
        s0 = _mm_add_epi32(s0, a); s1 = _mm_add_epi32(s1, b);
    }
    t = _mm_shuffle_epi32(s0, 0x1B); s1 = _mm_shuffle_epi32(s1, 0xB1); _mm_storeu_si128((__m128i*)h, _mm_blend_epi16(t, s1, 0xF0)); _mm_storeu_si128((__m128i*)(h + 4), _mm_alignr_epi8(s1, t, 8));
}
#endif
template <class T> struct Sha2 : Hash {
    static constexpr bool wide = sizeof(T) == 8; static constexpr int N = wide ? 80 : 64; T h[8];
    explicit Sha2(size_t s) : Hash(wide ? 128 : 64, s) { for (int i = 0; i < 8; ++i) h[i] = (T)(s == 64 ? ROOT[i] : s == 32 ? ROOT[i] >> 32 : ROOT2[i]); }
    static const T* keys() { static const auto t = [] { std::array<T, N> r; for (int i = 0; i < N; ++i) r[i] = (T)(wide ? K[i] : K[i] >> 32); return r; }(); return t.data(); }
    void eat(const uint8_t* p, size_t n) override {
        const T* k = keys();
#if defined(__x86_64__)
        if constexpr (!wide) { static const bool ni = __builtin_cpu_supports("sha") && __builtin_cpu_supports("sse4.1"); if (ni) { sha256_ni(h, p, n, k); return; } }
#endif
        auto s = [](T x, int a, int b, int c, bool shift) { return ror(x, a) ^ ror(x, b) ^ (shift ? x >> c : ror(x, c)); };
        for (; n; --n, p += block) {
            T w[N], v[8]; std::memcpy(v, h, sizeof v); for (int i = 0; i < 16; ++i) w[i] = big<T>(p + sizeof(T) * i);
            for (int i = 16; i < N; ++i) w[i] = w[i - 16] + w[i - 7] + (wide ? s(w[i - 15], 1, 8, 7, true) + s(w[i - 2], 19, 61, 6, true) : s(w[i - 15], 7, 18, 3, true) + s(w[i - 2], 17, 19, 10, true));
            for (int i = 0; i < N; ++i) { T x = v[7] + (wide ? s(v[4], 14, 18, 41, false) : s(v[4], 6, 11, 25, false)) + (v[6] ^ (v[4] & (v[5] ^ v[6]))) + k[i] + w[i], y = (wide ? s(v[0], 28, 34, 39, false) : s(v[0], 2, 13, 22, false)) + ((v[0] & v[1]) | (v[2] & (v[0] | v[1]))); v[7] = v[6]; v[6] = v[5]; v[5] = v[4]; v[4] = v[3] + x; v[3] = v[2]; v[2] = v[1]; v[1] = v[0]; v[0] = x + y; }
            for (int i = 0; i < 8; ++i) h[i] += v[i];
        }
    }
    std::string end(size_t) override { pad(wide ? 16 : 8, true); std::string o; for (auto x : h) put(o, x, true); o.resize(size); return o; }
    Hash* copy() const override { return new Sha2(*this); }
};
struct Sha3 : Hash {
    uint64_t s[25] = {}; uint8_t mark;
    Sha3(size_t rate, size_t n, uint8_t m) : Hash(rate, n), mark(m) {}
    void mix() {
        static const uint64_t RC[24] = {1, 0x8082, 0x800000000000808a, 0x8000000080008000, 0x808b, 0x80000001, 0x8000000080008081, 0x8000000000008009, 0x8a, 0x88, 0x80008009, 0x8000000a, 0x8000808b, 0x800000000000008b, 0x8000000000008089, 0x8000000000008003, 0x8000000000008002, 0x8000000000000080, 0x800a, 0x800000008000000a, 0x8000000080008081, 0x8000000000008080, 0x80000001, 0x8000000080008008};
        static const int R[24] = {1, 3, 6, 10, 15, 21, 28, 36, 45, 55, 2, 14, 27, 41, 56, 8, 25, 43, 62, 18, 39, 61, 20, 44}, L[24] = {10, 7, 11, 17, 18, 3, 5, 16, 8, 21, 24, 4, 15, 23, 19, 13, 12, 2, 20, 14, 22, 9, 6, 1};
        for (uint64_t rc : RC) {
            uint64_t c[5]; for (int i = 0; i < 5; ++i) c[i] = s[i] ^ s[i + 5] ^ s[i + 10] ^ s[i + 15] ^ s[i + 20]; for (int i = 0; i < 5; ++i) { uint64_t t = c[(i + 4) % 5] ^ rol(c[(i + 1) % 5], 1); for (int j = 0; j < 25; j += 5) s[j + i] ^= t; }
            uint64_t t = s[1]; for (int i = 0; i < 24; ++i) { uint64_t x = s[L[i]]; s[L[i]] = rol(t, R[i]); t = x; }
            for (int j = 0; j < 25; j += 5) { for (int i = 0; i < 5; ++i) c[i] = s[j + i]; for (int i = 0; i < 5; ++i) s[j + i] ^= ~c[(i + 1) % 5] & c[(i + 2) % 5]; } s[0] ^= rc;
        }
    }
    void eat(const uint8_t* p, size_t n) override { for (; n; --n, p += block) { for (size_t i = 0; i < block / 8; ++i) { uint64_t x; std::memcpy(&x, p + 8 * i, 8); s[i] ^= x; } mix(); } }
    std::string end(size_t n) override { std::memset(buf + have, 0, block - have); buf[have] = mark; buf[block - 1] |= 0x80; eat(buf, 1); std::string o; o.reserve(n); for (;;) { size_t k = std::min(block, n - o.size()); o.append((const char*)s, k); if (o.size() == n) return o; mix(); } }
    Hash* copy() const override { return new Sha3(*this); }
};
const uint8_t SIGMA[10][16] = {{0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15}, {14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3}, {11, 8, 12, 0, 5, 2, 15, 13, 10, 14, 3, 6, 7, 1, 9, 4}, {7, 9, 3, 1, 13, 12, 11, 14, 2, 6, 5, 10, 4, 0, 15, 8}, {9, 0, 5, 7, 2, 4, 10, 15, 14, 1, 11, 12, 6, 8, 3, 13},
    {2, 12, 6, 10, 0, 11, 8, 3, 4, 13, 7, 5, 15, 14, 1, 9}, {12, 5, 1, 15, 14, 13, 4, 10, 0, 7, 6, 3, 9, 2, 8, 11}, {13, 11, 7, 14, 12, 1, 3, 9, 5, 0, 15, 4, 8, 6, 2, 10}, {6, 15, 14, 9, 11, 3, 0, 8, 12, 2, 13, 7, 1, 4, 10, 5}, {10, 2, 8, 4, 7, 6, 1, 5, 15, 11, 9, 14, 3, 12, 13, 0}};
template <class T> struct Blake2 : Hash {
    static constexpr bool wide = sizeof(T) == 8; T h[8], iv[8]; uint64_t count = 0; bool last_node;
    Blake2(size_t n, const std::string& param, const std::string& key, bool ln) : Hash(sizeof(T) * 16, n), last_node(ln) {
        for (int i = 0; i < 8; ++i) { iv[i] = (T)(wide ? ROOT[i] : ROOT[i] >> 32); T x; std::memcpy(&x, param.data() + sizeof(T) * i, sizeof(T)); h[i] = iv[i] ^ x; }
        if (!key.empty()) { std::string k = key; k.resize(block, 0); update(k.data(), k.size()); }
    }
    bool lazy() const override { return true; }
    void one(const uint8_t* p, bool last) {
        T m[16], v[16]; std::memcpy(m, p, block); std::memcpy(v, h, sizeof h); std::memcpy(v + 8, iv, sizeof iv); v[12] ^= (T)count; v[13] ^= (T)(wide ? 0 : count >> 32); if (last) { v[14] = ~v[14]; if (last_node) v[15] = ~v[15]; }
        constexpr int A = wide ? 32 : 16, B = wide ? 24 : 12, C = wide ? 16 : 8, D = wide ? 63 : 7;
        auto g = [&](int a, int b, int c, int d, T x, T y) { v[a] += v[b] + x; v[d] = ror((T)(v[d] ^ v[a]), A); v[c] += v[d]; v[b] = ror((T)(v[b] ^ v[c]), B); v[a] += v[b] + y; v[d] = ror((T)(v[d] ^ v[a]), C); v[c] += v[d]; v[b] = ror((T)(v[b] ^ v[c]), D); };
        for (int r = 0; r < (wide ? 12 : 10); ++r) { auto s = SIGMA[r % 10]; for (int i = 0; i < 4; ++i) g(i, 4 + i, 8 + i, 12 + i, m[s[2 * i]], m[s[2 * i + 1]]); for (int i = 0; i < 4; ++i) g(i, 4 + (i + 1) % 4, 8 + (i + 2) % 4, 12 + (i + 3) % 4, m[s[8 + 2 * i]], m[s[9 + 2 * i]]); }
        for (int i = 0; i < 8; ++i) h[i] ^= v[i] ^ v[i + 8];
    }
    void eat(const uint8_t* p, size_t n) override { for (; n; --n, p += block) { count += block; one(p, false); } }
    std::string end(size_t) override { count += have; std::memset(buf + have, 0, block - have); one(buf, true); std::string o; for (auto x : h) put(o, x, false); o.resize(size); return o; }
    Hash* copy() const override { return new Blake2(*this); }
};
struct Ripemd160 : Hash {
    uint32_t h[5] = {0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476, 0xc3d2e1f0}; Ripemd160() : Hash(64, 20) {}
    void eat(const uint8_t* p, size_t k) override {
        static const uint8_t W[2][80] = {{0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 7, 4, 13, 1, 10, 6, 15, 3, 12, 0, 9, 5, 2, 14, 11, 8, 3, 10, 14, 4, 9, 15, 8, 1, 2, 7, 0, 6, 13, 11, 5, 12, 1, 9, 11, 10, 0, 8, 12, 4, 13, 3, 7, 15, 14, 5, 6, 2, 4, 0, 5, 9, 7, 12, 2, 10, 14, 1, 3, 8, 11, 6, 15, 13},
            {5, 14, 7, 0, 9, 2, 11, 4, 13, 6, 15, 8, 1, 10, 3, 12, 6, 11, 3, 7, 0, 13, 5, 10, 14, 15, 8, 12, 4, 9, 1, 2, 15, 5, 1, 3, 7, 14, 6, 9, 11, 8, 12, 2, 10, 0, 4, 13, 8, 6, 4, 1, 3, 11, 15, 0, 5, 12, 2, 13, 9, 7, 10, 14, 12, 15, 10, 4, 1, 5, 8, 7, 6, 2, 13, 14, 0, 3, 9, 11}};
        static const uint8_t R[2][80] = {{11, 14, 15, 12, 5, 8, 7, 9, 11, 13, 14, 15, 6, 7, 9, 8, 7, 6, 8, 13, 11, 9, 7, 15, 7, 12, 15, 9, 11, 7, 13, 12, 11, 13, 6, 7, 14, 9, 13, 15, 14, 8, 13, 6, 5, 12, 7, 5, 11, 12, 14, 15, 14, 15, 9, 8, 9, 14, 5, 6, 8, 6, 5, 12, 9, 15, 5, 11, 6, 8, 13, 12, 5, 12, 13, 14, 11, 8, 5, 6},
            {8, 9, 9, 11, 13, 15, 15, 5, 7, 7, 8, 11, 14, 14, 12, 6, 9, 13, 15, 7, 12, 8, 9, 11, 7, 7, 12, 7, 6, 15, 13, 11, 9, 7, 15, 11, 8, 6, 6, 14, 12, 13, 5, 14, 13, 13, 7, 5, 15, 5, 8, 11, 14, 14, 6, 14, 6, 9, 12, 9, 12, 5, 15, 8, 8, 5, 12, 9, 12, 5, 14, 6, 8, 13, 6, 5, 15, 13, 11, 11}};
        static const uint32_t C[2][5] = {{0, 0x5a827999, 0x6ed9eba1, 0x8f1bbcdc, 0xa953fd4e}, {0x50a28be6, 0x5c4dd124, 0x6d703ef3, 0x7a6d76e9, 0}};
        for (; k; --k, p += 64) {
            uint32_t w[16], v[2][5]; std::memcpy(w, p, 64);
            for (int s = 0; s < 2; ++s) {
                uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4];
                for (int i = 0; i < 80; ++i) { uint32_t f; switch (s ? 4 - i / 16 : i / 16) { case 0: f = b ^ c ^ d; break; case 1: f = d ^ (b & (c ^ d)); break; case 2: f = (b | ~c) ^ d; break; case 3: f = c ^ (d & (b ^ c)); break; default: f = b ^ (c | ~d); }
                    uint32_t t = rol(a + f + w[W[s][i]] + C[s][i / 16], R[s][i]) + e; a = e; e = d; d = rol(c, 10); c = b; b = t; }
                v[s][0] = a; v[s][1] = b; v[s][2] = c; v[s][3] = d; v[s][4] = e; }
            uint32_t t = h[1] + v[0][2] + v[1][3]; h[1] = h[2] + v[0][3] + v[1][4]; h[2] = h[3] + v[0][4] + v[1][0]; h[3] = h[4] + v[0][0] + v[1][1]; h[4] = h[0] + v[0][1] + v[1][2]; h[0] = t;
        }
    }
    std::string end(size_t) override { pad(8, false); std::string o; for (auto x : h) put(o, x, false); return o; }
    Hash* copy() const override { return new Ripemd160(*this); }
};
struct Sm3 : Hash {
    uint32_t h[8] = {0x7380166f, 0x4914b2b9, 0x172442d7, 0xda8a0600, 0xa96f30bc, 0x163138aa, 0xe38dee4d, 0xb0fb0e4e}; Sm3() : Hash(64, 32) {}
    void eat(const uint8_t* p, size_t k) override {
        for (; k; --k, p += 64) {
            uint32_t w[68], v[8]; std::memcpy(v, h, sizeof v); for (int i = 0; i < 16; ++i) w[i] = big<uint32_t>(p + 4 * i);
            for (int i = 16; i < 68; ++i) { uint32_t x = w[i - 16] ^ w[i - 9] ^ rol(w[i - 3], 15); w[i] = x ^ rol(x, 15) ^ rol(x, 23) ^ rol(w[i - 13], 7) ^ w[i - 6]; }
            for (int i = 0; i < 64; ++i) {
                uint32_t t = i < 16 ? 0x79cc4519 : 0x7a879d8a, r = rol(v[0], 12), q = r + v[4] + (i % 32 ? rol(t, i % 32) : t), s1 = rol(q, 7), s2 = s1 ^ r;
                uint32_t a = (i < 16 ? v[0] ^ v[1] ^ v[2] : (v[0] & v[1]) | (v[2] & (v[0] | v[1]))) + v[3] + s2 + (w[i] ^ w[i + 4]), e = (i < 16 ? v[4] ^ v[5] ^ v[6] : v[6] ^ (v[4] & (v[5] ^ v[6]))) + v[7] + s1 + w[i];
                v[3] = v[2]; v[2] = rol(v[1], 9); v[1] = v[0]; v[0] = a; v[7] = v[6]; v[6] = rol(v[5], 19); v[5] = v[4]; v[4] = e ^ rol(e, 9) ^ rol(e, 17); }
            for (int i = 0; i < 8; ++i) h[i] ^= v[i];
        }
    }
    std::string end(size_t) override { pad(8, true); std::string o; for (auto x : h) put(o, x, true); return o; }
    Hash* copy() const override { return new Sm3(*this); }
};
struct Md5Sha1 : Hash {                                // one after the other, as in old TLS
    Md5 a; Sha1 b; Md5Sha1() : Hash(64, 36) {}
    void eat(const uint8_t* p, size_t n) override { a.eat(p, n); b.eat(p, n); }
    std::string end(size_t) override { for (Hash* x : {(Hash*)&a, (Hash*)&b}) { std::memcpy(x->buf, buf, have); x->have = have; x->total = total; } return a.end(16) + b.end(20); }
    Hash* copy() const override { return new Md5Sha1(*this); }
};
// SHA-512/t begins from the SHA-512 of its own name, made with other starting values
Hash* sha512_t(size_t size) {
    auto h = new Sha2<uint64_t>(size); Sha2<uint64_t> g(64); for (auto& x : g.h) x ^= 0xa5a5a5a5a5a5a5a5; std::string n = "SHA-512/" + std::to_string(size * 8); g.update(n.data(), n.size());
    std::string d = g.end(64); for (int i = 0; i < 8; ++i) h->h[i] = big<uint64_t>((const uint8_t*)d.data() + 8 * i); return h;
}
std::unique_ptr<Hash> make(const std::string& n) {
    auto p = [](Hash* h) { return std::unique_ptr<Hash>(h); };
    if (n == "md5") return p(new Md5); if (n == "sha1") return p(new Sha1); if (n == "sha224") return p(new Sha2<uint32_t>(28)); if (n == "sha256") return p(new Sha2<uint32_t>(32)); if (n == "sha384") return p(new Sha2<uint64_t>(48)); if (n == "sha512") return p(new Sha2<uint64_t>(64));
    if (n == "sha3_224") return p(new Sha3(144, 28, 6)); if (n == "sha3_256") return p(new Sha3(136, 32, 6)); if (n == "sha3_384") return p(new Sha3(104, 48, 6)); if (n == "sha3_512") return p(new Sha3(72, 64, 6)); if (n == "shake_128") return p(new Sha3(168, 0, 31)); if (n == "shake_256") return p(new Sha3(136, 0, 31));
    if (n == "ripemd160") return p(new Ripemd160); if (n == "sm3") return p(new Sm3); if (n == "md5-sha1") return p(new Md5Sha1); if (n == "sha512_224") return p(sha512_t(28)); if (n == "sha512_256") return p(sha512_t(32)); return nullptr;
}
std::string finish(const Hash& h, size_t n) { std::unique_ptr<Hash> c(h.copy()); return c->end(n); }
struct Hmac {                                          // both keyed states, to start from again and again
    std::unique_ptr<Hash> in, out;
    Hmac(const std::string& name, std::string key) { in = make(name); if (!in || !in->size) raise(E_ValueError, "unsupported hash type " + name); out = make(name); if (key.size() > in->block) { auto h = make(name); h->update(key.data(), key.size()); key = h->end(h->size); } key.resize(in->block, 0); std::string t = key; for (char& c : t) c ^= 0x36; in->update(t.data(), t.size()); for (char& c : key) c ^= 0x5c; out->update(key.data(), key.size()); }
    std::string run(const std::string& m) const { std::unique_ptr<Hash> i(in->copy()), o(out->copy()); i->update(m.data(), m.size()); std::string d = i->end(i->size); o->update(d.data(), d.size()); return o->end(o->size); }
};
std::string pbkdf2(const std::string& name, const std::string& pw, const std::string& salt, int64_t rounds, size_t n) {
    Hmac h(name, pw); std::string o; for (uint32_t i = 1; o.size() < n; ++i) { std::string s = salt; put(s, i, true); std::string u = h.run(s), t = u; for (int64_t k = 1; k < rounds; ++k) { u = h.run(u); for (size_t j = 0; j < t.size(); ++j) t[j] ^= u[j]; } o += t; } o.resize(n); return o;
}
void salsa8(uint32_t* b) {
    uint32_t x[16]; std::memcpy(x, b, 64); auto q = [&](int a, int c, int d, int e) { x[c] ^= rol(x[a] + x[e], 7); x[d] ^= rol(x[c] + x[a], 9); x[e] ^= rol(x[d] + x[c], 13); x[a] ^= rol(x[e] + x[d], 18); };
    for (int i = 0; i < 4; ++i) { q(0, 4, 8, 12); q(5, 9, 13, 1); q(10, 14, 2, 6); q(15, 3, 7, 11); q(0, 1, 2, 3); q(5, 6, 7, 4); q(10, 11, 8, 9); q(15, 12, 13, 14); } for (int i = 0; i < 16; ++i) b[i] += x[i];
}
V hash_of(Hash* h) { return handle<Hash*>(h, [](Hash* x) { delete x; }); }
}
V mod_hash() {
    V m = new_module("_hash", {});
    def(m, "new", FN { auto h = make(data(a[0])); return h ? hash_of(h.release()) : V::Nil(); });
    def(m, "blake2", FN {                              // wide, digest size, parameter block, key, last node
        size_t n = (size_t)integer(a[1]); std::string p = data(a[2]), k = data(a[3]); bool l = truth(a[4]); return hash_of(truth(a[0]) ? (Hash*)new Blake2<uint64_t>(n, p, k, l) : new Blake2<uint32_t>(n, p, k, l)); });
    def(m, "update", FN { auto h = get<Hash*>(a[0]); const V& v = a[1].is(K_MEM) ? a[1] : unwrapped(a[1]); std::string t; const std::string* s; if (v.is(K_BYTES) && !v.as<BytesObj>()->mut) s = &v.as<BytesObj>()->s; else { t = data(v); s = &t; } Exclusive only(h->guard.m); if (s->size() > 4096) { Unlocked u; h->update(s->data(), s->size()); } else h->update(s->data(), s->size()); return V::Nil(); });
    def(m, "digest", FN { auto h = get<Hash*>(a[0]); size_t n = (size_t)integer(a[1]); Exclusive only(h->guard.m); return bytes(finish(*h, n)); }); def(m, "copy", FN { auto h = get<Hash*>(a[0]); Exclusive only(h->guard.m); return hash_of(h->copy()); });
    def(m, "hmac", FN { return bytes(Hmac(data(a[2]), data(a[0])).run(data(a[1]))); });
    def(m, "pbkdf2", FN { return bytes(pbkdf2(data(a[0]), data(a[1]), data(a[2]), integer(a[3]), (size_t)integer(a[4]))); });
    def(m, "scrypt", FN {                              // password, salt, n, r, p, length
        size_t N = (size_t)integer(a[2]), r = (size_t)integer(a[3]), p = (size_t)integer(a[4]), w = 32 * r; std::string b = pbkdf2("sha256", data(a[0]), data(a[1]), 1, p * 128 * r); auto v = std::make_unique<uint32_t[]>(N * w), x = std::make_unique<uint32_t[]>(w), y = std::make_unique<uint32_t[]>(w);
        { Unlocked u; for (size_t i = 0; i < p; ++i) {
            std::memcpy(x.get(), &b[i * w * 4], w * 4);
            auto mix = [&] { uint32_t t[16]; std::memcpy(t, &x[w - 16], 64); for (size_t j = 0; j < 2 * r; ++j) { for (int k = 0; k < 16; ++k) t[k] ^= x[j * 16 + k]; salsa8(t); std::memcpy(&y[(j / 2 + (j & 1) * r) * 16], t, 64); } x.swap(y); };
            for (size_t j = 0; j < N; ++j) { std::memcpy(&v[j * w], x.get(), w * 4); mix(); } for (size_t j = 0; j < N; ++j) { size_t k = x[w - 16] & (N - 1); for (size_t q = 0; q < w; ++q) x[q] ^= v[k * w + q]; mix(); } std::memcpy(&b[i * w * 4], x.get(), w * 4);
        } }
        return bytes(pbkdf2("sha256", data(a[0]), b, 1, (size_t)integer(a[5]))); });
    return m;
}
}
