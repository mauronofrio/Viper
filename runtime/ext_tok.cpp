// _tok: the half of tokenizers 0.23 (Hugging Face) written in Rust, for pylib/tokenizers/: normalizers, pre-tokenizers, models, post-processors, decoders, encodings and tokenizer.json.
// No training. Names and order follow the original, whose oddities matter: the same text must give the same ids and offsets.
#include "viper_ext.hpp"
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <cerrno>
#include <cstdio>
#endif
#include <algorithm>
#include <array>
#include <bitset>
#include <cmath>
#include <deque>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <random>
#include <unordered_map>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
#include "tok_tables.inc"
#include "ext_regex.hpp"
inline uint32_t character(const char* s, size_t& i) { return decode(s, i); }      // for the classes that have a decode of their own
typedef std::string_view View; typedef std::vector<std::string> Strings;
V panic_class, normalize_hook, pre_tokenize_hook, decode_hook;      // from the Python half
[[noreturn]] void fail(const std::string& m) { raise(E_Exception, m); }
[[noreturn]] void panic(const std::string& m) { raise(panic_class, m); }
[[noreturn]] void out_of_range(size_t len, size_t i) { panic("index out of bounds: the len is " + std::to_string(len) + " but the index is " + std::to_string(i)); }
// ---------- characters ----------
struct Classes {                                   // a value for each character, from runs: first character << shift | value
    std::array<uint16_t, 0x1100> page{}; std::vector<std::array<uint16_t, 256>> block;
    template <size_t N> Classes(const uint32_t (&runs)[N], int shift) {
        std::map<std::array<uint16_t, 256>, uint16_t> known; size_t k = 0;
        for (uint32_t p = 0; p < 0x1100; ++p) {
            std::array<uint16_t, 256> b; for (uint32_t c = p << 8; c < (p + 1) << 8; ++c) { while (k + 1 < N && runs[k + 1] >> shift <= c) ++k; b[c & 255] = (uint16_t)(runs[k] & ((1u << shift) - 1)); }
            auto [i, fresh] = known.emplace(b, (uint16_t)block.size()); if (fresh) block.push_back(b); page[p] = i->second; }
    }
    uint16_t operator()(uint32_t c) const { return block[page[c >> 8]][c & 255]; }
};
const Classes& old_classes() { static const Classes c(OLD, 3); return c; }          // of the crate unicode_categories: 1 punctuation, 2 Mn, 4 control, format and private use
const Classes& rust_classes() { static const Classes c(RUST, 2); return c; }        // 1 number, 2 white space
const Classes& marks() { static const Classes c(MARKS, 9); return c; }              // combining class << 1 | mark
bool blank(uint32_t c) { return c < 128 ? c == 32 || (c >= 9 && c <= 13) : rust_classes()(c) & 2; }
bool numeric(uint32_t c) { return c < 128 ? c >= '0' && c <= '9' : rust_classes()(c) & 1; }
bool punctuation(uint32_t c) { return c < 128 ? c > 32 && c < 127 && !std::isalnum((int)c) : old_classes()(c) & 1; }
bool wordy(uint32_t c) { static const Set s(listed(PERL_WORD)); return c < 128 ? std::isalnum((int)c) || c == '_' : s.has(c); }      // \w of the crate regex
void put(std::string& o, uint32_t c) { if (c < 0x80) o += (char)c; else if (c < 0x800) { o += (char)(0xC0 | c >> 6); o += (char)(0x80 | (c & 63)); } else if (c < 0x10000) { o += (char)(0xE0 | c >> 12); o += (char)(0x80 | (c >> 6 & 63)); o += (char)(0x80 | (c & 63)); } else { o += (char)(0xF0 | c >> 18); o += (char)(0x80 | (c >> 12 & 63)); o += (char)(0x80 | (c >> 6 & 63)); o += (char)(0x80 | (c & 63)); } }
size_t width_of(uint32_t c) { return c < 0x80 ? 1 : c < 0x800 ? 2 : c < 0x10000 ? 3 : 4; }
size_t chars_in(View s) { size_t n = 0; for (char c : s) n += (c & 0xC0) != 0x80; return n; }
bool ascii(View s) { uint64_t w, all = 0; size_t i = 0; for (; i + 8 <= s.size(); i += 8) { std::memcpy(&w, s.data() + i, 8); all |= w; } if (all & 0x8080808080808080ull) return false; for (; i < s.size(); ++i) if ((unsigned char)s[i] >= 128) return false; return true; }
size_t valid(View s) {                             // how many bytes of s, from its start, are UTF-8
    size_t i = 0, n = s.size(); while (i < n) {
        unsigned char c = s[i]; if (c < 128) { ++i; continue; } const int k = c >= 0xC2 && c < 0xE0 ? 1 : c >= 0xE0 && c < 0xF0 ? 2 : c >= 0xF0 && c < 0xF5 ? 3 : 0; if (!k || i + (size_t)k >= n) return i;
        unsigned char d = s[i + 1]; if (d < (c == 0xE0 ? 0xA0 : c == 0xF0 ? 0x90 : 0x80) || d > (c == 0xED ? 0x9F : c == 0xF4 ? 0x8F : 0xBF)) return i; for (int j = 2; j <= k; ++j) if (((unsigned char)s[i + j] & 0xC0) != 0x80) return i; i += k + 1; }
    return i;
}
std::string lossy(View s) {                        // U+FFFD for each longest part that could have begun a character
    std::string o; for (;;) {
        size_t k = valid(s); o += s.substr(0, k); s.remove_prefix(k); if (s.empty()) return o; o += "\xEF\xBF\xBD"; unsigned char c = s[0]; size_t n = 1, want = c >= 0xC2 && c < 0xE0 ? 1 : c >= 0xE0 && c < 0xF0 ? 2 : c >= 0xF0 && c < 0xF5 ? 3 : 0;
        while (n <= want && n < s.size()) { unsigned char d = s[n]; if (n == 1 ? d < (c == 0xE0 ? 0xA0 : c == 0xF0 ? 0x90 : 0x80) || d > (c == 0xED ? 0x9F : c == 0xF4 ? 0x8F : 0xBF) : (d & 0xC0) != 0x80) break; ++n; } s.remove_prefix(n); }
}
const std::array<uint32_t, 256>& byte_chars() { static const std::array<uint32_t, 256> t = [] { std::array<uint32_t, 256> r; uint32_t n = 256; for (uint32_t b = 0; b < 256; ++b) r[b] = (b >= '!' && b <= '~') || (b >= 0xA1 && b != 0xAD) ? b : n++; return r; }(); return t; }
struct Cases { std::unordered_map<uint32_t, std::array<uint32_t, 3>> to; template <size_t N, size_t M> Cases(const uint32_t (&runs)[N], const uint32_t (&many)[M]) { for (size_t i = 0; i < N; i += 4) for (uint32_t c = runs[i]; c <= runs[i + 1]; c += runs[i + 2]) to[c] = {c + runs[i + 3], 0, 0}; for (size_t i = 0; i < M; i += 4) to[many[i]] = {many[i + 1], many[i + 2], many[i + 3]}; } };
const Cases& lower_cases() { static const Cases c(LOWER, LOWER_MANY); return c; }
const Cases& upper_cases() { static const Cases c(UPPER, UPPER_MANY); return c; }
// ---------- regular expressions: the syntax of Oniguruma ----------
const Spans& words() { static const Spans s = either(listed(CR_Word), {{0xB2, 0xB3}, {0xB9, 0xB9}, {0xBC, 0xBE}}); return s; }      // Oniguruma has these too, but not inside []
const Spans& digits() { static const Spans s = of_groups(" Nd "); return s; }
Spans plain(int i) { Spans r; for (size_t k = 0; k < PLAIN[i].n; k += 2) r.push_back({PLAIN[i].at[k], PLAIN[i].at[k + 1]}); return r; }
enum { ALPHA_, BLANK_, CNTRL_, GRAPH_, LOWER_, PRINT_, PUNCT_, SPACE_, UPPER_, XDIGIT_, WORD_, ALNUM_, ASCII_ };
struct Flags { bool i = false, x = false, dot = false; };
struct Parser {
    const std::string& p; size_t i = 0; int deep = 0; explicit Parser(const std::string& s) : p(s) {}
    [[noreturn]] void bad(const std::string& m) { throw Bad{false, "Oniguruma error: " + m}; }
    [[noreturn]] void unknown(const std::string& m) { throw Bad{true, m}; }
    bool more() const { return i < p.size(); }
    bool at(const char* s) const { return !p.compare(i, std::strlen(s), s); }
    bool eat(const char* s) { if (!at(s)) return false; i += std::strlen(s); return true; }
    uint32_t next() { return decode(p.data(), i); }
    static bool cased(uint32_t c) { static const Set s(either(of_groups(" Lu Ll Lt "), Spans{{0x2B0, 0x2FF}, {0x300, 0x36F}, {0x587, 0x587}, {0x2160, 0x217F}, {0x24B6, 0x24E9}})); return s.has(c); }
    Spans fold(const Spans& s) {                      // with the other cases of its letters
        Spans r = s; static const Spans others = [] { Spans o; for (uint32_t c = 128; c <= LAST; ++c) if (cased(c)) { uint32_t e = c; while (e < LAST && cased(e + 1)) ++e; o.push_back({c, e}); c = e; } return o; }(); if (!both(s, others).empty()) unknown("letters that are not ASCII after (?i)");
        for (auto& x : s) for (uint32_t c = x.first; c <= std::min(x.second, 127u); ++c) if (uint32_t l = c | 32; l >= 'a' && l <= 'z') { r.push_back({l, l}); r.push_back({l - 32, l - 32}); if (l == 's') r.push_back({0x17F, 0x17F}); if (l == 'k') r.push_back({0x212A, 0x212A}); } return tidy(r);
    }
    Spans property(bool in_set) {                                // after \p{ or \P{
        bool no = p[i - 2] == 'P'; if (eat("^")) no = !no; size_t e = p.find('}', i); if (e == std::string::npos) bad("invalid character property name {" + p.substr(i) + "}"); const std::string name = p.substr(i, e - i); i = e + 1; std::string k; for (char c : name) if (c != ' ' && c != '_' && c != '-') k += (char)std::tolower((unsigned char)c);
        static const std::map<std::string, const char*> KNOWN = [] { std::map<std::string, const char*> m; for (auto& x : PROPS) m[x[0]] = x[1]; return m; }(); auto f = KNOWN.find(k); if (f == KNOWN.end()) unknown("\\p{" + name + "}"); const char* w = f->second; Spans r;
        if (*w == '@') { r = plain(std::atoi(w + 1)); if (std::atoi(w + 1) == WORD_ && !in_set) r = words(); } else if (*w == '#') { const uint32_t n = (uint32_t)std::atoi(w + 1); for (size_t j = 0; j < std::size(SCRIPTS); ++j) if ((SCRIPTS[j] & 255) == n) r.push_back({SCRIPTS[j] >> 8, j + 1 < std::size(SCRIPTS) ? (SCRIPTS[j + 1] >> 8) - 1 : LAST}); } else r = of_groups(" " + std::string(w) + " ");
        return no ? invert(r) : r;
    }
    uint32_t hex(size_t least, size_t most) { size_t b = i; while (i < p.size() && i - b < most && std::isxdigit((unsigned char)p[i])) ++i; if (i - b < least) unknown("this \\x or \\u"); return (uint32_t)std::stoul(p.substr(b, i - b), nullptr, 16); }
    bool escape(Spans& s, uint32_t& c, bool in_set) { // after a backslash: a set, or false with one character in c
        if (!more()) bad("end pattern at escape"); c = next();
        switch (c) {
            case 'd': s = digits(); return true; case 'D': s = invert(digits()); return true; case 's': s = plain(SPACE_); return true; case 'S': s = invert(plain(SPACE_)); return true; case 'w': s = in_set ? listed(CR_Word) : words(); return true; case 'W': s = invert(in_set ? listed(CR_Word) : words()); return true;
            case 'h': s = plain(XDIGIT_); return true; case 'H': s = invert(plain(XDIGIT_)); return true; case 'p': case 'P': if (!eat("{")) unknown("\\p without {}"); s = property(in_set); return true;
            case 'n': c = 10; return false; case 't': c = 9; return false; case 'r': c = 13; return false; case 'f': c = 12; return false; case 'v': c = 11; return false; case 'a': c = 7; return false; case 'e': c = 27; return false; case 'b': if (in_set) { c = 8; return false; } break;
            case 'x': if (eat("{")) { c = hex(1, 8); if (!eat("}")) unknown("this \\x{"); if (c > LAST || (c >= 0xD800 && c < 0xE000)) bad("invalid code point value"); } else { c = hex(1, 2); if (c > 127) unknown("\\x with a byte that is not ASCII"); } return false;
            case 'u': c = hex(4, 4); if (c >= 0xD800 && c < 0xE000) bad("invalid code point value"); return false;
            default: if (c >= 128 || !std::isalnum((int)c)) return false; break;
        }
        unknown("\\" + std::string(1, (char)c) + (in_set ? " in a set" : ""));
    }
    Spans set() {                                     // after a [
        if (++deep > 200) unknown("so many nested groups"); const bool no = eat("^"); Spans all, now; bool first = true, begun = false; auto settle = [&] { all = begun ? both(all, tidy(now)) : tidy(now); begun = true; now.clear(); };
        for (;; first = false) {
            if (!more()) bad("premature end of char-class"); if (p[i] == ']') { if (first && p.find(']', i + 1) == std::string::npos) bad("empty char-class"); if (!first) { ++i; break; } }
            if (eat("&&")) { settle(); continue; } Spans s; uint32_t c = 0; bool many = true;
            if (at("[:")) {
                size_t e = p.find(":]", i); static const std::map<std::string, int> POSIX = {{"alnum", ALNUM_}, {"alpha", ALPHA_}, {"blank", BLANK_}, {"cntrl", CNTRL_}, {"graph", GRAPH_}, {"lower", LOWER_}, {"print", PRINT_}, {"punct", PUNCT_}, {"space", SPACE_}, {"upper", UPPER_}, {"xdigit", XDIGIT_}, {"ascii", ASCII_}, {"word", WORD_}};
                if (e == std::string::npos) unknown("this set"); std::string n = p.substr(i + 2, e - i - 2); i = e + 2; const bool out = !n.empty() && n[0] == '^'; if (out) n.erase(0, 1); if (n == "digit") s = digits(); else { auto x = POSIX.find(n); if (x == POSIX.end()) unknown("[:" + n + ":]"); s = plain(x->second); } if (out) s = invert(s);
            } else if (eat("[")) s = set(); else if (eat("\\")) many = escape(s, c, true); else { c = next(); many = false; }
            const bool range = at("-") && i + 1 < p.size() && p[i + 1] != ']' && !(p[i + 1] == '&' && i + 2 < p.size() && p[i + 2] == '&');
            if (!many) { uint32_t to = c; if (range) { ++i; Spans t; if (at("[")) unknown("this range in a set"); if (eat("\\")) { if (escape(t, to, true)) unknown("this range in a set"); } else to = next(); if (to < c) bad("empty range in char class"); if (at("-") && i + 1 < p.size() && p[i + 1] != ']') unknown("a - after a range in a set"); } s = {{c, to}}; }
            else if (range) unknown("a - after a class in a set"); now.insert(now.end(), s.begin(), s.end());
        }
        settle(); --deep; return no ? invert(all) : all;
    }
    Node set(Flags f) { const bool no = at("^"); Node n; n.k = SET; n.set = set(); if (f.i) n.set = no ? invert(fold(invert(n.set))) : fold(n.set); return n; }
    void skip(Flags f) { for (;;) { if (at("(?#")) { while (i < p.size() && p[i] != ')') i += p[i] == '\\' ? 2 : 1; if (i++ >= p.size()) bad("end pattern in group"); } else if (f.x && more() && std::strchr(" \t\n\r\f\v", p[i])) ++i; else if (f.x && at("#")) { while (more() && p[i] != '\n') ++i; } else return; } }
    void behind(const Node& x, bool no) {              // what Oniguruma does not take in a (?<= or a (?<!
        if ((x.k == ATOM || (x.k == REP && x.mode == '+')) && width(x).min != width(x).max) unknown("a group that keeps what it took inside a look-behind");
        if ((no && x.bag == 2) || x.k == LOOK || x.k == END || (!no && x.k == BEHIND && x.no)) bad("invalid pattern in look-behind"); for (auto& y : x.in) behind(y, no);
    }
    static bool empty(const Node& x, bool& kept) { bool r = x.k == REP && (x.max < 0 || x.max > 1) && !width(x.in[0]).min; kept |= x.bag == 2; for (auto& y : x.in) r |= empty(y, kept); return r; }
    Node group(Flags f) {                              // after a (; an option on its own takes what is left of the group around it
        if (++deep > 200) unknown("so many nested groups"); Node r; bool rest = false; int bag = 2; if (at("*")) unknown("(*");
        if (eat("?")) {
            if (!at("<") && !at("'")) bag = at(":") ? 0 : 1;
            if (eat("=")) r.k = LOOK; else if (eat("!")) { r.k = LOOK; r.no = true; } else if (eat("<=")) r.k = BEHIND; else if (eat("<!")) { r.k = BEHIND; r.no = true; } else if (eat(">")) r.k = ATOM;
            else if (at("<") || at("'")) { const char close = p[i] == '<' ? '>' : '\''; size_t e = p.find(close, ++i); if (e == std::string::npos || e == i) bad("group name is empty"); i = e + 1; }
            else { bool on = true; for (;; ++i) { if (!more()) bad("end pattern in group"); const char c = p[i]; if (c == 'i') f.i = on; else if (c == 'x') f.x = on; else if (c == 'm') f.dot = on; else if (c == '-' && on) on = false; else if (c == ':') { ++i; break; } else if (c == ')') { ++i; rest = true; break; } else if (std::strchr("~{(CILWDSPy@&+|0123456789", c)) unknown("(?" + std::string(1, c)); else bad("undefined group option"); } }
        }
        Node x = alternatives(f); if (!rest && !eat(")")) bad("end pattern with unmatched parenthesis"); --deep; if (r.k == EMPTY) { if (bag) x.bag = bag; return x; } if (r.k == BEHIND) behind(x, r.no); r.in.push_back(std::move(x)); return r;
    }
    static Node again(Node x, int min, int max, char mode) { Node r; r.k = REP; r.min = min; r.max = max; r.mode = mode; r.in.push_back(std::move(x)); return r; }
    static bool fixed(const Node& x) {                 // takes no characters by its nature: Oniguruma does not repeat it
        if (x.bag) return false; if (x.k == ALT) { for (auto& y : x.in) if (fixed(y)) return true; return false; } return x.k == LOOK || x.k == BEHIND || x.k >= START;
    }
    Node repeat(Node x, int min, int max, char mode) { bool kept = false; if ((max < 0 || max > 1) && !width(x).min && empty(x, kept) && kept) unknown("repeated groups that can be empty, one in the other,"); return again(std::move(x), min, max, mode); }
    bool times(Node& x) {                              // a quantifier after x
        int min, max; if (eat("*")) { min = 0; max = -1; } else if (eat("+")) { min = 1; max = -1; } else if (eat("?")) { min = 0; max = 1; }
        else if (at("{")) {
            size_t j = i + 1, b = j; auto number = [&](int& n) { b = j; while (j < p.size() && std::isdigit((unsigned char)p[j])) ++j; if (j == b) return false; if (j - b > 6) bad("too big number for repeat range"); n = std::stoi(p.substr(b, j - b)); if (n > 100000) bad("too big number for repeat range"); return true; }; min = 0; const bool low = number(min); bool same = false;
            if (j < p.size() && p[j] == ',') { ++j; if (!number(max)) { if (!low) return false; max = -1; } } else { if (!low) return false; max = min; same = true; } if (j >= p.size() || p[j] != '}') return false; if (max >= 0 && max < min) unknown("a quantifier that goes down"); i = j + 1;
            if (fixed(x)) bad("target of repeat operator is invalid"); x = repeat(std::move(x), min, max, !same && eat("?") ? '?' : 0); return true;
        } else return false;
        if (fixed(x)) bad("target of repeat operator is invalid"); const char mode = eat("?") ? '?' : eat("+") ? '+' : 0; x = repeat(std::move(x), min, max, mode); return true;
    }
    Node sequence(Flags f) {
        Node r; r.k = SEQ; uint32_t was = 0;           // was: the letter just before, for the letters that fold together
        for (skip(f); more() && p[i] != '|' && p[i] != ')'; skip(f)) {
            Node x; uint32_t c = 0, letter = 0; x.k = SET; auto one = [&] { if (f.i) { letter = c | 32; for (const char* two : {"ss", "st", "ff", "fi", "fl"}) if (c < 128 && was == (uint32_t)two[0] && letter == (uint32_t)two[1]) unknown(std::string(two) + " after (?i)"); if (c >= 128) letter = 0; } x.set = f.i ? fold({{c, c}}) : Spans{{c, c}}; };
            if (eat("(")) { x = group(f); if (!more() && p[i - 1] != ')') { r.in.push_back(std::move(x)); break; } } else if (eat("[")) x = set(f); else if (eat(".")) x.set = f.dot ? Spans{{0, LAST}} : Spans{{0, 9}, {11, LAST}}; else if (eat("^")) { x.k = LINE_START; x.no = true; } else if (eat("$")) x.k = LINE_END;
            else if (at("*") || at("+") || at("?")) bad("target of repeat operator is not specified");
            else if (eat("\\")) {
                if (eat("b")) x.k = EDGE; else if (eat("B")) x.k = NO_EDGE; else if (eat("A")) x.k = START; else if (eat("z")) x.k = END; else if (eat("N")) x.set = {{0, 9}, {11, LAST}}; else if (eat("O")) x.set = {{0, LAST}};
                else if (eat("Z")) { Node nl, end; nl.k = SET; nl.set = {{10, 10}}; end.k = END; Node s; s.k = SEQ; s.in.push_back(repeat(std::move(nl), 0, 1, 0)); s.in.push_back(std::move(end)); x = Node(); x.k = LOOK; x.in.push_back(std::move(s)); }
                else if (eat("R")) { Node cr, lf, two, all, one_; cr.k = lf.k = one_.k = SET; cr.set = {{13, 13}}; lf.set = {{10, 10}}; one_.set = {{10, 13}, {0x85, 0x85}, {0x2028, 0x2029}}; two.k = SEQ; two.in = {cr, lf}; all.k = ALT; all.in = {two, one_}; x = Node(); x.k = ATOM; x.in.push_back(std::move(all)); }
                else if (Spans s; escape(s, c, false)) x.set = std::move(s); else one(); }
            else { c = next(); one(); }
            was = letter; for (skip(f); times(x); skip(f)) was = 0; r.in.push_back(std::move(x));
        }
        if (r.in.size() == 1) { Node x = std::move(r.in[0]); return x; } return r;
    }
    Node alternatives(Flags f) { Node r; r.k = ALT; do r.in.push_back(sequence(f)); while (eat("|")); if (r.in.size() == 1) { Node x = std::move(r.in[0]); return x; } return r; }
    Node all() { Node r = alternatives({}); if (more()) bad("unmatched close parenthesis"); return r; }
};
struct Found { size_t b, e; bool match; }; typedef std::vector<Found> Founds;
struct Pattern {                                   // a text, or a regular expression
    std::string s; bool is_regex = false; std::unique_ptr<Regex> re;
    Pattern() {}
    Pattern(std::string t, bool r) : s(std::move(t)), is_regex(r) { if (r || s.empty()) try { re = std::make_unique<Regex>(Parser(s).all()); } catch (Bad& b) { if (b.unknown) raise(E_NotImplementedError, "Viper's tokenizers does not know " + b.what + " in a regular expression"); fail(b.what); } }
    Founds find(View t) const {
        Founds r; if (t.empty()) return {{0, 0, false}}; size_t prev = 0; auto add = [&](size_t b, size_t e) { if (prev != b) r.push_back({prev, b, false}); r.push_back({b, e, true}); prev = e; };
        if (!re) { for (size_t b = 0; (b = t.find(s, b)) != View::npos; b += s.size()) add(b, b + s.size()); }
        else { Matcher m(*re, t.data(), t.size()); m.over = [] { panic("Onig: Regex search error: retry-limit-in-match over"); }; size_t from = 0, last = SIZE_MAX, b, e; while (from <= t.size() && m.find(from, b, e)) { if (b == e && b == last) { if (from < t.size()) decode(t.data(), from); else ++from; continue; } from = last = e; add(b, e); } }
        if (prev != t.size()) r.push_back({prev, t.size(), false}); return r;
    }
};
template <class F> Founds find_if(View t, F is) {
    Founds r; if (t.empty()) return {{0, 0, false}}; size_t last = 0; for (size_t i = 0; i < t.size();) { const size_t b = i; if (is(decode(t.data(), i))) { if (last < b) r.push_back({last, b, false}); r.push_back({b, i, true}); last = i; } } if (last < t.size()) r.push_back({last, t.size(), false}); return r;
}
// ---------- texts with the way back to the original ----------
typedef std::pair<uint32_t, uint32_t> Span; typedef std::vector<std::pair<uint32_t, int>> Changes;      // characters; change > 0: a new one; 0: in place of one; -n: in place of one and n more
enum Behavior { REMOVED, ISOLATED, WITH_PREVIOUS, WITH_NEXT, CONTIGUOUS };
const char* const BEHAVIORS[] = {"Removed", "Isolated", "MergedWithPrevious", "MergedWithNext", "Contiguous"};
struct Buf { std::string s; std::vector<Span> al; };      // al: for each byte, the bytes of the whole original it comes from
struct Norm {
    std::shared_ptr<const std::string> whole; size_t o0 = 0, o1 = 0; std::shared_ptr<const Buf> buf; size_t b = 0, e = 0;      // the part o0..o1 of the original, now b..e of buf
    explicit Norm(std::string t) {
        if (t.size() >= UINT32_MAX) raise(E_NotImplementedError, "Viper's tokenizers takes texts up to 4 GB"); auto w = std::make_shared<Buf>(); w->al.reserve(t.size()); for (size_t i = 0; i < t.size();) { const size_t k = i; decode(t.data(), i); w->al.insert(w->al.end(), i - k, Span((uint32_t)k, (uint32_t)i)); }
        w->s = t; o1 = e = t.size(); whole = std::make_shared<const std::string>(std::move(t)); buf = std::move(w); }
    size_t size() const { return e - b; }
    View text() const { return View(buf->s).substr(b, e - b); }
    View original() const { return o0 < whole->size() ? View(*whole).substr(o0, o1 - o0) : View(); }
    const Span* al() const { return buf->al.data() + b; }
    bool edge(size_t i) const { return i == size() || (i < size() && (buf->s[b + i] & 0xC0) != 0x80); }
    bool original_of(size_t x, size_t y, size_t& ox, size_t& oy) const { if (x == y) { ox = x; oy = y; return true; } if (x > y || y > size()) return false; ox = al()[x].first - o0; oy = al()[y - 1].second - o0; return true; }      // relative to this part
    bool slice(size_t x, size_t y, Norm& r) const {
        size_t ox, oy; if (!edge(x) || !edge(y) || !original_of(x, y, ox, oy)) return false; r = *this; r.b = b + x; r.e = b + y; r.o0 = o0 + ox; r.o1 = oy >= ox && o0 + oy <= o1 ? o0 + oy : r.o0; return true; }
    // in place of x..y, whose first `skip` characters go away
    void change(size_t x, size_t y, const Changes& to, size_t skip) {
        const char* s = buf->s.data() + b; const Span* m = al(); size_t at = x; while (skip-- && at < y) decode(s, at);
        bool same = at == x; if (same) { size_t k = x; for (auto& [c, n] : to) { if (n || k >= y || decode(s, k) != c) { same = false; break; } } if (same && k == y) return; }
        auto w = std::make_shared<Buf>(); w->s.reserve(size() + to.size()); w->al.reserve(size() + to.size()); w->s.assign(s, x); w->al.assign(m, m + x);
        for (auto& [c, n] : to) {
            Span q; if (n > 0) q = at < 1 ? Span((uint32_t)o0, (uint32_t)o0) : m[at - 1]; else { if (at >= size()) out_of_range(size(), at); q = m[at]; if (at < y) decode(s, at); for (int k = n; k < 0 && at < y; ++k) decode(s, at); }
            w->al.insert(w->al.end(), width_of(c), q); put(w->s, c); }
        w->s.append(s + y, size() - y); w->al.insert(w->al.end(), m + y, m + size()); e = w->s.size(); b = 0; buf = std::move(w);
    }
    void change(const Changes& to, size_t skip = 0) { change(0, size(), to, skip); }
    template <class F> void each(F f) const { const auto stay = buf; View t = text(); for (size_t i = 0; i < t.size();) f(decode(t.data(), i)); }
    template <class F> void filter(F keep) { Changes to; int gone = 0; size_t first = 0; bool any = false; uint32_t last = 0; each([&](uint32_t c) { if (keep(c)) { if (any) to.push_back({last, -gone}); else first = (size_t)gone; any = true; last = c; gone = 0; } else ++gone; }); if (any) to.push_back({last, -gone}); change(to, first); }
    template <class F> void map(F f) { Changes to; each([&](uint32_t c) { to.push_back({f(c), 0}); }); change(to); }
    void cases(const Cases& t) { Changes to; each([&](uint32_t c) { auto f = t.to.find(c); if (f == t.to.end()) to.push_back({c, 0}); else for (int k = 0; k < 3; ++k) if (!k || f->second[k]) to.push_back({f->second[k], k > 0}); }); change(to); }
    void prepend(View s) { View t = text(); if (t.empty()) return; size_t i = 0; const uint32_t c = decode(t.data(), i); Changes to; for (size_t k = 0; k < s.size();) { const bool first = !k; to.push_back({decode(s.data(), k), !first}); } to.push_back({c, 1}); change(0, i, to, 0); }
    void append(View s) { View t = text(); Changes to; size_t at = 0; if (!t.empty()) { at = before(t.data(), t.size()); size_t i = at; to.push_back({decode(t.data(), i), 0}); } for (size_t k = 0; k < s.size();) to.push_back({decode(s.data(), k), 1}); change(at, size(), to, 0); }
    void replace(const Founds& f, View by) {
        if (f.size() == 1 && !f[0].match && f[0].b == 0 && f[0].e == size()) return; auto w = std::make_shared<Buf>(); const char* s = buf->s.data() + b; const Span* m = al(); size_t last = 0; auto keep = [&](size_t x, size_t y) { w->s.append(s + x, y - x); w->al.insert(w->al.end(), m + x, m + y); };
        for (auto& x : f) if (x.match) { keep(last, x.b); w->s += by; w->al.insert(w->al.end(), by.size(), x.e < 1 ? Span((uint32_t)o0, (uint32_t)o0) : m[x.e - 1]); last = x.e; } keep(last, size()); e = w->s.size(); b = 0; buf = std::move(w);
    }
    void strip(bool left, bool right) {
        View t = text(); size_t l = 0, r = 0, n = chars_in(t); if (left) for (size_t i = 0; i < t.size() && blank(decode(t.data(), i)); ) ++l; if (right) for (size_t i = t.size(); i;) { size_t k = i = before(t.data(), i); if (!blank(decode(t.data(), k))) break; ++r; } if (!l && !r) return;
        const size_t at = size() - r - 1; Changes to; size_t i = 0; each([&](uint32_t c) { if (i >= l && !(i >= n - r)) to.push_back({c, i == at ? -(int)r : 0}); ++i; }); change(to, l);
    }
    std::vector<Norm> split(Founds f, int how) const {
        Founds r; bool was = false; auto merge = [&](auto& x, bool join) { if (join && !r.empty()) { r.back().b = std::min(r.back().b, x.b); r.back().e = std::max(r.back().e, x.e); } else r.push_back({x.b, x.e, false}); was = x.match; };
        if (how == REMOVED) r = std::move(f); else if (how == ISOLATED) { for (auto& x : f) r.push_back({x.b, x.e, false}); } else if (how == CONTIGUOUS) { for (auto& x : f) merge(x, x.match == was); } else if (how == WITH_PREVIOUS) { for (auto& x : f) merge(x, x.match && !was); } else { for (size_t i = f.size(); i--;) merge(f[i], f[i].match && !was); std::reverse(r.begin(), r.end()); }
        std::vector<Norm> o; o.reserve(r.size()); for (auto& x : r) if (!x.match) { o.push_back(*this); if (!slice(x.b, x.e, o.back())) panic("NormalizedString bad split"); } return o;
    }
    void compose(bool canonical, bool join);
};
struct Decomposed { std::unordered_map<uint32_t, const uint32_t*> to; template <size_t N> explicit Decomposed(const uint32_t (&t)[N]) { for (size_t i = 0; i < N; i += 2 + t[i + 1]) to[t[i]] = t + i + 1; } const uint32_t* get(uint32_t c) const { auto f = to.find(c); return f == to.end() ? nullptr : f->second; } };
uint32_t composed(uint32_t a, uint32_t b) {        // 0: they do not
    if (a >= 0x1100 && a < 0x1113 && b >= 0x1161 && b < 0x1176) return 0xAC00 + (a - 0x1100) * 588 + (b - 0x1161) * 28; if (a >= 0xAC00 && a < 0xD7A4 && b > 0x11A7 && b < 0x11C3 && (a - 0xAC00) % 28 == 0) return a + b - 0x11A7;
    static const std::unordered_map<uint64_t, uint32_t> T = [] { std::unordered_map<uint64_t, uint32_t> m; for (size_t i = 0; i < std::size(COMPOSED); i += 3) m[(uint64_t)COMPOSED[i] << 32 | COMPOSED[i + 1]] = COMPOSED[i + 2]; return m; }(); auto f = T.find((uint64_t)a << 32 | b); return f == T.end() ? 0 : f->second;
}
void Norm::compose(bool canonical, bool join) {    // NFD, NFKD, NFC, NFKC
    if (ascii(text())) return; static const Decomposed CANON(CANONICAL), COMPAT(COMPATIBILITY); struct Part { uint32_t cls, c; int n; }; std::vector<Part> d; size_t from = 0; auto sort = [&] { if (d.size() - from > 1) std::stable_sort(d.begin() + from, d.end(), [](auto& x, auto& y) { return x.cls < y.cls; }); from = d.size(); };
    auto add = [&](uint32_t c, bool first) { const uint32_t k = c < 0x300 ? 0 : marks()(c) >> 1; if (!k) sort(); d.push_back({k, c, !first}); };
    each([&](uint32_t c) {
        if (c >= 0xAC00 && c < 0xD7A4) { const uint32_t k = c - 0xAC00; add(0x1100 + k / 588, true); add(0x1161 + k % 588 / 28, false); if (k % 28) add(0x11A7 + k % 28, false); return; }
        const uint32_t* t = c < 0xA0 ? nullptr : canonical ? CANON.get(c) : COMPAT.get(c); if (!t && !canonical && c >= 0xA0) t = CANON.get(c); if (!t) add(c, true); else for (uint32_t k = 0; k < *t; ++k) add(t[k + 1], !k); });
    sort(); Changes o; if (!join) { for (auto& x : d) o.push_back({x.c, x.n}); change(o); return; }
    std::pair<uint32_t, int> k; bool has = false; uint32_t last = 0; Changes wait; auto flush = [&] { o.push_back(k); o.insert(o.end(), wait.begin(), wait.end()); wait.clear(); last = 0; };
    for (auto& x : d) {
        if (!has) { if (x.cls) o.push_back({x.c, x.n}); else { k = {x.c, x.n}; has = true; } continue; }
        if (!last || last < x.cls) if (uint32_t c = composed(k.first, x.c)) { k = {c, k.second + x.n - 1}; continue; } if (!x.cls) { flush(); k = {x.c, x.n}; } else { wait.push_back({x.c, x.n}); last = x.cls; } }
    if (has) flush(); change(o);
}
// The clusters of characters of Unicode: f(first byte, last byte + 1)
template <class F> void clusters(View t, F f) {
    static const Classes cat(GRAPHEME, 7); enum { ANY, CR, CONTROL, EXTEND, PICT, CONSONANT, GL, LF, LV, LVT, PREPEND, REGIONAL, MARK, GT, GV, ZWJ }; size_t from = 0; int was = -1; bool pict = false, joined = false, linked = false, consonant = false; int flags = 0;
    for (size_t i = 0; i < t.size();) {
        const size_t b = i; const uint32_t c = decode(t.data(), i), v = cat(c), k = v & 31; bool cut;
        if (was < 0) cut = false; else if (was == CR && k == LF) cut = false; else if (was == CONTROL || was == CR || was == LF || k == CONTROL || k == CR || k == LF) cut = true; else if (was == GL && (k == GL || k == GV || k == LV || k == LVT)) cut = false; else if ((was == LV || was == GV) && (k == GV || k == GT)) cut = false; else if ((was == LVT || was == GT) && k == GT) cut = false;
        else if (k == EXTEND || k == ZWJ || k == MARK || was == PREPEND) cut = false; else if (k == CONSONANT) cut = !(consonant && linked); else if (was == ZWJ && k == PICT) cut = !joined; else if (was == REGIONAL && k == REGIONAL) cut = flags % 2 == 0; else cut = true;
        if (cut) { f(from, b); from = b; } flags = k == REGIONAL ? flags + 1 : 0; joined = k == ZWJ && pict; if (k == PICT) pict = true; else if (k != EXTEND) pict = false; if (v & 64) linked = true; else if (!(v & 32)) { consonant = k == CONSONANT; linked = false; } was = (int)k; }
    if (from < t.size()) f(from, t.size());
}
// ---------- what a text becomes on its way to the ids ----------
struct Token { uint32_t id; V value; size_t b, e; }; typedef std::vector<Token> Tokens;
struct Piece { Norm n; bool done = false; Tokens t; };
struct Pieces {
    std::shared_ptr<const std::string> original; std::vector<Piece> in; explicit Pieces(Norm n) : original(n.o0 || n.o1 != n.whole->size() ? std::make_shared<const std::string>(n.original()) : n.whole) { in.push_back({std::move(n)}); }
    template <class F> void split(F f) { std::vector<Piece> o, was = std::move(in); in.clear(); o.reserve(was.size()); for (auto& x : was) { if (x.done) { o.push_back(std::move(x)); continue; } for (Norm& n : f(x.n)) if (n.size()) o.push_back({std::move(n)}); } in = std::move(o); }
    template <class F> void each(F f) { for (auto& x : in) if (!x.done) f(x.n); }
};
struct CharOffsets {                               // from places of bytes to places of characters
    const std::string& s; bool plain; std::vector<uint32_t> at; explicit CharOffsets(const std::string& t) : s(t), plain(ascii(t)) { if (!plain) { at.resize(s.size()); uint32_t k = 0; for (size_t i = 0; i < s.size(); ++k) { size_t b = i; decode(s.data(), i); while (b < i) at[b++] = k; } } }
    bool get(size_t i, size_t& o) const { if (i >= s.size()) return false; o = plain ? i : at[i]; return true; }
    void move(size_t& b, size_t& e) const { size_t x, y; if (!get(b, x)) return; if (get(e, y)) { b = x; e = y; return; } if (!get(e - 1, y)) y = x + 1; b = x; e = y + 1; }
};
const uint64_t NO_WORD = UINT64_MAX;
struct Encoding {
    std::vector<uint32_t> ids, types; std::vector<V> tokens; std::vector<uint64_t> words; std::vector<std::pair<size_t, size_t>> offsets; std::vector<uint32_t> special, attention; std::vector<Encoding> more; std::map<size_t, std::pair<size_t, size_t>> ranges;
    size_t size() const { return ids.size(); }
    void add(uint32_t id, const V& token, std::pair<size_t, size_t> at, uint64_t word, uint32_t type, uint32_t sp = 0, uint32_t att = 1) { ids.push_back(id); tokens.push_back(token); offsets.push_back(at); words.push_back(word); types.push_back(type); special.push_back(sp); attention.push_back(att); }
    void room(size_t n) { ids.reserve(n); types.reserve(n); tokens.reserve(n); words.reserve(n); offsets.reserve(n); special.reserve(n); attention.reserve(n); }
    void sequence(size_t i) { ranges[i] = {0, size()}; }
    std::pair<size_t, size_t> range(size_t i) const { auto f = ranges.find(i); return f == ranges.end() ? std::pair<size_t, size_t>{0, size()} : f->second; }
    Encoding part(size_t b, size_t e) const { Encoding r; auto cut = [&](auto& to, auto& from) { to.assign(from.begin() + b, from.begin() + e); }; cut(r.ids, ids); cut(r.types, types); cut(r.tokens, tokens); cut(r.words, words); cut(r.offsets, offsets); cut(r.special, special); cut(r.attention, attention); return r; }
    void truncate(size_t most, size_t stride, bool left) {
        const size_t n = size(); if (most >= n) return; if (!most) { Encoding o = std::move(*this); *this = Encoding(); more.push_back(std::move(o)); return; }
        if (stride >= most) panic("`stride` must be strictly less than `max_len=" + std::to_string(most) + "` (note that `max_len` may be shorter than the max length of the original model, as it subtracts the number of special characters");
        Encoding r; bool first = true; auto take = [&](size_t b, size_t e) { if (first) r = part(b, e); else r.more.push_back(part(b, e)); first = false; };
        if (!left) for (size_t b = 0;; b += most - stride) { const size_t e = std::min(b + most, n); take(b, e); if (e == n) break; } else for (size_t e = n;; e -= most - stride) { const size_t b = e > most ? e - most : 0; take(b, e); if (!b) break; } *this = std::move(r);
    }
    void merge(const Encoding& o, bool growing) {
        std::vector<Encoding> all; for (auto& x : more) { Encoding n = x; n.merge(o, growing); all.push_back(std::move(n)); for (auto& y : o.more) { Encoding m = x; m.merge(y, growing); all.push_back(std::move(m)); } } for (auto& y : o.more) { Encoding m = *this; m.merge(y, growing); all.push_back(std::move(m)); }
        const size_t n = size(), from = growing && !offsets.empty() ? offsets.back().second : 0; for (auto& [k, x] : o.ranges) ranges[k] = {n + x.first, n + x.second}; auto join = [](auto& a, auto& b) { a.insert(a.end(), b.begin(), b.end()); };
        join(ids, o.ids); join(types, o.types); join(tokens, o.tokens); join(words, o.words); join(special, o.special); join(attention, o.attention); for (auto& x : o.offsets) offsets.push_back({x.first + from, x.second + from}); more = std::move(all);
    }
    void pad(size_t to, uint32_t id, uint32_t type, const V& token, bool left) {
        for (auto& x : more) x.pad(to, id, type, token, left); if (size() >= to) return; const size_t n = to - size(); auto fill = [&](auto& v, auto x) { v.insert(left ? v.begin() : v.end(), n, x); };
        fill(ids, id); fill(types, type); fill(tokens, token); fill(words, NO_WORD); fill(attention, 0u); fill(special, 1u); fill(offsets, std::pair<size_t, size_t>{0, 0}); if (left) for (auto& [k, x] : ranges) x = {x.first + n, x.second + n};
    }
    bool sequence_of(size_t i, size_t& s) const { if (i > size()) return false; if (ranges.empty()) { s = 0; return true; } for (auto& [k, x] : ranges) if (i >= x.first && i < x.second) { s = k; return true; } return false; }
    bool word_tokens(uint64_t w, size_t s, size_t& b, size_t& e) const { auto r = range(s); if (r.first > r.second || r.second > size()) return false; bool any = false; for (size_t i = r.first; i < r.second && (words[i] == NO_WORD || words[i] <= w); ++i) if (words[i] == w) { if (!any) b = i; any = true; e = i + 1; } return any; }
    bool char_token(size_t at, size_t s, size_t& t) const { auto r = range(s); if (r.first > r.second || r.second > size()) return false; for (size_t i = r.first; i < r.second; ++i) if (at >= offsets[i].first && at < offsets[i].second) { t = i; return true; } return false; }
};
enum OffsetKind { BYTES_, CHARS_, NONE_ };
Encoding to_encoding(const Pieces& p, uint64_t word, uint32_t type, OffsetKind kind) {
    Encoding r; size_t n = 0; for (auto& x : p.in) { if (!x.done) fail("Split has not been tokenized, call `PreTokenizedString::tokenize` first"); n += x.t.size(); } r.room(n); static const V none = str(""); if (kind == NONE_) { for (auto& x : p.in) for (auto& t : x.t) r.add(t.id, none, {0, 0}, NO_WORD, 0); return r; }
    std::optional<CharOffsets> chars; if (kind == CHARS_) chars.emplace(*p.original); size_t i = 0;
    for (auto& x : p.in) { for (auto& t : x.t) { size_t b, e; if (x.n.original_of(t.b, t.e, b, e)) { b += x.n.o0; e += x.n.o0; } else { b = t.b; e = t.e; } if (chars) chars->move(b, e); r.add(t.id, t.value, {b, e}, word == NO_WORD ? i : word, type); } ++i; }
    return r;
}
// ---------- JSON ----------
struct J { enum K : uint8_t { NIL, BOOL, UINT, INT, NUM, STR, ARR, OBJ } k = NIL; uint32_t n = 0; size_t end = 0;     // end: where its text ends
    union { bool b; uint64_t u; int64_t i; double d; const char* s; const J* in; }; J() : u(0) {} View text() const { return View(s, n); } const J* get(View key) const { for (uint32_t x = n; x--;) if (in[2 * x].text() == key) return in + 2 * x + 1; return nullptr; } };
struct Wrong { std::string what; size_t at = SIZE_MAX; };      // what is wrong with a JSON text; at: where, when `what` does not say it
struct Doc {
    std::string src; std::deque<std::string> texts; std::vector<std::unique_ptr<J[]>> blocks; std::vector<J> stack; J top; size_t i = 0; int deep = 0;
    explicit Doc(std::string s) : src(std::move(s)) { if (const size_t ok = valid(src); ok != src.size()) { i = ok; wrong("invalid unicode code point"); } src.reserve(src.size() + 1); top = value(); space(); if (i < src.size()) wrong("trailing characters"); stack.shrink_to_fit(); }
    std::string place(size_t at) const { at = std::min(at, src.size()); size_t line = 1, from = 0; for (size_t k = 0; k < at; ++k) if (src[k] == '\n') { ++line; from = k + 1; } return " at line " + std::to_string(line) + " column " + std::to_string(at - from); }
    [[noreturn]] void wrong(const std::string& m) { throw Wrong{i >= src.size() && m.find("EOF") == std::string::npos && m.find("control") == std::string::npos ? "EOF while parsing a value" + place(src.size()) : m + place(m.find("EOF") == 0 ? src.size() : i + 1)}; }
    void space() { while (i < src.size() && (src[i] == ' ' || src[i] == '\n' || src[i] == '\t' || src[i] == '\r')) ++i; }
    void word(const char* w) { ++i; for (const char* q = w + 1; *q; ++q, ++i) { if (i >= src.size()) throw Wrong{"EOF while parsing a value" + place(src.size())}; if (src[i] != *q) wrong("expected ident"); } }
    J value() { J r = value_(); r.end = i; return r; }
    J value_() {
        space(); if (i >= src.size()) throw Wrong{"EOF while parsing a value" + place(src.size())}; J r; const char c = src[i];
        if (c == '"') return text(); if (c == 'n') { word("null"); return r; } if (c == 't' || c == 'f') { word(c == 't' ? "true" : "false"); r.k = J::BOOL; r.b = c == 't'; return r; } if (c == '-' || (c >= '0' && c <= '9')) return number();
        if (c != '[' && c != '{') wrong("expected value"); if (++deep > 127) wrong("recursion limit exceeded"); const bool map = c == '{'; const char close = map ? '}' : ']'; const size_t base = stack.size(); ++i; space(); const std::string eof = map ? "EOF while parsing an object" : "EOF while parsing a list"; auto end = [&] { if (i >= src.size()) wrong(eof); }; end();
        if (src[i] != close) for (;;) { if (map) { space(); end(); if (src[i] != '"') wrong("key must be a string"); stack.push_back(text()); space(); end(); if (src[i] != ':') wrong("expected `:`"); ++i; } J x = value(); stack.push_back(x); space(); end(); if (src[i] == ',') { ++i; space(); if (i >= src.size()) wrong("EOF while parsing a value"); if (src[i] == close) wrong("trailing comma"); } else if (src[i] == close) break; else wrong(map ? "expected `,` or `}`" : "expected `,` or `]`"); }
        ++i; --deep; const size_t n = stack.size() - base; r.k = map ? J::OBJ : J::ARR; r.n = (uint32_t)(map ? n / 2 : n); r.in = keep(stack.data() + base, n); stack.resize(base); return r;
    }
    size_t used = 0, room = 0;
    const J* keep(const J* p, size_t n) { if (blocks.empty() || used + n > room) { room = std::max<size_t>(n, 4096); used = 0; blocks.emplace_back(new J[room]); } J* to = blocks.back().get() + used; std::copy(p, p + n, to); used += n; return to; }
    J text() {
        J r; r.k = J::STR; const size_t b = ++i; size_t e = plain_run(src.data(), i, src.size()); if (e < src.size() && src[e] == '"') { r.s = src.data() + b; r.n = (uint32_t)(e - b); i = e + 1; return r; }
        std::string o; for (;;) {
            o.append(src, i, e - i); i = e; if (i >= src.size()) throw Wrong{"EOF while parsing a string" + place(src.size())}; if (src[i] == '"') { ++i; break; } if (src[i] != '\\') throw Wrong{"control character (\\u0000-\\u001F) found while parsing a string" + place(i + 1)};
            if (++i >= src.size()) throw Wrong{"EOF while parsing a string" + place(src.size())}; const char c = src[i++]; const char* const from = "\"\\/bfnrt"; const char* const at = std::strchr(from, c); if (c && at) o += "\"\\/\b\f\n\r\t"[at - from];
            else if (c == 'u') { uint32_t x = hex(); if (x >= 0xDC00 && x < 0xE000) { --i; wrong("lone leading surrogate in hex escape"); } if (x >= 0xD800 && x < 0xDC00) { if (src.compare(i, 2, "\\u")) { wrong("unexpected end of hex escape"); } i += 2; const uint32_t y = hex(); if (y < 0xDC00 || y >= 0xE000) { --i; wrong("lone leading surrogate in hex escape"); } x = 0x10000 + ((x - 0xD800) << 10) + (y - 0xDC00); } put(o, x); }
            else { --i; wrong("invalid escape"); } e = plain_run(src.data(), i, src.size()); }
        texts.push_back(std::move(o)); r.s = texts.back().data(); r.n = (uint32_t)texts.back().size(); return r;
    }
    uint32_t hex() { uint32_t r = 0; for (int k = 0; k < 4; ++k, ++i) { if (i >= src.size()) throw Wrong{"EOF while parsing a string" + place(src.size())}; const char c = src[i]; if (!std::isxdigit((unsigned char)c)) wrong("invalid escape"); r = r * 16 + (c <= '9' ? c - '0' : (c | 32) - 'a' + 10); } return r; }
    J number() {                                       // as serde_json, whose quick way is not always the nearest double
        const bool neg = src[i] == '-'; i += neg; auto digit = [&] { return i < src.size() && src[i] >= '0' && src[i] <= '9'; }; if (!digit()) wrong("invalid number"); uint64_t m = 0; int exp = 0; bool whole = true, full = false; J r; auto fits = [&] { const uint64_t d = src[i] - '0'; if (full || m > (UINT64_MAX - d) / 10) full = true; else m = m * 10 + d; return !full; };
        if (src[i] == '0') { ++i; if (digit()) wrong("invalid number"); } else for (; digit(); ++i) if (!fits()) { ++exp; whole = false; }
        if (i < src.size() && src[i] == '.') { ++i; whole = full = false; if (!digit()) wrong("invalid number"); for (; digit(); ++i) if (fits()) --exp; }
        if (i < src.size() && (src[i] | 32) == 'e') { ++i; whole = false; bool down = false; if (i < src.size() && (src[i] == '+' || src[i] == '-')) down = src[i++] == '-'; if (!digit()) wrong("invalid number"); int64_t x = 0; for (; digit(); ++i) x = std::min<int64_t>(x * 10 + (src[i] - '0'), 1000000000); exp += (int)(down ? -x : x); }
        if (whole) { if (!neg) { r.k = J::UINT; r.u = m; return r; } if (m && m <= (uint64_t)INT64_MAX + 1) { r.k = J::INT; r.i = (int64_t)(0 - m); return r; } r.k = J::NUM; r.d = -(double)m; return r; }
        static const std::vector<double> TEN = [] { std::vector<double> t; for (int k = 0; k < 309; ++k) t.push_back(std::strtod(("1e" + std::to_string(k)).c_str(), nullptr)); return t; }(); double d = (double)m;
        for (;;) { const int a = exp < 0 ? -exp : exp; if (a < 309) { if (exp >= 0) { d *= TEN[a]; if (std::isinf(d)) wrong("number out of range"); } else d /= TEN[a]; break; } if (d == 0) break; if (exp >= 0) wrong("number out of range"); d /= 1e308; exp += 308; } r.k = J::NUM; r.d = neg ? -d : d; return r;
    }
};
// The digits of a number, the fewest that give it back, and the place of its point after the first one
template <class T> std::string digits_of(T v, int& point) { char q[64]; auto e = std::to_chars(q, q + 64, v, std::chars_format::scientific).ptr; std::string s(q, e), d; size_t x = s.find('e'); point = std::stoi(s.substr(x + 1)) + 1; for (char c : s.substr(0, x)) if (c != '.') d += c; while (d.size() > 1 && d.back() == '0') d.pop_back(); return d; }
std::string laid_out(const std::string& d, int p) { const int n = (int)d.size(); if (p >= n) return d + std::string(p - n, '0'); if (p > 0) return d.substr(0, p) + "." + d.substr(p); return "0." + std::string(-p, '0') + d; }
template <class T> std::string json_number(T v) { if (!std::isfinite(v)) return "null"; if (v == 0) return std::signbit(v) ? "-0.0" : "0.0"; const std::string sign = v < 0 ? "-" : ""; int p; std::string d = digits_of(std::abs(v), p); const int most = sizeof(T) == 8 ? 16 : 13, least = sizeof(T) == 8 ? -5 : -6, n = (int)d.size(); if (n <= p && p <= most) return sign + laid_out(d, p) + ".0"; if (p > least && p <= most) return sign + laid_out(d, p); return sign + d[0] + (n > 1 ? "." + d.substr(1) : "") + "e" + std::to_string(p - 1); }
std::string rust_number(double v) { if (std::isnan(v)) return "NaN"; if (std::isinf(v)) return v < 0 ? "-inf" : "inf"; if (v == 0) return std::signbit(v) ? "-0" : "0"; int p; std::string d = digits_of(std::abs(v), p); return (v < 0 ? "-" : "") + laid_out(d, p); }
void quoted_json(std::string& o, View s) { o += '"'; for (size_t i = 0;;) { size_t e = plain_run(s.data(), i, s.size()); o += s.substr(i, e - i); if (e >= s.size()) break; const unsigned char c = s[e]; const char* const from = "\"\\\b\f\n\r\t"; if (const char* at = c ? std::strchr(from, c) : nullptr) { o += '\\'; o += "\"\\bfnrt"[at - from]; } else { char q[8]; std::snprintf(q, 8, "\\u%04x", c); o += q; } i = e + 1; } o += '"'; }
// Writes JSON, or what repr() and str() of the original show
struct Writer {
    enum Mode { JSON, PRETTY, REPR, STR } mode; std::string o; std::vector<char> any; int level = 0; std::vector<size_t> counts; explicit Writer(Mode m) : mode(m), counts(200) {}
    bool py() const { return mode >= REPR; } size_t most() const { return mode == STR ? 6 : 100; }
    void line() { if (mode == PRETTY) { o += '\n'; o.append(2 * any.size(), ' '); } }
    void open(char c) { o += c; if (py()) { level = std::min(mode == STR ? 19 : 199, level + 1); counts[level] = 0; } else any.push_back(0); }
    void close(char c) { if (py()) { counts[level] = 0; level = std::max(0, level - 1); } else { const bool had = any.back(); any.pop_back(); if (had) line(); } o += c; }
    void sep() { if (any.back()) o += ','; any.back() = 1; line(); }
    template <class F> void item(char opener, F f) { if (!py()) { sep(); f(); return; } const size_t n = ++counts[level]; if (n < most()) { if (o.back() != opener) o += ", "; f(); } else if (n == most()) o += ", ..."; }
    void colon() { o += py() ? ":" : mode == PRETTY ? ": " : ":"; }
    template <class F> void key(View k, F f) { item('{', [&] { text(k); colon(); f(); }); }
    template <class F> void structure(const char* name, bool tagged, F f) { if (py()) { o += name; open('('); } else { open('{'); if (tagged) field("type", [&] { text(name); }); } f(); close(py() ? ')' : '}'); }
    template <class F> void field(const char* k, F f) { if (py()) { if (o.back() != '(') o += ", "; o += k; o += '='; } else { sep(); quoted_json(o, k); colon(); } f(); }
    template <class F> void variant(const char* name, F f) { if (py()) { o += name; o += '('; f(); o += ')'; } else { open('{'); sep(); quoted_json(o, name); colon(); f(); close('}'); } }
    void unit(const char* name) { if (py()) o += name; else quoted_json(o, name); }
    void text(View s) { if (!py()) quoted_json(o, s); else { o += '"'; if (mode == STR && s.size() > 100) { if ((s[100] & 0xC0) == 0x80) { size_t b = 100; while ((s[b] & 0xC0) == 0x80) --b; size_t e = 101; while (e < s.size() && (s[e] & 0xC0) == 0x80) ++e; panic("end byte index 100 is not a char boundary; it is inside '" + std::string(s.substr(b, e - b)) + "' (bytes " + std::to_string(b) + ".." + std::to_string(e) + " of string)"); } o += s.substr(0, 100); o += "..."; } else o += s; o += '"'; } }
    void number(uint64_t n) { o += std::to_string(n); } void real(double d) { o += py() ? rust_number(d) : json_number(d); } void real32(float d) { o += py() ? rust_number(d) : json_number(d); } void boolean(bool b) { o += py() ? b ? "True" : "False" : b ? "true" : "false"; } void nil() { o += py() ? "None" : "null"; }
};
[[noreturn]] void wrong_json(const std::string& m) { throw Wrong{m}; }
std::string kind_of(const J& j) { switch (j.k) { case J::NIL: return "null"; case J::BOOL: return std::string("boolean `") + (j.b ? "true" : "false") + "`"; case J::UINT: return "integer `" + std::to_string(j.u) + "`"; case J::INT: return "integer `" + std::to_string(j.i) + "`"; case J::NUM: return "floating point `" + rust_number(j.d) + (j.d == std::floor(j.d) ? ".0`" : "`"); case J::STR: { std::string o = "string "; quoted_json(o, j.text()); return o; } case J::ARR: return "sequence"; default: return "map"; } }
[[noreturn]] void not_a(const J& j, const char* want) { throw Wrong{"invalid type: " + kind_of(j) + ", expected " + want, j.end}; }
std::string j_text(const J& j) { if (j.k != J::STR) not_a(j, "a string"); return std::string(j.text()); }
bool j_bool(const J& j) { if (j.k != J::BOOL) not_a(j, "a boolean"); return j.b; }
uint64_t j_uint(const J& j, const char* type = "usize") { if (j.k == J::UINT && (*type != 'u' || type[1] != '3' || j.u <= UINT32_MAX)) return j.u; if (j.k == J::UINT || j.k == J::INT) throw Wrong{"invalid value: " + kind_of(j) + ", expected " + type, j.end}; not_a(j, type); }
double j_real(const J& j) { if (j.k == J::UINT) return (double)j.u; if (j.k == J::INT) return (double)j.i; if (j.k != J::NUM) not_a(j, "f64"); return j.d; }
const J& j_need(const J& j, const char* name) { if (j.k != J::OBJ) not_a(j, "a map"); const J* x = j.get(name); if (!x) throw Wrong{std::string("missing field `") + name + "`", j.end}; return *x; }
int j_choice(const J& j, std::initializer_list<const char*> all) { const std::string s = j_text(j); int i = 0; std::string names; for (auto x : all) { if (s == x) return i; names += (i ? ", `" : "`") + std::string(x) + "`"; ++i; } throw Wrong{"unknown variant `" + s + "`, expected " + (i > 2 ? "one of " : "") + (i == 2 ? names.replace(names.find(", "), 2, " or ") : names), j.end}; }
// ---------- models ----------
struct Pairs {                                     // two numbers -> two numbers
    struct E { uint64_t k = UINT64_MAX; uint32_t a = 0, b = 0; }; std::vector<E> t; size_t n = 0, mask = 0; static size_t mix(uint64_t k) { k *= 0x9E3779B97F4A7C15ull; return (size_t)(k ^ k >> 32); }
    void room(size_t m) { size_t c = 16; while (c < 2 * m) c *= 2; if (c <= t.size()) return; std::vector<E> old(c); old.swap(t); mask = c - 1; for (auto& x : old) if (x.k != UINT64_MAX) *slot(x.k) = x; }
    E* slot(uint64_t k) { size_t i = mix(k) & mask; while (t[i].k != k && t[i].k != UINT64_MAX) i = (i + 1) & mask; return &t[i]; }
    void put(uint64_t k, uint32_t a, uint32_t b) { room(n + 1); E* e = slot(k); n += e->k == UINT64_MAX; *e = {k, a, b}; }
    const E* get(uint64_t k) const { if (!n) return nullptr; for (size_t i = mix(k) & mask;; i = (i + 1) & mask) { if (t[i].k == k) return &t[i]; if (t[i].k == UINT64_MAX) return nullptr; } }
};
struct Vocab {                                     // tokens -> numbers and back; the last of equal tokens counts
    struct E { V s; uint32_t id; }; std::vector<E> e; std::vector<std::pair<uint32_t, uint32_t>> t; size_t mask = 0; std::vector<uint32_t> dense; std::unordered_map<uint32_t, uint32_t> sparse; bool ready = false; uint32_t most = 0;
    static View view(const V& v) { return v.as<StrObj>()->s; } static uint32_t hash(View s) { return (uint32_t)std::hash<View>()(s); }
    void room(size_t n) { size_t c = 16; while (c < 2 * n) c *= 2; if (c <= t.size()) return; std::vector<std::pair<uint32_t, uint32_t>> old(c, {0, UINT32_MAX}); old.swap(t); mask = c - 1; for (auto& x : old) if (x.second != UINT32_MAX) { size_t i = x.first & mask; while (t[i].second != UINT32_MAX) i = (i + 1) & mask; t[i] = x; } e.reserve(n); }
    const E* get(View s) const { if (e.empty()) return nullptr; const uint32_t h = hash(s); for (size_t i = h & mask;; i = (i + 1) & mask) { if (t[i].second == UINT32_MAX) return nullptr; if (t[i].first == h && view(e[t[i].second].s) == s) return &e[t[i].second]; } }
    void put(const V& s, uint32_t id) { room(e.size() + 1); ready = false; if (auto x = get(view(s))) { const_cast<E*>(x)->id = id; return; } const uint32_t h = hash(view(s)); size_t i = h & mask; while (t[i].second != UINT32_MAX) i = (i + 1) & mask; t[i] = {h, (uint32_t)e.size()}; e.push_back({s, id}); }
    void back() { if (ready) return; most = 0; for (auto& x : e) most = std::max(most, x.id); dense.clear(); sparse.clear(); if (most < 4 * e.size() + 4096) { dense.assign((size_t)most + 1, UINT32_MAX); for (size_t i = 0; i < e.size(); ++i) dense[e[i].id] = (uint32_t)i; } else for (size_t i = 0; i < e.size(); ++i) sparse[e[i].id] = (uint32_t)i; ready = true; }
    const V* token(uint32_t id) { back(); if (!dense.empty()) return id < dense.size() && dense[id] != UINT32_MAX ? &e[dense[id]].s : nullptr; auto f = sparse.find(id); return f == sparse.end() ? nullptr : &e[f->second].s; }
    std::vector<const E*> ordered() { back(); std::vector<const E*> r; for (auto& x : e) { const V* s = token(x.id); if (s && s->o == x.s.o) r.push_back(&x); } std::sort(r.begin(), r.end(), [](auto x, auto y) { return x->id < y->id; }); return r; }
};
struct ViewHash { using is_transparent = void; size_t operator()(View s) const { return std::hash<View>()(s); } };
enum ModelKind { BPE, WORDPIECE, WORDLEVEL, UNIGRAM }; const char* const MODELS[] = {"BPE", "WordPiece", "WordLevel", "Unigram"}; typedef std::vector<std::pair<std::string, std::string>> MergeList;
std::mt19937_64& dice() { static std::mt19937_64 r{std::random_device{}()}; return r; }
double chance() { return (double)(dice()() >> 11) / 9007199254740992.0; }
struct Model {
    ModelKind kind; Vocab v; std::unordered_map<std::string, Tokens, ViewHash, std::equal_to<>> cache; size_t capacity = 10000; explicit Model(ModelKind k) : kind(k) {}
    std::optional<float> dropout; std::optional<std::string> unk, prefix, suffix; bool fuse = false, fallback = false, whole = false; Pairs merges;      // BPE; unk and prefix also of the others
    size_t most_chars = 100; std::vector<std::pair<V, double>> list; std::optional<uint64_t> unk_id, nbest; std::optional<double> alpha; double least = INFINITY; Pairs trie; uint32_t nodes = 1;      // Unigram: (node << 8 | byte) -> node, its token + 1
    bool has_cache() const { return kind == BPE || kind == UNIGRAM; }
    size_t size() const { return kind == UNIGRAM ? list.size() : v.e.size(); }
    const V* token(uint64_t id) { if (kind != UNIGRAM) return id > UINT32_MAX ? nullptr : v.token((uint32_t)id); return id < list.size() ? &list[id].first : nullptr; }
    void set_merges(const MergeList& m) {
        if (dropout && !(*dropout >= 0 && *dropout <= 1)) fail("Dropout should be between 0 and 1, inclusive"); size_t longest = 0; for (auto& x : v.e) longest = std::max(longest, Vocab::view(x.s).size()); merges.room(m.size()); const size_t cut = prefix ? prefix->size() : 0; uint32_t rank = 0; std::string both;
        auto need = [&](const std::string& s) { auto x = v.get(s); if (!x) fail("Token `" + s + "` out of vocabulary"); return x->id; };
        for (auto& [x, y] : m) { const uint32_t a = need(x), b = need(y); if (y.size() < cut) panic("range start index " + std::to_string(cut) + " out of range for slice of length " + std::to_string(y.size())); both = x; both.append(y, cut); if (both.size() > longest) panic("range end index " + std::to_string(both.size()) + " out of range for slice of length " + std::to_string(longest)); merges.put((uint64_t)a << 32 | b, rank++, need(both)); }
    }
    void set_list() {
        if (unk_id) { if (list.empty()) fail("The vocabulary is empty but at least <unk> is needed"); if (*unk_id >= list.size()) fail("The `unk_id` is larger than vocabulary size"); } v.room(list.size()); size_t bytes = 0; for (auto& x : list) bytes += Vocab::view(x.first).size(); trie.room(bytes / 2);
        for (size_t i = 0; i < list.size(); ++i) { v.put(list[i].first, (uint32_t)i); if (list[i].second < least) least = list[i].second; uint32_t at = 0; Pairs::E* e = nullptr; for (unsigned char c : Vocab::view(list[i].first)) { trie.room(trie.n + 1); e = trie.slot((uint64_t)at << 8 | c); if (e->k == UINT64_MAX) { *e = {(uint64_t)at << 8 | c, nodes++, 0}; ++trie.n; } at = e->a; } if (e) e->b = (uint32_t)i + 1; }
    }
    struct Symbol { uint32_t id; int prev, next; size_t n; };
    uint32_t unk_of() { auto x = v.get(*unk); if (!x) fail("Unk token `" + *unk + "` not found in the vocabulary"); return x->id; }
    Tokens bpe(View s) {
        std::vector<Symbol> w; w.reserve(s.size()); auto add = [&](uint32_t id, size_t n) { const int k = (int)w.size(); if (k) w.back().next = k; w.push_back({id, k - 1, -1, n}); }; bool pending = false; uint32_t pid = 0; size_t pn = 0; std::string t;
        for (size_t i = 0; i < s.size();) {
            const size_t b = i; decode(s.data(), i); const size_t n = i - b; View p = s.substr(b, n); if ((b && prefix) || (i == s.size() && suffix)) { t.clear(); if (b && prefix) t += *prefix; t += p; if (i == s.size() && suffix) t += *suffix; p = t; }
            if (auto x = v.get(p)) { if (pending) add(pid, pn); pending = false; add(x->id, n); continue; }
            if (fallback) { std::vector<uint32_t> ids; for (unsigned char c : p) { char q[8]; std::snprintf(q, 8, "<0x%02X>", c); if (auto x = v.get(q)) ids.push_back(x->id); else { ids.clear(); break; } } if (!ids.empty()) { for (uint32_t x : ids) add(x, 1); continue; } }
            if (unk) { if (pending && fuse) pn += n; else { if (pending) add(pid, pn); pid = unk_of(); pn = n; pending = true; } } }
        if (pending) add(pid, pn); merge(w); Tokens o; size_t at = 0; for (auto& x : w) if (x.n) { o.push_back({x.id, *v.token(x.id), at, at + x.n}); at += x.n; } return o;
    }
    void merge(std::vector<Symbol>& w) {
        struct M { uint32_t rank, id; int at; bool operator<(const M& o) const { return rank != o.rank ? rank > o.rank : at > o.at; } }; std::vector<M> q, skip; q.reserve(w.size()); auto find = [&](uint32_t a, uint32_t b) { return merges.get((uint64_t)a << 32 | b); }; auto push = [&](M m) { q.push_back(m); std::push_heap(q.begin(), q.end()); };
        for (size_t i = 0; i + 1 < w.size(); ++i) if (auto m = find(w[i].id, w[i + 1].id)) q.push_back({m->a, m->b, (int)i}); std::make_heap(q.begin(), q.end());
        while (!q.empty()) {
            std::pop_heap(q.begin(), q.end()); const M top = q.back(); q.pop_back(); if (dropout && (float)chance() < *dropout) { skip.push_back(top); continue; } for (auto& x : skip) push(x); skip.clear();
            Symbol& x = w[top.at]; if (!x.n || x.next < 0) continue; const Symbol right = w[x.next]; auto m = find(x.id, right.id); if (!m || m->b != top.id) continue; w[x.next].n = 0; x.id = top.id; x.n += right.n; x.next = right.next; if (right.next >= 0) w[right.next].prev = top.at;
            if (x.prev >= 0) if (auto p = find(w[x.prev].id, x.id)) push({p->a, p->b, x.prev}); if (x.next >= 0) if (auto p = find(x.id, w[x.next].id)) push({p->a, p->b, top.at}); }
    }
    Tokens wordpiece(View s) {
        auto unknown = [&]() -> Tokens { auto x = v.get(*unk); if (!x) fail("WordPiece error: Missing [UNK] token from the vocabulary"); return {{x->id, x->s, 0, s.size()}}; }; if (s.size() > most_chars && chars_in(s) > most_chars) return unknown(); Tokens o; std::string t;
        for (size_t b = 0; b < s.size();) { const Vocab::E* x = nullptr; size_t e = s.size(); View p = s.substr(b); if (b) { t = *prefix; t += p; p = t; } for (; b < e;) { if ((x = v.get(p))) break; const size_t k = before(p.data(), p.size()); e -= std::min(e, p.size() - k); p.remove_suffix(p.size() - k); } if (!x) return unknown(); o.push_back({x->id, x->s, b, e}); b = e; } return o;
    }
    uint64_t need_unk() { if (!unk_id) fail("Encountered an unknown token but `unk_id` is missing"); return *unk_id; }
    template <class F> void starting(View s, size_t at, F f) { uint32_t node = 0; for (size_t i = at; i < s.size(); ++i) { auto e = trie.get((uint64_t)node << 8 | (unsigned char)s[i]); if (!e) return; node = e->a; if (e->b) f(i + 1, e->b - 1); } }
    typedef std::vector<std::pair<size_t, size_t>> Cuts;
    Cuts best(View s) {
        struct N { uint64_t id = 0; double score = 0; size_t from = SIZE_MAX; }; std::vector<N> w(s.size() + 1); const double unknown = least - 10.0;
        for (size_t i = 0; i < s.size();) { size_t next = i; decode(s.data(), next); const double here = w[i].score; bool single = false; auto offer = [&](size_t e, double x, auto id) { N& n = w[e]; if (n.from == SIZE_MAX || x > n.score) { n.score = x; n.from = i; n.id = id(); } }; starting(s, i, [&](size_t e, uint32_t id) { offer(e, list[id].second + here, [&] { return id; }); single |= e == next; }); if (!single) offer(next, unknown + here, [&] { return need_unk(); }); i = next; }
        Cuts r; bool joined = false; for (size_t e = s.size(); e;) { const size_t b = w[e].from; const bool u = unk_id && w[e].id == *unk_id; if (u && joined) r.back().first = b; else r.push_back({b, e}); joined = u; e = b; } std::reverse(r.begin(), r.end()); return r;
    }
    struct Node { uint64_t id; size_t at, n; double score, back; int prev; }; Cuts drawn(View s);
    Tokens unigram(View s) {
        Cuts c = alpha && *alpha != 0 ? drawn(s) : best(s); Tokens o;
        for (auto& [b, e] : c) {
            View p = s.substr(b, e - b); if (auto x = v.get(p)) { o.push_back({x->id, x->s, b, e}); continue; }
            if (fallback) { Tokens bytes; for (unsigned char k : p) { char q[8]; std::snprintf(q, 8, "<0x%02X>", k); auto x = v.get(q); if (!x) { bytes.clear(); break; } bytes.push_back({x->id, x->s, b, e}); } if (!bytes.empty()) { o.insert(o.end(), bytes.begin(), bytes.end()); continue; } } o.push_back({(uint32_t)need_unk(), str(std::string(p)), b, e}); }
        return o;
    }
    Tokens tokenize(View s) {
        if (kind == WORDLEVEL) { auto x = v.get(s); if (!x) x = v.get(*unk); if (!x) fail("WordLevel error: Missing [UNK] token from the vocabulary"); return {{x->id, x->s, 0, s.size()}}; } if (kind == WORDPIECE) return wordpiece(s); if (s.empty()) return {};
        if (kind == BPE ? dropout && *dropout != 0 : alpha && *alpha != 0) return kind == BPE ? bpe(s) : unigram(s); if (kind == BPE && whole) if (auto x = v.get(s)) return {{x->id, x->s, 0, s.size()}}; if (s.size() >= 256) return kind == BPE ? bpe(s) : unigram(s);
        if (auto f = cache.find(s); f != cache.end()) return f->second; Tokens t = kind == BPE ? bpe(s) : unigram(s); if (cache.size() < capacity) cache.emplace(std::string(s), t); return t;
    }
    void write(Writer& w);
};
double log_sum(double x, double y, bool first) { if (first) return y; const double lo = std::min(x, y), hi = std::max(x, y); return hi > lo + 50.0 ? hi : hi + std::log(std::exp(lo - hi) + 1.0); }
size_t weighted(const std::vector<double>& p) { double all = 0; for (double x : p) all += x; double at = chance() * all; for (size_t i = 0; i < p.size(); ++i) { if (at < p[i]) return i; at -= p[i]; } return p.size() - 1; }
Model::Cuts Model::drawn(View s) {                 // one of the ways to cut s, by chance
    std::vector<Node> n{{UINT64_MAX - 1, 0, 0, 0, 0, -1}, {UINT64_MAX, s.size(), 0, 0, 0, -1}}; std::vector<std::vector<int>> begin(s.size() + 1), end(s.size() + 1); begin[s.size()].push_back(1); end[0].push_back(0); auto add = [&](size_t at, size_t len, double score, uint64_t id) { begin[at].push_back((int)n.size()); end[at + len].push_back((int)n.size()); n.push_back({id, at, len, score, 0, -1}); };
    for (size_t i = 0; i < s.size();) { size_t next = i; decode(s.data(), next); bool single = false; starting(s, i, [&](size_t e, uint32_t id) { add(i, e - i, list[id].second, id); single |= e == next; }); if (!single && unk_id) add(i, next - i, least - 10.0, *unk_id); i = next; }
    auto viterbi = [&]() -> std::vector<int> { for (size_t i = 0; i <= s.size();) { if (begin[i].empty()) return {}; for (int r : begin[i]) { n[r].prev = -1; double top = 0; for (int l : end[i]) if (double x = n[l].back + n[r].score; n[r].prev < 0 || x > top) { n[r].prev = l; top = x; } if (n[r].prev < 0) return {}; n[r].back = top; } if (i == s.size()) break; decode(s.data(), i); } std::vector<int> o; for (int k = n[1].prev; n[k].prev >= 0; k = n[k].prev) o.push_back(k); std::reverse(o.begin(), o.end()); return o; };
    std::vector<int> path;
    if (nbest && *nbest > 0) {
        struct Hyp { int node, next; double f, g; }; std::vector<Hyp> all; auto less = [&](int a, int b) { return all[a].f < all[b].f; }; std::vector<int> heap; std::vector<std::vector<int>> found; const auto first = viterbi();
        if (*nbest == 1) found.push_back(first); else { all.push_back({1, -1, 0, 0}); heap.push_back(0); while (!heap.empty() && found.size() < *nbest) { std::pop_heap(heap.begin(), heap.end(), less); const int top = heap.back(); heap.pop_back(); const Hyp h = all[top]; if (!h.node) { std::vector<int> p; for (int k = h.next; all[k].next >= 0; k = all[k].next) p.push_back(all[k].node); found.push_back(p); continue; } for (int l : end[n[h.node].at]) { all.push_back({l, top, n[l].back + h.g, n[l].score + h.g}); heap.push_back((int)all.size() - 1); std::push_heap(heap.begin(), heap.end(), less); } if (heap.size() > 100000) { std::sort(heap.begin(), heap.end(), [&](int a, int b) { return less(b, a); }); heap.resize((size_t)std::min<uint64_t>(512, *nbest * 10)); std::make_heap(heap.begin(), heap.end(), less); } } }
        if (found.empty()) path = first; else { std::vector<double> p; double sum = 0; for (auto& f : found) { double x = 0; for (int k : f) x += n[k].score; p.push_back(std::exp(*alpha * x)); sum += p.back(); } path = found[sum > 0 && std::isfinite(sum) ? weighted(p) : 0]; }
    } else {
        std::vector<double> a(n.size()); for (size_t i = 0; i <= s.size(); ++i) for (int r : begin[i]) for (int l : end[i]) a[r] = log_sum(a[r], *alpha * (n[l].score + a[l]), l == end[i][0]);
        double z = a[1]; for (int k = 1;;) { std::vector<double> p; for (int l : end[n[k].at]) p.push_back(std::exp(a[l] + *alpha * n[l].score - z)); if (p.empty()) panic("called `Result::unwrap()` on an `Err` value: InvalidInput"); k = end[n[k].at][weighted(p)]; if (!k) break; z = a[k]; path.push_back(k); } std::reverse(path.begin(), path.end()); }
    Cuts r; bool joined = false; for (int k : path) { const bool u = n[k].id == need_unk(); if (u && joined) r.back().second = n[k].at + n[k].n; else r.push_back({n[k].at, n[k].at + n[k].n}); joined = u; } return r;
}
void Model::write(Writer& w) {
    auto maybe = [&](const char* k, const std::optional<std::string>& s) { w.field(k, [&] { if (s) w.text(*s); else w.nil(); }); }; auto vocab = [&] { w.field("vocab", [&] { w.open('{'); for (auto x : v.ordered()) w.key(Vocab::view(x->s), [&] { w.number(x->id); }); w.close('}'); }); };
    w.structure(MODELS[kind], true, [&] {
        if (kind == WORDLEVEL) { vocab(); maybe("unk_token", unk); } else if (kind == WORDPIECE) { maybe("unk_token", unk); maybe("continuing_subword_prefix", prefix); w.field("max_input_chars_per_word", [&] { w.number(most_chars); }); vocab(); }
        else if (kind == UNIGRAM) { w.field("unk_id", [&] { if (unk_id) w.number(*unk_id); else w.nil(); }); w.field("vocab", [&] { w.open('['); for (auto& x : list) w.item('[', [&] { const char o = w.py() ? '(' : '['; w.open(o); w.item(o, [&] { w.text(Vocab::view(x.first)); }); w.item(o, [&] { w.real(x.second); }); w.close(w.py() ? ')' : ']'); }); w.close(']'); }); w.field("byte_fallback", [&] { w.boolean(fallback); }); }
        else {
            w.field("dropout", [&] { if (dropout) w.real32(*dropout); else w.nil(); }); maybe("unk_token", unk); maybe("continuing_subword_prefix", prefix); maybe("end_of_word_suffix", suffix); w.field("fuse_unk", [&] { w.boolean(fuse); }); w.field("byte_fallback", [&] { w.boolean(fallback); }); w.field("ignore_merges", [&] { w.boolean(whole); }); vocab();
            std::vector<const Pairs::E*> m; for (auto& x : merges.t) if (x.k != UINT64_MAX) m.push_back(&x); std::sort(m.begin(), m.end(), [](auto x, auto y) { return x->a < y->a; }); w.field("merges", [&] { w.open('['); for (auto x : m) w.item('[', [&] { const char o = w.py() ? '(' : '['; w.open(o); w.item(o, [&] { w.text(Vocab::view(*v.token((uint32_t)(x->k >> 32)))); }); w.item(o, [&] { w.text(Vocab::view(*v.token((uint32_t)x->k))); }); w.close(w.py() ? ')' : ']'); }); w.close(']'); }); }
    });
}
std::string_view line_of(View t, size_t& i) { size_t e = t.find('\n', i); View r = t.substr(i, e == View::npos ? View::npos : e - i); i = e == View::npos ? t.size() : e + 1; if (!r.empty() && r.back() == '\r' && e != View::npos) r.remove_suffix(1); return r; }
void add_merge(MergeList& m, View line, size_t& rank) { if (!line.compare(0, 8, "#version")) return; ++rank; const size_t s = line.find(' '); if (s == View::npos || line.find(' ', s + 1) != View::npos) fail("Merges text file invalid at line " + std::to_string(rank)); m.push_back({std::string(line.substr(0, s)), std::string(line.substr(s + 1))}); }
std::shared_ptr<Model> model_from(const J& j0, bool untagged = true) {
    const J* j = &j0; if (j->k != J::OBJ) wrong_json("data did not match any variant of untagged enum ModelUntagged"); const J* t = j->get("type"); int k = -1; if (t && t->k == J::STR) for (int i = 0; i < 4; ++i) if (t->text() == MODELS[i]) k = i;
    if (k < 0) { if (untagged) { for (int i = 0; i < 4; ++i) { const J* x = j->get("vocab"); if (t && t->k != J::NIL) break; if (!x) break; if (i == BPE ? !j->get("merges") || x->k != J::OBJ : i == WORDPIECE ? !j->get("unk_token") || !j->get("continuing_subword_prefix") || !j->get("max_input_chars_per_word") || x->k != J::OBJ : i == WORDLEVEL ? !j->get("unk_token") || x->k != J::OBJ : x->k != J::ARR) continue; k = i; break; } } if (k < 0) wrong_json("data did not match any variant of untagged enum ModelUntagged"); }
    auto m = std::make_shared<Model>((ModelKind)k); auto given = [&](const char* n) { const J* x = j->get(n); return x && x->k != J::NIL ? x : nullptr; };
    if (k != UNIGRAM) { const J* x = j->get("vocab"); if (!x) { if (k == BPE) wrong_json("Missing vocab/merges"); wrong_json("missing field `vocab`"); } if (x->k != J::OBJ) not_a(*x, "a map"); m->v.room(x->n); for (uint32_t i = 0; i < x->n; ++i) m->v.put(str(std::string(x->in[2 * i].text())), (uint32_t)j_uint(x->in[2 * i + 1], "u32")); }
    if (k == BPE) {
        if (auto x = given("dropout")) m->dropout = (float)j_real(*x); if (auto x = given("unk_token")) m->unk = j_text(*x); if (auto x = given("continuing_subword_prefix")) m->prefix = j_text(*x); if (auto x = given("end_of_word_suffix")) m->suffix = j_text(*x); if (auto x = given("fuse_unk")) m->fuse = j_bool(*x); if (auto x = given("byte_fallback")) m->fallback = j_bool(*x); if (auto x = given("ignore_merges")) m->whole = j_bool(*x);
        const J* x = j->get("merges"); if (!x) wrong_json("Missing vocab/merges"); const char* const no = "data did not match any variant of untagged enum MergeType"; if (x->k != J::ARR) wrong_json(no); MergeList l; l.reserve(x->n); size_t rank = 0; const bool legacy = x->n && x->in[0].k == J::STR; for (uint32_t i = 0; i < x->n; ++i) { const J& y = x->in[i]; if (legacy) { if (y.k != J::STR) wrong_json(no); add_merge(l, y.text(), rank); } else { if (y.k != J::ARR || y.n != 2 || y.in[0].k != J::STR || y.in[1].k != J::STR) wrong_json(no); l.push_back({std::string(y.in[0].text()), std::string(y.in[1].text())}); } } m->set_merges(l);
    } else if (k == UNIGRAM) {
        if (auto x = given("unk_id")) m->unk_id = j_uint(*x); if (auto x = j->get("byte_fallback")) m->fallback = j_bool(*x); const J* x = j->get("vocab"); if (!x) wrong_json("Missing vocab"); if (x->k != J::ARR) not_a(*x, "a sequence"); for (uint32_t i = 0; i < x->n; ++i) { const J& y = x->in[i]; if (y.k != J::ARR) not_a(y, "a tuple of size 2"); if (y.n != 2) wrong_json("invalid length " + std::to_string(y.n) + ", expected a tuple of size 2"); m->list.push_back({str(j_text(y.in[0])), j_real(y.in[1])}); } m->set_list();
    } else { m->unk = j_text(j_need(*j, "unk_token")); if (k == WORDPIECE) { m->prefix = j_text(j_need(*j, "continuing_subword_prefix")); m->most_chars = (size_t)j_uint(j_need(*j, "max_input_chars_per_word")); } }
    return m;
}
// ---------- normalizers, pre-tokenizers, post-processors, decoders ----------
enum Family { NORMALIZER, PRE_TOKENIZER, POST_PROCESSOR, DECODER };
enum Kind : int { N_BERT, N_STRIP, N_ACCENTS, N_NFC, N_NFD, N_NFKC, N_NFKD, N_SEQUENCE, N_LOWER, N_NMT, N_PRECOMPILED, N_REPLACE, N_PREPEND, N_BYTES, P_BERT, P_BYTES, P_DELIMITER, P_METASPACE, P_WHITESPACE, P_SEQUENCE, P_SPLIT, P_PUNCTUATION, P_WHITESPACE_SPLIT, P_DIGITS, P_SCRIPTS, P_FIXED,
    O_ROBERTA, O_BERT, O_BYTES, O_TEMPLATE, O_SEQUENCE, D_BPE, D_BYTES, D_WORDPIECE, D_METASPACE, D_CTC, D_SEQUENCE, D_REPLACE, D_FUSE, D_STRIP, D_FALLBACK, CUSTOM };
// kind of a field: b bool, o bool or None, s text, c character, u number, t (text, number), p pattern, e behavior, m scheme of Metaspace, L list, 6 base 64, T template, K special tokens; then what stands for a missing one, if it may be missing
struct Field { const char* name; char kind; const char* none = nullptr; };
struct Type { Family family; const char *tag, *name; bool strict; std::vector<Field> fields; };      // strict: the JSON must say the name, also where the original tries each type in turn
const std::vector<Type>& types() {
    static const std::vector<Type> t = {
        {NORMALIZER, "Bert", "BertNormalizer", false, {{"clean_text", 'b'}, {"handle_chinese_chars", 'b'}, {"strip_accents", 'o', ""}, {"lowercase", 'b'}}}, {NORMALIZER, "Strip", "Strip", false, {{"strip_left", 'b'}, {"strip_right", 'b'}}}, {NORMALIZER, "StripAccents", "StripAccents", true, {}}, {NORMALIZER, "NFC", "NFC", true, {}}, {NORMALIZER, "NFD", "NFD", true, {}}, {NORMALIZER, "NFKC", "NFKC", true, {}}, {NORMALIZER, "NFKD", "NFKD", true, {}},
        {NORMALIZER, "Sequence", "Sequence", false, {{"normalizers", 'L'}}}, {NORMALIZER, "Lowercase", "Lowercase", true, {}}, {NORMALIZER, "Nmt", "Nmt", true, {}}, {NORMALIZER, "Precompiled", "Precompiled", false, {{"precompiled_charsmap", '6'}}}, {NORMALIZER, "Replace", "Replace", false, {{"pattern", 'p'}, {"content", 's'}}}, {NORMALIZER, "Prepend", "Prepend", false, {{"prepend", 's'}}}, {NORMALIZER, "ByteLevel", "ByteLevel", true, {}},
        {PRE_TOKENIZER, "BertPreTokenizer", "BertPreTokenizer", true, {}}, {PRE_TOKENIZER, "ByteLevel", "ByteLevel", true, {{"add_prefix_space", 'b'}, {"trim_offsets", 'b'}, {"use_regex", 'b', "true"}}}, {PRE_TOKENIZER, "Delimiter", "CharDelimiterSplit", true, {{"delimiter", 'c'}}}, {PRE_TOKENIZER, "Metaspace", "Metaspace", true, {{"replacement", 'c'}, {"prepend_scheme", 'm', "always"}, {"split", 'b', "true"}}},
        {PRE_TOKENIZER, "Whitespace", "Whitespace", true, {}}, {PRE_TOKENIZER, "Sequence", "Sequence", true, {{"pretokenizers", 'L'}}}, {PRE_TOKENIZER, "Split", "Split", true, {{"pattern", 'p'}, {"behavior", 'e'}, {"invert", 'b'}}}, {PRE_TOKENIZER, "Punctuation", "Punctuation", true, {{"behavior", 'e', "Isolated"}}}, {PRE_TOKENIZER, "WhitespaceSplit", "WhitespaceSplit", true, {}}, {PRE_TOKENIZER, "Digits", "Digits", true, {{"individual_digits", 'b'}}},
        {PRE_TOKENIZER, "UnicodeScripts", "UnicodeScripts", true, {}}, {PRE_TOKENIZER, "FixedLength", "FixedLength", true, {{"length", 'u', "5"}}},
        {POST_PROCESSOR, "", "RobertaProcessing", false, {{"sep", 't'}, {"cls", 't'}, {"trim_offsets", 'b'}, {"add_prefix_space", 'b'}}}, {POST_PROCESSOR, "", "BertProcessing", false, {{"sep", 't'}, {"cls", 't'}}}, {POST_PROCESSOR, "", "ByteLevel", true, {{"add_prefix_space", 'b'}, {"trim_offsets", 'b'}, {"use_regex", 'b', "true"}}},
        {POST_PROCESSOR, "", "TemplateProcessing", false, {{"single", 'T'}, {"pair", 'T'}, {"special_tokens", 'K'}}}, {POST_PROCESSOR, "", "Sequence", true, {{"processors", 'L'}}},
        {DECODER, "BPEDecoder", "BPEDecoder", false, {{"suffix", 's'}}}, {DECODER, "ByteLevel", "ByteLevel", true, {{"add_prefix_space", 'b'}, {"trim_offsets", 'b'}, {"use_regex", 'b', "true"}}}, {DECODER, "WordPiece", "WordPiece", false, {{"prefix", 's'}, {"cleanup", 'b'}}}, {DECODER, "Metaspace", "Metaspace", true, {{"replacement", 'c'}, {"prepend_scheme", 'm', "always"}, {"split", 'b', "true"}}},
        {DECODER, "CTC", "CTC", false, {{"pad_token", 's'}, {"word_delimiter_token", 's'}, {"cleanup", 'b'}}}, {DECODER, "Sequence", "Sequence", true, {{"decoders", 'L'}}}, {DECODER, "Replace", "Replace", false, {{"pattern", 'p'}, {"content", 's'}}}, {DECODER, "Fuse", "Fuse", true, {}}, {DECODER, "Strip", "Strip", false, {{"content", 'c'}, {"start", 'u'}, {"stop", 'u'}}}, {DECODER, "ByteFallback", "ByteFallback", true, {}}};
    return t;
}
const char* const FAMILIES[] = {"NormalizerUntagged", "PreTokenizerUntagged", "PostProcessorWrapper", "DecoderUntagged"};
struct Value { bool b = false, none = false; uint64_t n = 0; std::string s; };      // of a field
struct Slot { bool special; std::string id; uint32_t type; }; typedef std::vector<Slot> Template; struct Special { std::vector<uint32_t> ids; Strings tokens; };      // Slot: $A, $B or a special token
struct Comp; typedef std::shared_ptr<Comp> CompP;
struct Comp {
    Family family; int kind; std::vector<Value> f; std::vector<CompP> in; Pattern pattern; std::vector<uint32_t> trie; std::string texts; Template single, pair; std::map<std::string, Special> specials; size_t added_single = 0, added_pair = 0; V custom;
    const Type& type() const { return types()[kind]; }
    bool b(int i) const { return f[i].b; } const std::string& s(int i) const { return f[i].s; } uint64_t n(int i) const { return f[i].n; }
    int field(View name) const { int i = 0; if (kind != CUSTOM) for (auto& x : type().fields) { if (name == x.name) return i; ++i; } raise(E_AttributeError, std::string(name)); }
    void ready() {                                    // after a field of a pattern or of a table has been set
        if (kind == N_REPLACE || kind == D_REPLACE || kind == P_SPLIT) pattern = Pattern(f[0].s, f[0].b);
        if (kind == N_PRECOMPILED) {
            const std::string& d = f[0].s; const char* const no = "Cannot parse precompiled_charsmap"; uint32_t n; if (d.size() < 4) fail(no); std::memcpy(&n, d.data(), 4); n /= 4; if (d.size() < 4 + (size_t)n * 4) fail(no); trie.resize(n); std::memcpy(trie.data(), d.data() + 4, (size_t)n * 4); texts = d.substr(4 + (size_t)n * 4); if (valid(texts) != texts.size()) fail(no); }
    }
    size_t added(const Template& t) const { size_t n = 0; for (auto& x : t) if (x.special) if (auto i = specials.find(x.id); i != specials.end()) n += i->second.ids.size(); return n; }
    CompP copy() const { auto c = std::make_shared<Comp>(); c->family = family; c->kind = kind; c->f = f; for (auto& x : in) c->in.push_back(x->copy()); c->single = single; c->pair = pair; c->specials = specials; c->added_single = added_single; c->added_pair = added_pair; c->custom = custom; c->ready(); return c; }
    bool replacement(View part, View& r) const {       // of Precompiled
        size_t at = 0; if (trie.empty()) out_of_range(0, 0); auto unit = [&](size_t i) { if (i >= trie.size()) out_of_range(trie.size(), i); return trie[i]; }; auto offset = [](uint32_t u) { return (size_t)(u >> 10) << ((u & 512) >> 6); }; at ^= offset(trie[0]);
        for (unsigned char c : part) { if (!c) return false; at ^= c; const uint32_t u = unit(at); if ((u & 0x800000FFu) != c) return false; at ^= offset(u); if (u >> 8 & 1) { const size_t i = unit(at) & 0x7FFFFFFF; if (i > texts.size()) panic("byte index " + std::to_string(i) + " is out of bounds"); r = View(texts).substr(i); r = r.substr(0, r.find('\0')); return true; } } return false;
    }
    void normalize(Norm& n);
    void pre_tokenize(Pieces& p);
    size_t added_tokens(bool two) const { if (kind == O_BERT) return two ? 3 : 2; if (kind == O_ROBERTA) return two ? 4 : 2; if (kind == O_TEMPLATE) return two ? added_pair : added_single; size_t n = 0; for (auto& x : in) n += x->added_tokens(two); return n; }
    void process(std::vector<Encoding>& e, bool add);
    void decode(Strings& t);
    void write(Writer& w) const;
};
Changes to_bytes(View s) { Changes o; o.reserve(s.size()); auto& t = byte_chars(); for (unsigned char c : s) o.push_back({t[c], (c & 0xC0) == 0x80}); return o; }
void Comp::normalize(Norm& n) {
    switch (kind) {
        case N_BERT: {
            if (b(0)) { n.filter([](uint32_t c) { return !(!c || c == 0xFFFD || (c != 9 && c != 10 && c != 13 && old_classes()(c) & 4)); }); n.map([](uint32_t c) { return blank(c) ? 32u : c; }); }
            if (b(1)) { Changes to; bool any = false; n.each([&](uint32_t c) { const bool han = (c >= 0x4E00 && c <= 0x9FFF) || (c >= 0x3400 && c <= 0x4DBF) || (c >= 0x20000 && c <= 0x2A6DF) || (c >= 0x2A700 && c <= 0x2B81F) || (c >= 0x2B920 && c <= 0x2CEAF) || (c >= 0xF900 && c <= 0xFAFF) || (c >= 0x2F800 && c <= 0x2FA1F); if (han) { any = true; to.push_back({32, 0}); to.push_back({c, 1}); to.push_back({32, 1}); } else to.push_back({c, 0}); }); if (any) n.change(to); }
            if (f[2].none ? b(3) : b(2)) { n.compose(true, false); n.filter([](uint32_t c) { return !(old_classes()(c) & 2); }); } if (b(3)) n.cases(lower_cases()); break; }
        case N_STRIP: n.strip(b(0), b(1)); break; case N_ACCENTS: n.filter([](uint32_t c) { return !(marks()(c) & 1); }); break; case N_NFC: n.compose(true, true); break; case N_NFD: n.compose(true, false); break; case N_NFKC: n.compose(false, true); break; case N_NFKD: n.compose(false, false); break; case N_LOWER: n.cases(lower_cases()); break;
        case N_SEQUENCE: for (auto& x : in) x->normalize(n); break;
        case N_NMT: n.filter([](uint32_t c) { return !((c >= 1 && c <= 8) || c == 11 || (c >= 14 && c <= 31) || c == 0x7F || c == 0x8F || c == 0x9F); }); n.map([](uint32_t c) { return c == 9 || c == 10 || c == 12 || c == 13 || c == 0x1680 || (c >= 0x200B && c <= 0x200F) || c == 0x2028 || c == 0x2029 || c == 0x2581 || c == 0xFEFF || c == 0xFFFD ? 32u : c; }); break;
        case N_PRECOMPILED: {
            Changes to; bool any = false; View t = n.text(); auto put = [&](View old, View now) { any = true; const int d = (int)chars_in(now) - (int)chars_in(old); for (size_t i = 0; i < now.size();) to.push_back({character(now.data(), i), 0}); if (d > 0) for (int k = 0; k < d && k < (int)to.size(); ++k) to[to.size() - 1 - k].second = 1; else if (d < 0 && !to.empty()) to.back().second += d; };
            clusters(t, [&](size_t x, size_t y) { View r; if (y - x < 6 && replacement(t.substr(x, y - x), r)) { put(t.substr(x, y - x), r); return; } for (size_t i = x; i < y;) { const size_t k = i; const uint32_t c = character(t.data(), i); if (replacement(t.substr(k, i - k), r)) put(t.substr(k, i - k), r); else to.push_back({c, 0}); } }); if (any) n.change(to); break; }
        case N_REPLACE: n.replace(pattern.find(n.text()), s(1)); break; case N_PREPEND: n.prepend(s(0)); break; case N_BYTES: if (n.size()) n.change(to_bytes(n.text())); break;
        case CUSTOM: { V h = handle<Norm**>(new Norm*(&n), [](Norm** x) { delete x; }); struct End { const V& h; ~End() { *get<Norm**>(h) = nullptr; } } end{h}; callv(normalize_hook, custom, h); break; }
    }
}
int behavior_of(View s) { for (int i = 0; i < 5; ++i) if (s == BEHAVIORS[i]) return i; return 0; }
void Comp::pre_tokenize(Pieces& p) {
    switch (kind) {
        case P_BERT: p.split([](Norm& n) { return n.split(find_if(n.text(), blank), REMOVED); }); p.split([](Norm& n) { return n.split(find_if(n.text(), punctuation), ISOLATED); }); break;
        case P_BYTES: {
            static const Pattern gpt2("'s|'t|'re|'ve|'m|'ll|'d| ?\\p{L}+| ?\\p{N}+| ?[^\\s\\p{L}\\p{N}]+|\\s+(?!\\S)|\\s+", true);
            p.split([&](Norm& n) { if (b(0) && (!n.size() || n.text()[0] != ' ')) n.prepend(" "); return b(2) ? n.split(gpt2.find(n.text()), ISOLATED) : std::vector<Norm>{std::move(n)}; }); p.each([](Norm& n) { n.change(to_bytes(n.text())); }); break; }
        case P_DELIMITER: case P_METASPACE: {
            size_t i = 0; const uint32_t d = character(s(0).data(), i); auto is = [d](uint32_t c) { return c == d; }; if (kind == P_DELIMITER) { p.split([&](Norm& n) { return n.split(find_if(n.text(), is), REMOVED); }); break; }
            p.split([&](Norm& n) { n.replace(find_if(n.text(), [](uint32_t c) { return c == 32; }), s(0)); if (s(1) != "never" && n.text().substr(0, s(0).size()) != s(0) && (s(1) == "always" || !n.o0)) n.prepend(s(0)); return b(2) ? n.split(find_if(n.text(), is), WITH_NEXT) : std::vector<Norm>{std::move(n)}; }); break; }
        case P_WHITESPACE: p.split([](Norm& n) { View t = n.text(); Founds f; if (t.empty()) f.push_back({0, 0, true}); auto kind = [](uint32_t c) { return wordy(c) ? 1 : blank(c) ? 0 : 2; }; int was = -1; for (size_t i = 0; i < t.size();) { const size_t k = i; const int now = kind(character(t.data(), i)); if (now == was) f.back().e = i; else f.push_back({k, i, !now}); was = now; } return n.split(f, REMOVED); }); break;
        case P_SEQUENCE: for (auto& x : in) x->pre_tokenize(p); break; case P_SPLIT: { const int how = behavior_of(s(1)); p.split([&](Norm& n) { Founds m = pattern.find(n.text()); if (b(2)) for (auto& x : m) x.match = !x.match; return n.split(std::move(m), how); }); break; }
        case P_PUNCTUATION: { const int how = behavior_of(s(0)); p.split([&](Norm& n) { return n.split(find_if(n.text(), punctuation), how); }); break; } case P_WHITESPACE_SPLIT: p.split([](Norm& n) { return n.split(find_if(n.text(), blank), REMOVED); }); break; case P_DIGITS: p.split([&](Norm& n) { return n.split(find_if(n.text(), numeric), b(0) ? ISOLATED : CONTIGUOUS); }); break;
        case P_SCRIPTS: {
            static const Classes script(TOK_SCRIPTS, 8); auto of = [](uint32_t c) -> uint32_t { if (c == 0x30FC) return SCRIPT_HAN; if (c == 32) return 0; const uint32_t k = script(c); return k == SCRIPT_HIRAGANA || k == SCRIPT_KATAKANA ? (uint32_t)SCRIPT_HAN : k; };
            p.split([&](Norm& n) { View t = n.text(); std::vector<size_t> cuts; uint32_t last = UINT32_MAX; for (size_t i = 0; i < t.size();) { const size_t k = i; const uint32_t x = of(character(t.data(), i)); if (x && last != x) cuts.push_back(k); if (x) last = x; } cuts.push_back(t.size()); std::vector<Norm> o; for (size_t k = 0; k + 1 < cuts.size(); ++k) { o.push_back(n); n.slice(cuts[k], cuts[k + 1], o.back()); } return o; }); break; }
        case P_FIXED: p.split([&](Norm& n) { View t = n.text(); std::vector<Norm> o; if (t.empty()) return o; if (!this->n(0)) panic("chunk size must be non-zero"); size_t b = 0; uint64_t k = 0; for (size_t i = 0; i < t.size();) { character(t.data(), i); if (++k == this->n(0) || i == t.size()) { o.push_back(n); n.slice(b, i, o.back()); b = i; k = 0; } } return o; }); break;
        case CUSTOM: { V h = handle<Pieces**>(new Pieces*(&p), [](Pieces** x) { delete x; }); struct End { const V& h; ~End() { *get<Pieces**>(h) = nullptr; } } end{h}; callv(pre_tokenize_hook, custom, h); break; }
    }
}
void trim(Encoding& e, bool prefix) {              // the spaces of a token out of its offsets
    for (size_t i = 0; i < e.size(); ++i) {
        View t = Vocab::view(e.tokens[i]); auto space = [](uint32_t c) { return c == 0x120 || blank(c); }; size_t l = 0, r = 0; for (size_t k = 0; k < t.size() && space(decode(t.data(), k)); ) ++l; for (size_t k = t.size(); k;) { size_t x = k = before(t.data(), k); if (!space(decode(t.data(), x))) break; ++r; } auto& o = e.offsets[i];
        if (l) { if ((!i || !o.first) && prefix && l == 1) l = 0; o.first = std::min(o.first + l, o.second); } if (r && o.second >= r) o.second = std::max(o.second - r, o.first); }
}
Encoding wrapped(const Encoding& e, const Value* first, const Value& last, size_t sequence, bool no_types, uint32_t type) {      // between special tokens
    Encoding r; r.room(e.size() + 2); if (first) r.add((uint32_t)first->n, str(first->s), {0, 0}, NO_WORD, type, 1); for (size_t i = 0; i < e.size(); ++i) r.add(e.ids[i], e.tokens[i], e.offsets[i], e.words[i], no_types ? 0 : e.types[i]); r.add((uint32_t)last.n, str(last.s), {0, 0}, NO_WORD, type, 1); r.ranges[sequence] = {first ? 1 : 0, r.size() - 1}; return r;
}
void Comp::process(std::vector<Encoding>& e, bool add) {
    switch (kind) {
        case O_SEQUENCE: for (auto& x : in) x->process(e, add); break;
        case O_BYTES: if (b(1)) for (auto& x : e) { trim(x, b(0)); for (auto& y : x.more) trim(y, b(0)); } for (size_t i = 0; i < e.size(); ++i) e[i].sequence(i); break;
        case O_ROBERTA: case O_BERT: {
            const bool r = kind == O_ROBERTA; if (r) { if (b(2)) for (auto& x : e) { trim(x, b(3)); for (auto& y : x.more) trim(y, b(3)); } for (auto& x : e) x.types.assign(x.size(), 0); } if (!add) break;
            for (size_t i = 0; i < e.size(); ++i) { auto wrap = [&](const Encoding& x) { return !i ? wrapped(x, &f[1], f[0], 0, r, 0) : wrapped(x, r ? &f[0] : nullptr, f[0], 1, r, r ? 0 : 1); }; Encoding o = wrap(e[i]); if (r && !i) o.types = [&] { std::vector<uint32_t> t{0}; t.insert(t.end(), e[i].types.begin(), e[i].types.end()); t.push_back(0); return t; }(); for (auto& x : e[i].more) o.more.push_back(wrap(x)); e[i] = std::move(o); } break; }
        case O_TEMPLATE: {
            if (e.size() != 1 && e.size() != 2) panic("not yet implemented"); std::vector<Encoding> o; for (auto& x : e.size() == 2 ? pair : single) {
                if (!x.special) { const size_t i = x.id == "B"; if (i >= e.size()) out_of_range(e.size(), i); e[i].types.assign(e[i].size(), x.type); e[i].sequence(i); o.push_back(e[i]); }
                else if (add) { auto s = specials.find(x.id); if (s == specials.end()) panic("no entry found for key"); Encoding t; for (size_t k = 0; k < s->second.ids.size(); ++k) t.add(s->second.ids[k], str(s->second.tokens[k]), {0, 0}, NO_WORD, x.type, 1); o.push_back(std::move(t)); } } e = std::move(o); break; }
    }
}
std::string replaced(View s, View from, View to) { std::string o; if (from.empty()) { for (size_t i = 0; i < s.size();) { const size_t k = i; decode(s.data(), i); o += to; o += s.substr(k, i - k); } o += to; return o; } for (size_t i = 0;;) { const size_t k = s.find(from, i); o += s.substr(i, k == View::npos ? k : k - i); if (k == View::npos) return o; o += to; i = k + from.size(); } }
std::string cleaned(std::string s) { static const char* const R[][2] = {{" .", "."}, {" ?", "?"}, {" !", "!"}, {" ,", ","}, {" ' ", "'"}, {" n't", "n't"}, {" 'm", "'m"}, {" do not", " don't"}, {" 's", "'s"}, {" 've", "'ve"}, {" 're", "'re"}}; if (s.find(' ') == std::string::npos) return s; for (auto& r : R) if (s.find(r[0]) != std::string::npos) s = replaced(s, r[0], r[1]); return s; }
void Comp::decode(Strings& t) {
    switch (kind) {
        case D_BPE: for (size_t i = 0; i < t.size(); ++i) t[i] = replaced(t[i], s(0), i + 1 == t.size() ? "" : " "); break; case D_SEQUENCE: for (auto& x : in) x->decode(t); break; case D_FUSE: { std::string o; for (auto& x : t) o += x; t = {std::move(o)}; break; }
        case D_BYTES: {
            static const std::unordered_map<uint32_t, char> back = [] { std::unordered_map<uint32_t, char> m; for (int i = 0; i < 256; ++i) m[byte_chars()[i]] = (char)i; return m; }(); std::string o; for (auto& x : t) { const size_t was = o.size(); for (size_t i = 0; i < x.size();) { auto f = back.find(character(x.data(), i)); if (f == back.end()) { o.resize(was); o += x; break; } o += f->second; } } t = {lossy(o)}; break; }
        case D_WORDPIECE: for (size_t i = 0; i < t.size(); ++i) { if (i) { if (!t[i].compare(0, s(0).size(), s(0))) t[i].erase(0, s(0).size()); else t[i] = " " + t[i]; } if (b(1)) t[i] = cleaned(std::move(t[i])); } break;
        case D_METASPACE: for (size_t i = 0; i < t.size(); ++i) t[i] = replaced(t[i], s(0), !i && s(1) != "never" ? "" : " "); break;
        case D_CTC: { Strings o; const std::string* last = nullptr; for (auto& x : t) { if (last && *last == x) continue; last = &x; std::string r = replaced(x, s(0), ""); if (b(2)) r = replaced(cleaned(std::move(r)), s(1), " "); if (!r.empty()) o.push_back(std::move(r)); } t = std::move(o); break; }
        case D_REPLACE: for (auto& x : t) { std::string o; for (auto& m : pattern.find(x)) if (m.match) o += s(1); else o.append(x, m.b, m.e - m.b); x = std::move(o); } break;
        case D_STRIP: for (auto& x : t) { std::vector<size_t> at; for (size_t i = 0; i < x.size(); ++i) if ((x[i] & 0xC0) != 0x80) at.push_back(i); const size_t n = at.size(); at.push_back(x.size()); auto is = [&](size_t i) { return !x.compare(at[i], at[i + 1] - at[i], s(0)); }; size_t l = 0, r = n; for (size_t i = 0; i < n && i < this->n(1) && is(i); ++i) l = i + 1; for (uint64_t i = 0; i < this->n(2); ++i) { const size_t k = n - i - 1; if (k >= n) out_of_range(n, k); if (!is(k)) break; r = k; } if (l > r) panic("slice index starts at " + std::to_string(l) + " but ends at " + std::to_string(r)); x = x.substr(at[l], at[r] - at[l]); } break;
        case D_FALLBACK: { Strings o; std::string b; auto flush = [&] { if (b.empty()) return; if (valid(b) == b.size()) o.push_back(b); else o.insert(o.end(), b.size(), "\xEF\xBF\xBD"); b.clear(); }; for (auto& x : t) { if (x.size() == 6 && !x.compare(0, 3, "<0x") && x[5] == '>' && ((std::isxdigit((unsigned char)x[3]) && std::isxdigit((unsigned char)x[4])) || (x[3] == '+' && std::isxdigit((unsigned char)x[4])))) b += (char)std::stoi(x[3] == '+' ? x.substr(4, 1) : x.substr(3, 2), nullptr, 16); else { flush(); o.push_back(x); } } flush(); t = std::move(o); break; }
        case CUSTOM: { std::vector<V> v; for (auto& x : t) v.push_back(str(x)); V r = callv(decode_hook, custom, list(std::move(v))); t.clear(); for (auto& x : to_vec(r)) t.push_back(data(x)); break; }
    }
}
std::string base64(View s) { static const char T[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"; std::string o; for (size_t i = 0; i < s.size(); i += 3) { uint32_t w = 0; const size_t n = std::min<size_t>(3, s.size() - i); for (size_t k = 0; k < 3; ++k) w = w << 8 | (k < n ? (unsigned char)s[i + k] : 0); for (size_t k = 0; k < 4; ++k) o += k <= n ? T[w >> (18 - 6 * k) & 63] : '='; } return o; }
std::string unbase64(View s) { std::string o; uint32_t w = 0; int bits = 0; size_t n = s.size(); if (n % 4) wrong_json("Encoded text cannot have a 6-bit remainder."); while (n && s[n - 1] == '=' && s.size() - n < 2) --n; for (size_t i = 0; i < n; ++i) { const char c = s[i]; const int v = c >= 'A' && c <= 'Z' ? c - 'A' : c >= 'a' && c <= 'z' ? c - 'a' + 26 : c >= '0' && c <= '9' ? c - '0' + 52 : c == '+' ? 62 : c == '/' ? 63 : -1; if (v < 0) wrong_json("Invalid byte " + std::to_string((unsigned char)c) + ", offset " + std::to_string(i) + "."); w = w << 6 | (uint32_t)v; if ((bits += 6) >= 8) { bits -= 8; o += (char)(w >> bits); } } return o; }
void Comp::write(Writer& w) const {
    if (kind == CUSTOM) fail(family == NORMALIZER ? "Custom Normalizer cannot be serialized" : family == PRE_TOKENIZER ? "Custom PreTokenizer cannot be serialized" : "Custom PyDecoder cannot be serialized");
    auto slots = [&](const Template& t) { w.open('['); for (auto& x : t) w.item('[', [&] { w.variant(x.special ? "SpecialToken" : "Sequence", [&] { if (!w.py()) w.open('{'); w.field("id", [&] { if (x.special) w.text(x.id); else w.unit(x.id.c_str()); }); w.field("type_id", [&] { w.number(x.type); }); if (!w.py()) w.close('}'); }); }); w.close(']'); };
    w.structure(type().name, true, [&] {
        int i = 0; for (auto& x : type().fields) {
            const Value* v = i < (int)f.size() ? &f[i] : nullptr; ++i; w.field(x.name, [&] {
                switch (x.kind) {
                    case 'o': if (v->none) { w.nil(); break; } [[fallthrough]]; case 'b': w.boolean(v->b); break; case 's': case 'c': w.text(v->s); break; case 'u': w.number(v->n); break; case 'e': case 'm': w.unit(v->s.c_str()); break; case '6': w.text(base64(v->s)); break; case 'p': w.variant(v->b ? "Regex" : "String", [&] { w.text(v->s); }); break;
                    case 't': { const char o = w.py() ? '(' : '['; w.open(o); w.item(o, [&] { w.text(v->s); }); w.item(o, [&] { w.number(v->n); }); w.close(w.py() ? ')' : ']'); break; } case 'L': w.open('['); for (auto& y : in) w.item('[', [&] { y->write(w); }); w.close(']'); break; case 'T': slots(i == 1 ? single : pair); break;
                    case 'K': w.open('{'); for (auto& [k, t] : specials) w.key(k, [&] { w.structure("SpecialToken", false, [&] { w.field("id", [&] { w.text(k); }); w.field("ids", [&] { w.open('['); for (auto n : t.ids) w.item('[', [&] { w.number(n); }); w.close(']'); }); w.field("tokens", [&] { w.open('['); for (auto& s : t.tokens) w.item('[', [&] { w.text(s); }); w.close(']'); }); }); }); w.close('}'); break; } }); }
    });
}
CompP comp_from(const J& j, Family family, int deep = 0);
Template template_from(const J& j) { if (j.k != J::ARR) not_a(j, "a sequence"); Template t; for (uint32_t i = 0; i < j.n; ++i) { const J& x = j.in[i]; if (x.k != J::OBJ || x.n != 1) wrong_json("expected value"); const int k = j_choice(x.in[0], {"Sequence", "SpecialToken"}); const J& y = x.in[1]; Slot s; s.special = k; s.id = k ? j_text(j_need(y, "id")) : j_choice(j_need(y, "id"), {"A", "B"}) ? "B" : "A"; s.type = (uint32_t)j_uint(j_need(y, "type_id"), "u32"); t.push_back(s); } return t; }
CompP comp_as(const J& j, int kind, int deep) {
    auto c = std::make_shared<Comp>(); const Type& t = types()[kind]; c->kind = kind; c->family = t.family;
    for (auto& x : t.fields) {
        const J* g = j.get(x.name); Value v; if (!g) { if (!x.none) wrong_json(std::string("missing field `") + x.name + "`"); v.none = true; v.s = x.none; v.b = v.s == "true"; if (x.kind == 'u') v.n = std::stoull(v.s); c->f.push_back(v); continue; }
        switch (x.kind) {
            case 'o': if (g->k == J::NIL) { v.none = true; break; } [[fallthrough]]; case 'b': if (x.kind == 'b' && !std::strcmp(x.name, "split") && g->k == J::NIL) v.b = true; else v.b = j_bool(*g); break; case 's': v.s = j_text(*g); break; case 'c': if (g->k != J::STR) not_a(*g, "a character"); v.s = j_text(*g); if (chars_in(v.s) != 1) wrong_json("invalid value: " + kind_of(*g) + ", expected a character"); break; case 'u': v.n = j_uint(*g); break;
            case 'e': v.s = BEHAVIORS[j_choice(*g, {"Removed", "Isolated", "MergedWithPrevious", "MergedWithNext", "Contiguous"})]; break; case 'm': j_choice(*g, {"first", "never", "always"}); v.s = j_text(*g); break; case '6': v.s = unbase64(j_text(*g)); break; case 't': if (g->k != J::ARR || g->n != 2) not_a(*g, "a tuple of size 2"); v.s = j_text(g->in[0]); v.n = j_uint(g->in[1], "u32"); break;
            case 'p': if (g->k != J::OBJ || g->n != 1) wrong_json("expected value"); v.b = j_choice(g->in[0], {"String", "Regex"}); v.s = j_text(g->in[1]); break; case 'L': if (g->k != J::ARR) not_a(*g, "a sequence"); for (uint32_t i = 0; i < g->n; ++i) c->in.push_back(comp_from(g->in[i], t.family, deep + 1)); break; case 'T': (c->f.size() ? c->pair : c->single) = template_from(*g); break;
            case 'K': if (g->k != J::OBJ) not_a(*g, "a map"); for (uint32_t i = 0; i < g->n; ++i) { const J& y = g->in[2 * i + 1]; Special s; j_text(j_need(y, "id")); const J &a = j_need(y, "ids"), &b = j_need(y, "tokens"); if (a.k != J::ARR) not_a(a, "a sequence"); if (b.k != J::ARR) not_a(b, "a sequence"); for (uint32_t k = 0; k < a.n; ++k) s.ids.push_back((uint32_t)j_uint(a.in[k], "u32")); for (uint32_t k = 0; k < b.n; ++k) s.tokens.push_back(j_text(b.in[k])); if (s.ids.size() != s.tokens.size()) raise(E_NotImplementedError, "Viper's tokenizers does not know special tokens with more ids than tokens"); c->specials[std::string(g->in[2 * i].text())] = s; } break; }
        c->f.push_back(v); }
    if (kind == P_METASPACE || kind == D_METASPACE) if (const J* g = j.get("add_prefix_space"); g && g->k != J::NIL && !j_bool(*g) && c->f[1].s != "never") wrong_json("add_prefix_space does not match declared prepend_scheme");
    if (kind == O_TEMPLATE) { c->added_single = c->added(c->single); c->added_pair = c->added(c->pair); } for (auto& x : c->f) x.none = x.none && x.s.empty(); c->ready(); return c;
}
CompP comp_from(const J& j, Family family, int deep) {
    if (deep > 100) wrong_json("recursion limit exceeded"); auto& all = types(); const J* t = j.k == J::OBJ ? j.get("type") : nullptr; const std::string no = std::string("data did not match any variant of untagged enum ") + FAMILIES[family]; if (j.k != J::OBJ) wrong_json(no);
    if (family != POST_PROCESSOR && t && t->k == J::STR) for (int i = 0; i < CUSTOM; ++i) if (all[i].family == family && t->text() == all[i].tag) { if (i == P_DELIMITER) wrong_json("unknown variant `Delimiter`, expected `CharDelimiterSplit`"); return comp_as(j, i, deep); }
    for (int i = 0; i < CUSTOM; ++i) if (all[i].family == family && (!all[i].strict || (t && t->k == J::STR && t->text() == all[i].name))) try { return comp_as(j, i, deep); } catch (Wrong&) {} catch (PyExc& e) { if (i != N_REPLACE && i != D_REPLACE && i != N_PRECOMPILED && i != P_SPLIT) throw; if (isinstance(e.v, E_NotImplementedError)) throw; }
    wrong_json(no);
}
// ---------- the whole ----------
struct Truncation { size_t most = 512; int how = 0; size_t stride = 0; bool left = false; }; struct Padding { std::optional<uint64_t> to, multiple; bool left = false; uint32_t id = 0, type = 0; std::string token = "[PAD]"; };
const char* const STRATEGIES[][2] = {{"LongestFirst", "longest_first"}, {"OnlyFirst", "only_first"}, {"OnlySecond", "only_second"}};
void truncate(Encoding& a, Encoding* b, const Truncation& t, size_t most) {
    if (!most) { a.truncate(0, t.stride, t.left); if (b) b->truncate(0, t.stride, t.left); return; } const size_t all = a.size() + (b ? b->size() : 0); if (all <= most) return; const size_t gone = all - most;
    if (!t.how) {
        if (!b) { a.truncate(most, t.stride, t.left); return; } size_t n1 = a.size(), n2 = b->size(); const bool swap = n1 > n2; if (swap) std::swap(n1, n2); n2 = n1 > most ? n1 : std::max(n1, most - n1); if (n1 + n2 > most) { n1 = most / 2; n2 = n1 + most % 2; } if (swap) std::swap(n1, n2); a.truncate(n1, t.stride, t.left); b->truncate(n2, t.stride, t.left); return; }
    if (t.how == 2 && !b) fail("Truncation error: Second sequence not provided"); Encoding& x = t.how == 1 ? a : *b; if (x.size() <= gone) fail("Truncation error: Sequence to truncate too short to respect the provided max_length"); x.truncate(x.size() - gone, t.stride, t.left);
}
void pad(std::vector<Encoding>& e, const Padding& p) {
    if (e.empty()) return; size_t to = 0; if (p.to) to = (size_t)*p.to; else for (auto& x : e) to = std::max(to, x.size()); if (p.multiple && *p.multiple && to % *p.multiple) to += *p.multiple - to % *p.multiple; const V token = str(p.token); for (auto& x : e) x.pad(to, p.id, p.type, token, p.left);
}
Encoding merged(std::vector<Encoding> e, bool growing) { if (e.empty()) return {}; Encoding r = std::move(e[0]); for (size_t i = 1; i < e.size(); ++i) r.merge(e[i], growing); return r; }
Encoding processed(Comp& c, Encoding a, Encoding* b, bool add) {
    std::vector<Encoding> e; e.push_back(std::move(a)); if (b) e.push_back(std::move(*b)); for (size_t i = 0; i < e.size(); ++i) { e[i].sequence(i); for (auto& x : e[i].more) x.sequence(i); e[i].types.assign(e[i].size(), (uint32_t)i); } c.process(e, add); return merged(std::move(e), false);
}
struct Added { std::string content; bool word = false, left = false, right = false, norm = true, special = false; bool operator==(const Added&) const = default; };
struct Search {                                    // the longest of some texts, from the left
    Pairs next; uint32_t nodes = 1; std::bitset<256> first; bool any = false;
    void add(const std::string& s, uint32_t id) { any = true; if (s.empty()) fail("InvalidArgumentError: pattern.len() must be >= 1"); first.set((unsigned char)s[0]); uint32_t at = 0; Pairs::E* e = nullptr; for (unsigned char c : s) { next.room(next.n + 1); e = next.slot((uint64_t)at << 8 | c); if (e->k == UINT64_MAX) { *e = {(uint64_t)at << 8 | c, nodes++, 0}; ++next.n; } at = e->a; } if (!e->b) e->b = id + 1; }      // of equal ones the first: in the original chance decides
    bool find(View t, size_t from, size_t& b, size_t& e, uint32_t& id) const { for (b = from; b < t.size(); ++b) if (first.test((unsigned char)t[b])) { uint32_t at = 0; bool found = false; for (size_t i = b; i < t.size(); ++i) { auto x = next.get((uint64_t)at << 8 | (unsigned char)t[i]); if (!x) break; at = x->a; if (x->b) { found = true; e = i + 1; id = x->b - 1; } } if (found) return true; } return false; }
};
struct Tok {
    std::shared_ptr<Model> model; CompP part[4]; std::unordered_map<std::string, uint32_t, ViewHash, std::equal_to<>> ids; std::map<uint32_t, Added> tokens; std::unordered_map<std::string, char, ViewHash, std::equal_to<>> special; std::unordered_map<uint32_t, std::string> changed; std::unordered_map<uint32_t, V> values; Search plain, normal;
    bool encode_special = false; std::optional<Truncation> cut; std::optional<Padding> padding;
    bool id_of(View t, uint32_t& id) const { if (auto f = ids.find(t); f != ids.end()) { id = f->second; return true; } auto x = model->v.get(t); if (x) id = x->id; return x; }
    void normal_form(uint32_t id, const Added& t) { if (!t.norm || !part[NORMALIZER]) return; Norm n(t.content); part[NORMALIZER]->normalize(n); if (n.text() != t.content) changed[id] = std::string(n.text()); }
    void refresh() { plain = Search(); normal = Search(); values.clear(); for (auto& [id, t] : tokens) { auto c = changed.find(id); const std::string& s = t.norm && c != changed.end() ? c->second : t.content; (t.norm ? normal : plain).add(s, id); values[id] = str(s); } }
    size_t add(const std::vector<Added>& all) {
        size_t n = 0; const uint32_t own = (uint32_t)model->size(); uint32_t next = own; if (!tokens.empty()) if (const uint32_t top = tokens.rbegin()->first; top >= own || !own) next = top + 1;
        for (auto& t : all) { if (t.content.empty()) continue; if (auto f = ids.find(t.content); f != ids.end()) if (auto x = tokens.find(f->second); x != tokens.end() && x->second == t) continue; uint32_t id; if (!id_of(t.content, id)) id = next++; normal_form(id, t); ids[t.content] = id; if (t.special) special[t.content] = 1; tokens[id] = t; ++n; } refresh(); return n;
    }
    void set_normalizer(CompP c) { part[NORMALIZER] = std::move(c); changed.clear(); for (auto& [id, t] : tokens) normal_form(id, t); refresh(); }
    std::vector<Piece> cut_out(Norm n, const Search& s) const {
        std::vector<Piece> r; View t = n.text(); if (t.empty()) return r; if (!s.any) { r.push_back({std::move(n)}); return r; } size_t start = 0, b, e; uint32_t id; auto slice = [&](size_t x, size_t y) { Norm p = n; if (!n.slice(x, y, p)) panic("AddedVocabulary bad split"); return p; };
        for (size_t from = 0; s.find(t, from, b, e, id);) {
            from = e; const Added& a = tokens.at(id); if (encode_special && special.count(a.content)) continue;
            if (a.word) { bool free = true; if (e < t.size()) { size_t i = e; free = !wordy(character(t.data(), i)); } if (b) { size_t i = before(t.data(), b); if (wordy(character(t.data(), i))) free = false; } if (!free) continue; }
            if (a.left) { while (b) { size_t k = before(t.data(), b), i = k; if (!blank(character(t.data(), i))) break; b = k; } b = std::max(b, start); } if (a.right) for (size_t i = e; i < t.size() && blank(character(t.data(), i)); ) e = i;
            if (start < b) r.push_back({slice(start, b)}); Piece p{slice(b, e), true}; if (!p.n.size()) { start = e; continue; } const V& v = values.at(id); View x = p.n.text(); p.t.push_back({id, Vocab::view(v) == x ? v : str(std::string(x)), 0, x.size()}); r.push_back(std::move(p)); start = e; }
        if (start != t.size()) r.push_back({slice(start, t.size())}); return r;
    }
    Encoding encode_one(std::string text, uint64_t word, uint32_t type, OffsetKind kind) {
        Pieces p{Norm(std::move(text))}; auto each = [&](auto f) { std::vector<Piece> o; for (auto& x : p.in) { if (x.done) { o.push_back(std::move(x)); continue; } for (auto& y : f(std::move(x.n))) o.push_back(std::move(y)); } p.in = std::move(o); }; if (plain.any) each([&](Norm n) { return cut_out(std::move(n), plain); });
        const CompP norm = part[NORMALIZER], pre = part[PRE_TOKENIZER]; each([&](Norm n) { if (norm) try { norm->normalize(n); } catch (PyExc& e) { if (!isinstance(e.v, E_Exception) || isinstance(e.v, E_NotImplementedError)) throw; } return cut_out(std::move(n), normal); });      // the original too goes on with what it has after an error
        if (pre) pre->pre_tokenize(p); const auto m = model; for (auto& x : p.in) if (!x.done) { x.t = m->tokenize(x.n.text()); x.done = true; } return to_encoding(p, word, type, kind);
    }
    Encoding finish(Encoding a, Encoding* b, bool add) {
        const CompP post = part[POST_PROCESSOR]; if (cut) { const size_t n = post ? post->added_tokens(b != nullptr) : 0; truncate(a, b, *cut, add && n ? cut->most - n : cut->most); }
        std::vector<Encoding> r; if (post) r.push_back(processed(*post, std::move(a), b, add)); else if (b) { a.sequence(0); b->sequence(1); a.merge(*b, false); r.push_back(std::move(a)); } else r.push_back(std::move(a)); if (padding) pad(r, *padding); return std::move(r[0]);
    }
    std::string decode(const std::vector<uint32_t>& all, bool skip) {
        Strings t; for (uint32_t id : all) { View s; if (auto f = values.find(id); f != values.end()) s = Vocab::view(f->second); else { const V* v = model->token(id); if (!v) continue; s = Vocab::view(*v); } if (!skip || !special.count(s)) t.emplace_back(s); }
        const CompP d = part[DECODER]; if (d) d->decode(t); std::string o; for (size_t i = 0; i < t.size(); ++i) { if (i && !d) o += ' '; o += t[i]; } return o;
    }
    void write(Writer& w) const {
        w.structure("Tokenizer", false, [&] {
            w.field("version", [&] { w.text("1.0"); });
            w.field("truncation", [&] { if (!cut) { w.nil(); return; } w.structure("TruncationParams", false, [&] { w.field("direction", [&] { w.unit(cut->left ? "Left" : "Right"); }); w.field("max_length", [&] { w.number(cut->most); }); w.field("strategy", [&] { w.unit(STRATEGIES[cut->how][0]); }); w.field("stride", [&] { w.number(cut->stride); }); }); });
            w.field("padding", [&] { if (!padding) { w.nil(); return; } const Padding& p = *padding; w.structure("PaddingParams", false, [&] { w.field("strategy", [&] { if (p.to) w.variant("Fixed", [&] { w.number(*p.to); }); else w.unit("BatchLongest"); }); w.field("direction", [&] { w.unit(p.left ? "Left" : "Right"); }); w.field("pad_to_multiple_of", [&] { if (p.multiple) w.number(*p.multiple); else w.nil(); }); w.field("pad_id", [&] { w.number(p.id); }); w.field("pad_type_id", [&] { w.number(p.type); }); w.field("pad_token", [&] { w.text(p.token); }); }); });
            w.field("added_tokens", [&] { w.open('['); for (auto& [id, t] : tokens) w.item('[', [&] { w.open('{'); w.key("id", [&] { w.number(id); }); w.key("content", [&] { w.text(t.content); }); w.key("single_word", [&] { w.boolean(t.word); }); w.key("lstrip", [&] { w.boolean(t.left); }); w.key("rstrip", [&] { w.boolean(t.right); }); w.key("normalized", [&] { w.boolean(t.norm); }); w.key("special", [&] { w.boolean(t.special); }); w.close('}'); }); w.close(']'); });
            const char* const names[] = {"normalizer", "pre_tokenizer", "post_processor", "decoder"}; for (int i = 0; i < 4; ++i) w.field(names[i], [&] { if (part[i]) part[i]->write(w); else w.nil(); }); w.field("model", [&] { model->write(w); }); });
    }
};
// What a JSON text says, or Exception with `who` and the error
template <class F> auto loaded(const std::string& s, const std::string& who, const V& kind, F f) { std::optional<Doc> d; try { d.emplace(s); return f(*d, d->top); } catch (Wrong& w) { raise(kind, who + w.what + (w.at == SIZE_MAX || !d ? "" : d->place(w.at))); } }
template <class F> auto within(const J& j, F f) { try { return f(); } catch (Wrong& w) { throw Wrong{w.what, j.end}; } catch (PyExc& e) { if (isinstance(e.v, E_NotImplementedError) || !isinstance(e.v, E_Exception)) throw; throw Wrong{to_str(e.v), j.end}; } }      // a part that the original reads whole before it looks inside
CompP comp_top(const J& j, Family f) { return within(j, [&] { try { return comp_from(j, f); } catch (Wrong& w) { if (f == DECODER) throw Wrong{"data did not match any variant of untagged enum PyDecoderWrapper"}; throw; } }); }
std::unique_ptr<Tok> tok_from(Doc& d, const J& j) {
    if (j.k != J::OBJ) { throw Wrong{"invalid type: " + kind_of(j) + ", expected struct Tokenizer", j.end}; } auto t = std::make_unique<Tok>(); std::vector<std::pair<uint64_t, Added>> all; const char* const names[] = {"normalizer", "pre_tokenizer", "post_processor", "decoder"};
    auto after = [&](const J& v) { size_t i = v.end; while (i < d.src.size() && std::isspace((unsigned char)d.src[i])) ++i; return i + (i < d.src.size() && d.src[i] == '}'); };      // where the original is when it says it
    for (uint32_t i = 0; i < j.n; ++i) {
        const View k = j.in[2 * i].text(); const J& v = j.in[2 * i + 1]; const bool none = v.k == J::NIL; int part = -1; for (int p = 0; p < 4; ++p) if (k == names[p]) part = p;
        if (part >= 0) t->part[part] = none ? nullptr : comp_top(v, (Family)part); else if (k == "version") { const std::string s = j_text(v); if (s != "1.0") throw Wrong{"Unknown tokenizer version '" + s + "'", after(v)}; } else if (k == "model") try { t->model = within(v, [&] { return model_from(v); }); } catch (Wrong& w) { throw Wrong{w.what, after(v)}; }
        else if (k == "truncation") { t->cut.reset(); if (none) continue; Truncation c; if (v.k != J::OBJ) not_a(v, "struct TruncationParams"); if (auto x = v.get("direction")) c.left = !j_choice(*x, {"Left", "Right"}); c.most = (size_t)j_uint(j_need(v, "max_length")); c.how = j_choice(j_need(v, "strategy"), {"LongestFirst", "OnlyFirst", "OnlySecond"}); c.stride = (size_t)j_uint(j_need(v, "stride")); t->cut = c; }
        else if (k == "padding") {
            t->padding.reset(); if (none) continue; Padding p; if (v.k != J::OBJ) not_a(v, "struct PaddingParams"); const J& s = j_need(v, "strategy"); if (s.k == J::OBJ && s.n == 1) { if (!j_choice(s.in[0], {"BatchLongest", "Fixed"})) throw Wrong{"invalid type: map, expected unit variant", s.end}; p.to = j_uint(s.in[1]); } else if (j_choice(s, {"BatchLongest", "Fixed"})) throw Wrong{"invalid type: unit variant, expected newtype variant", s.end};
            p.left = !j_choice(j_need(v, "direction"), {"Left", "Right"}); if (auto x = v.get("pad_to_multiple_of"); x && x->k != J::NIL) p.multiple = j_uint(*x); p.id = (uint32_t)j_uint(j_need(v, "pad_id"), "u32"); p.type = (uint32_t)j_uint(j_need(v, "pad_type_id"), "u32"); p.token = j_text(j_need(v, "pad_token")); t->padding = p; }
        else if (k == "added_tokens") { all.clear(); if (v.k != J::ARR) not_a(v, "a sequence"); for (uint32_t n = 0; n < v.n; ++n) { const J& x = v.in[n]; Added a; const uint64_t id = j_uint(j_need(x, "id"), "u32"); within(x, [&] { a.content = j_text(j_need(x, "content")); a.word = j_bool(j_need(x, "single_word")); a.left = j_bool(j_need(x, "lstrip")); a.right = j_bool(j_need(x, "rstrip")); a.norm = j_bool(j_need(x, "normalized")); a.special = j_bool(j_need(x, "special")); return 0; }); all.push_back({id, a}); } }
        else { size_t at = j.in[2 * i].end; while (d.src[at] != ':') ++at; throw Wrong{"expected `,` or `}`", at + 1}; } }
    if (!t->model) throw Wrong{"Model missing.", j.end}; std::vector<Added> tokens; for (auto& x : all) tokens.push_back(x.second); within(j, [&] { return t->add(tokens); }); return t;
}
// ---------- for Python ----------
template <class T> V owned(T x) { return handle<T*>(new T(std::move(x)), [](T* p) { delete p; }); }
CompP& comp(const V& v) { return *get<CompP*>(v); }
Model& model_of(const V& v) { return **get<std::shared_ptr<Model>*>(v); }
Tok& tok(const V& v) { return *get<Tok*>(v); }
Encoding& enc(const V& v) { return *get<Encoding*>(v); }
V of(Encoding e) { return owned(std::move(e)); }
V of(Norm n) { return handle<Norm**>(new Norm*(new Norm(std::move(n))), [](Norm** p) { delete *p; delete p; }); }
Norm& norm(const V& v) { Norm* p = *get<Norm**>(v); if (!p) fail("Cannot use a NormalizedStringRefMut outside `normalize`"); return *p; }
Pieces& pieces(const V& v) { Pieces* p = *get<Pieces**>(v); if (!p) fail("Cannot use a PreTokenizedStringRefMut outside `pre_tokenize`"); return *p; }
const std::string& text_of(const V& v) { const V& s = unwrapped(v); if (!s.is(K_STR)) raise(E_TypeError, "'" + type_name(v) + "' object is not an instance of 'str'"); return s.as<StrObj>()->s; }
V text(View s) { return str(std::string(s)); } V maybe(const std::optional<std::string>& s) { return s ? str(*s) : V::Nil(); } std::optional<std::string> maybe(const V& v) { if (v.none()) return std::nullopt; return text_of(v); } V big(uint64_t n) { return V::Int((int64_t)n); }
bool whole(const V& v0, uint64_t most, uint64_t& r) { const V& v = unwrapped(v0); if (v.t == BOOL) { r = v.b; return true; } if (v.t != INT || v.i < 0 || (uint64_t)v.i > most) return false; r = (uint64_t)v.i; return true; }
V pair(size_t a, size_t b) { return tuple({big(a), big(b)}); }
template <class T> V numbers(const std::vector<T>& t) { std::vector<V> r; r.reserve(t.size()); for (auto x : t) r.push_back((uint64_t)x == NO_WORD ? V::Nil() : big(x)); return list(std::move(r)); }
V token_rows(const Tokens& t) { std::vector<V> r; for (auto& x : t) r.push_back(tuple({big(x.id), x.value, pair(x.b, x.e)})); return list(std::move(r)); }
Pattern pattern_of(const V& v) { auto p = to_vec(v); return Pattern(text_of(p[1]), truth(p[0])); }
template <class T> V written(T& x, const V& mode) { Writer w((Writer::Mode)integer(mode)); x.write(w); return str(std::move(w.o)); }
template <class F> V guarded(F f) { try { return f(); } catch (Wrong& w) { fail(w.what); } }
bool input(const V& v0, std::string& s) { const V& v = unwrapped(v0); if (!v.is(K_STR)) return false; s = v.as<StrObj>()->s; return ascii(s) || valid(s) == s.size(); }
Encoding encoded(Tok& t, const V& v, uint32_t type, OffsetKind kind) { std::string s; if (input(v, s)) return t.encode_one(std::move(s), NO_WORD, type, kind); std::vector<Encoding> all; uint64_t i = 0; for (auto& x : to_vec(v)) { if (!input(x, s)) raise(E_TypeError, "TextInputSequence must be str"); all.push_back(t.encode_one(s, i++, type, kind)); } return merged(std::move(all), false); }
Encoding encoded(Tok& t, const V& a, const V& b, bool add, OffsetKind kind) { Encoding x = encoded(t, a, 0, kind); if (b.none()) return t.finish(std::move(x), nullptr, add); Encoding y = encoded(t, b, 1, kind); return t.finish(std::move(x), &y, add); }
void value_to(Comp& c, int i, const V& v) {
    Value& f = c.f[i]; const char k = c.type().fields[i].kind; switch (k) {
        case 'o': f.none = v.none(); if (f.none) break; [[fallthrough]]; case 'b': f.b = truth(v); break; case 's': case 'c': case 'm': case 'e': case '6': f.s = data(v); break; case 'u': f.n = (uint64_t)integer(v); break; case 't': { auto p = to_vec(v); f.s = text_of(p[0]); f.n = (uint64_t)integer(p[1]); break; } case 'p': { auto p = to_vec(v); f.b = truth(p[0]); f.s = text_of(p[1]); break; }
        case 'L': for (auto& x : to_vec(v)) c.in.push_back(comp(x)); break; case 'T': { Template t; for (auto& x : to_vec(v)) { auto p = to_vec(x); t.push_back({truth(p[0]), text_of(p[1]), (uint32_t)integer(p[2])}); } (i ? c.pair : c.single) = std::move(t); break; }
        case 'K': for (auto& x : to_vec(v)) { auto p = to_vec(x); Special s; for (auto& y : to_vec(p[1])) s.ids.push_back((uint32_t)integer(y)); for (auto& y : to_vec(p[2])) s.tokens.push_back(text_of(y)); c.specials[text_of(p[0])] = s; } break; }
}
std::string debug(View s) {                        // as Rust's {:?}
    static const Set hidden(of_groups(" Cc Cf Cn Co Cs Zl Zp Zs ")); std::string o = "\""; for (size_t i = 0; i < s.size();) { const uint32_t c = decode(s.data(), i); if (c == '"' || c == '\\') { o += '\\'; o += (char)c; } else if (c == '\n') o += "\\n"; else if (c == '\r') o += "\\r"; else if (c == '\t') o += "\\t"; else if (!c) o += "\\0"; else if (c != ' ' && hidden.has(c)) { char q[16]; std::snprintf(q, 16, "\\u{%x}", c); o += q; } else put(o, c); } return o + "\"";
}
[[noreturn]] void system_error(int code) {
#ifdef _WIN32
    wchar_t q[512]; DWORD n = FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, (DWORD)code, 0x800, q, 512, nullptr); while (n && (q[n - 1] == '\n' || q[n - 1] == '\r' || q[n - 1] == ' ')) --n; fail(from_wide(q, n) + " (os error " + std::to_string(code) + ")");
#else
    fail(std::string(std::strerror(code)) + " (os error " + std::to_string(code) + ")");
#endif
}
std::string file_text(const std::string& path) {
#ifdef _WIN32
    HANDLE h = CreateFileW(wide_text(path).c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr); if (h == INVALID_HANDLE_VALUE) system_error((int)GetLastError()); std::string o; static const DWORD PART = 1 << 20; for (;;) { const size_t was = o.size(); o.resize(was + PART); DWORD n = 0; const bool ok = ReadFile(h, &o[was], PART, &n, nullptr); const int e = ok ? 0 : (int)GetLastError(); o.resize(was + n); if (!ok) { CloseHandle(h); system_error(e); } if (!n) break; } CloseHandle(h);
#else
    FILE* f = std::fopen(path.c_str(), "rb"); if (!f) system_error(errno); std::string o; char q[65536]; size_t n; while ((n = std::fread(q, 1, sizeof q, f))) o.append(q, n); const int e = std::ferror(f) ? errno : 0; std::fclose(f); if (e) system_error(e);
#endif
    if (valid(o) != o.size()) fail("stream did not contain valid UTF-8"); return o;
}
void file_write(const std::string& path, const std::string& s) {
#ifdef _WIN32
    HANDLE h = CreateFileW(wide_text(path).c_str(), GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, CREATE_ALWAYS, 0, nullptr); if (h == INVALID_HANDLE_VALUE) system_error((int)GetLastError()); for (size_t i = 0; i < s.size();) { DWORD n = 0; if (!WriteFile(h, s.data() + i, (DWORD)std::min<size_t>(s.size() - i, 1 << 20), &n, nullptr)) { const int e = (int)GetLastError(); CloseHandle(h); system_error(e); } i += n; } CloseHandle(h);
#else
    FILE* f = std::fopen(path.c_str(), "wb"); if (!f) system_error(errno); const size_t n = std::fwrite(s.data(), 1, s.size(), f); const int e = errno; if (std::fclose(f) || n != s.size()) system_error(e);
#endif
}
bool fill(Vocab& v, const V& d) { auto& es = unwrapped(d).as<DictObj>()->es; v.room(es.size()); uint64_t n; for (auto& e : es) if (e.k.set()) { const V& k = unwrapped(e.k); if (!k.is(K_STR) || !whole(e.v, UINT32_MAX, n) || valid(k.as<StrObj>()->s) != k.as<StrObj>()->s.size()) return false; v.put(k, (uint32_t)n); } return true; }
V dict_of(Vocab& v) { V d = dict(); for (auto x : v.ordered()) setitem(d, x->s, big(x->id)); if (std::vector<const Vocab::E*> o = v.ordered(); o.size() != v.e.size()) for (auto& x : v.e) setitem(d, x.s, big(x.id)); return d; }
std::vector<uint32_t> ids_of(const V& v) { std::vector<uint32_t> r; uint64_t n; for (auto& x : to_vec(v)) { if (!whole(x, UINT32_MAX, n)) raise(E_TypeError, "ids"); r.push_back((uint32_t)n); } return r; }
struct Stream { bool skip; std::vector<uint32_t> ids; std::string prefix; size_t at = 0; };
Encoding encoding_from(const J& j) {
    Encoding e; auto list_ = [&](const char* k, auto& to, auto f) { const J& x = j_need(j, k); if (x.k != J::ARR) not_a(x, "a sequence"); for (uint32_t i = 0; i < x.n; ++i) to.push_back(f(x.in[i])); }; auto n32 = [](const J& x) { return (uint32_t)j_uint(x, "u32"); };
    list_("ids", e.ids, n32); list_("type_ids", e.types, n32); list_("tokens", e.tokens, [](const J& x) { return str(j_text(x)); }); list_("words", e.words, [](const J& x) { return x.k == J::NIL ? NO_WORD : j_uint(x, "u32"); }); list_("offsets", e.offsets, [](const J& x) { if (x.k != J::ARR || x.n != 2) not_a(x, "a tuple of size 2"); return std::pair<size_t, size_t>{(size_t)j_uint(x.in[0]), (size_t)j_uint(x.in[1])}; }); list_("special_tokens_mask", e.special, n32); list_("attention_mask", e.attention, n32); list_("overflowing", e.more, encoding_from);
    const J& r = j_need(j, "sequence_ranges"); if (r.k != J::OBJ) not_a(r, "a map"); for (uint32_t i = 0; i < r.n; ++i) e.ranges[std::stoull(std::string(r.in[2 * i].text()))] = {(size_t)j_uint(j_need(r.in[2 * i + 1], "start")), (size_t)j_uint(j_need(r.in[2 * i + 1], "end"))}; const size_t n = e.ids.size(); if (e.types.size() != n || e.tokens.size() != n || e.words.size() != n || e.offsets.size() != n || e.special.size() != n || e.attention.size() != n) wrong_json("lists of different lengths"); return e;
}
void write(Writer& w, const Encoding& e) {
    auto row = [&](const char* k, auto& v, auto f) { w.field(k, [&] { w.open('['); for (auto& x : v) w.item('[', [&] { f(x); }); w.close(']'); }); }; auto n = [&](uint64_t x) { if (x == NO_WORD) w.nil(); else w.number(x); };
    w.structure("Encoding", false, [&] { row("ids", e.ids, n); row("type_ids", e.types, n); row("tokens", e.tokens, [&](const V& x) { w.text(Vocab::view(x)); }); row("words", e.words, n); row("offsets", e.offsets, [&](auto& x) { w.open('['); w.item('[', [&] { w.number(x.first); }); w.item('[', [&] { w.number(x.second); }); w.close(']'); }); row("special_tokens_mask", e.special, n); row("attention_mask", e.attention, n); row("overflowing", e.more, [&](auto& x) { write(w, x); });
        w.field("sequence_ranges", [&] { w.open('{'); for (auto& [k, x] : e.ranges) w.key(std::to_string(k), [&] { w.structure("Range", false, [&] { w.field("start", [&] { w.number(x.first); }); w.field("end", [&] { w.number(x.second); }); }); }); w.close('}'); }); });
}
}
V mod_tok() {
    V m = new_module("_tok", {});
    def(m, "setup", FN { panic_class = a[0]; normalize_hook = a[1]; pre_tokenize_hook = a[2]; decode_hook = a[3]; return V::Nil(); });
    def(m, "utf8", FN { const std::string& s = unwrapped(a[0]).as<StrObj>()->s; return V::Bool(valid(s) == s.size()); });
    def(m, "read", FN { return str(file_text(data(a[0]))); }); def(m, "write", FN { file_write(data(a[0]), data(a[1])); return V::Nil(); }); def(m, "regex", FN { Pattern p(text_of(a[0]), true); return V::Nil(); });
    def(m, "alphabet", FN { std::vector<V> r; for (uint32_t c : byte_chars()) { std::string s; put(s, c); r.push_back(str(s)); } return list(std::move(r)); });
    // normalizers, pre-tokenizers, post-processors, decoders
    def(m, "comp", FN { auto c = std::make_shared<Comp>(); c->family = (Family)integer(a[0]); const std::string n = data(a[1]); auto& all = types(); c->kind = -1; for (int i = 0; i < CUSTOM; ++i) if (all[i].family == c->family && n == all[i].name) c->kind = i; if (c->kind < 0) fail(n); auto v = to_vec(a[2]); c->f.resize(v.size()); for (size_t i = 0; i < v.size(); ++i) value_to(*c, (int)i, v[i]); c->ready(); c->added_single = c->added(c->single); c->added_pair = c->added(c->pair); return owned(c); });
    def(m, "custom", FN { auto c = std::make_shared<Comp>(); c->family = (Family)integer(a[0]); c->kind = CUSTOM; c->custom = a[1]; return owned(c); });
    def(m, "comp_load", FN { const Family f = (Family)integer(a[0]); return loaded(data(a[1]), data(a[2]), E_Exception, [&](Doc&, const J& j) { return owned(comp_top(j, f)); }); });
    def(m, "comp_text", FN { return written(*comp(a[0]), a[1]); });
    def(m, "comp_name", FN { Comp& c = *comp(a[0]); return str(c.kind == CUSTOM ? "" : c.type().name); });
    def(m, "comp_get", FN { Comp& c = *comp(a[0]); const int i = c.field(data(a[1])); const Value& v = c.f[i]; switch (c.type().fields[i].kind) { case 'o': if (v.none) return V::Nil(); [[fallthrough]]; case 'b': return V::Bool(v.b); case 'u': return big(v.n); case 't': return tuple({str(v.s), big(v.n)}); case 'T': { std::string o; for (auto& x : i ? c.pair : c.single) o += (o.empty() ? "" : ", ") + (x.special ? "SpecialToken { id: " + debug(x.id) : "Sequence { id: " + x.id) + ", type_id: " + std::to_string(x.type) + " }"; return str("Template([" + o + "])"); } default: return str(v.s); } });
    def(m, "comp_set", FN { Comp& c = *comp(a[0]); value_to(c, c.field(data(a[1])), a[2]); return V::Nil(); });
    def(m, "comp_len", FN { return big(comp(a[0])->in.size()); }); def(m, "comp_item", FN { auto& in = comp(a[0])->in; const size_t i = (size_t)integer(a[1]); return i < in.size() ? owned(in[i]) : V::Nil(); }); def(m, "comp_copy", FN { return owned(comp(a[0])->copy()); });
    def(m, "comp_put", FN { auto& in = comp(a[0])->in; const size_t i = (size_t)integer(a[1]); if (i >= in.size()) return V::Bool(false); CompP n = comp(a[2])->copy(); *in[i] = std::move(*n); return V::Bool(true); });
    def(m, "added", FN { return big(comp(a[0])->added_tokens(truth(a[1]))); });
    def(m, "process", FN { Encoding b; if (!a[2].none()) b = enc(a[2]); return of(processed(*comp(a[0]), enc(a[1]), a[2].none() ? nullptr : &b, truth(a[3]))); });
    def(m, "decode", FN { Strings t; for (auto& x : to_vec(a[1])) t.push_back(text_of(x)); comp(a[0])->decode(t); std::string o; for (auto& x : t) o += x; return str(o); });
    def(m, "normalize", FN { const CompP c = comp(a[0]); c->normalize(norm(a[1])); return V::Nil(); }); def(m, "normalize_str", FN { Norm n(text_of(a[1])); const CompP c = comp(a[0]); c->normalize(n); return text(n.text()); }); def(m, "pre_tokenize", FN { const CompP c = comp(a[0]); c->pre_tokenize(pieces(a[1])); return V::Nil(); });
    // NormalizedString: a handle whose text may be gone
    def(m, "norm", FN { return of(Norm(text_of(a[0]))); }); def(m, "norm_text", FN { return text(norm(a[0]).text()); }); def(m, "norm_original", FN { return text(norm(a[0]).original()); });
    def(m, "norm_do", FN { Norm& n = norm(a[0]); switch (integer(a[1])) { case 0: n.compose(true, false); break; case 1: n.compose(false, false); break; case 2: n.compose(true, true); break; case 3: n.compose(false, true); break; case 4: n.cases(lower_cases()); break; case 5: n.cases(upper_cases()); break; case 6: n.strip(true, false); break; case 7: n.strip(false, true); break; case 8: n.strip(true, true); break; default: n.change({}, chars_in(n.text())); } return V::Nil(); });
    def(m, "norm_add", FN { Norm& n = norm(a[0]); if (truth(a[2])) n.prepend(text_of(a[1])); else n.append(text_of(a[1])); return V::Nil(); });
    def(m, "norm_len", FN { return big(norm(a[0]).size()); });
    def(m, "norm_slice", FN {                    // characters b..e, or None
        Norm& n = norm(a[0]); const uint64_t x = (uint64_t)integer(a[1]), y = (uint64_t)integer(a[2]); View t = n.text(); uint64_t k = 0; size_t b = SIZE_MAX, e = SIZE_MAX; if (!x && !y) b = e = 0; if (x == y) { for (size_t i = 0; i < t.size(); ++k) { if (k == x) { b = e = i; break; } decode(t.data(), i); } } else for (size_t i = 0; i < t.size() && (y < x || k < y); ++k) { const size_t at = i; decode(t.data(), i); if (k >= x) { if (b == SIZE_MAX) b = at; e = i; } }
        Norm r = n; return b == SIZE_MAX || !n.slice(b, e, r) ? V::Nil() : of(std::move(r)); });
    def(m, "norm_filter", FN { Norm n = norm(a[0]); const V f = a[1]; n.filter([&](uint32_t c) { std::string s; put(s, c); return truth(callv(f, str(s))); }); norm(a[0]) = std::move(n); return V::Nil(); });
    def(m, "norm_each", FN { const Norm n = norm(a[0]); const V f = a[1]; n.each([&](uint32_t c) { std::string s; put(s, c); callv(f, str(s)); }); return V::Nil(); });
    def(m, "norm_map", FN { Norm n = norm(a[0]); const V f = a[1]; n.map([&](uint32_t c) { std::string s; put(s, c); const V r = callv(f, str(s)); size_t i = 0; return decode(text_of(r).data(), i); }); norm(a[0]) = std::move(n); return V::Nil(); });
    def(m, "norm_split", FN { Norm& n = norm(a[0]); const Pattern p = pattern_of(a[1]); Founds f = p.s.empty() && !p.is_regex ? Founds{{0, chars_in(n.text()), false}} : p.find(n.text()); if (!n.edge(f.back().e)) panic("NormalizedString bad split"); std::vector<V> r; for (auto& x : n.split(std::move(f), (int)integer(a[2]))) r.push_back(of(std::move(x))); return list(std::move(r)); });
    def(m, "norm_replace", FN { Norm& n = norm(a[0]); const Pattern p = pattern_of(a[1]); if (p.s.empty() && !p.is_regex) return V::Nil(); n.replace(p.find(n.text()), text_of(a[2])); return V::Nil(); });
    // PreTokenizedString
    def(m, "pieces", FN { return handle<Pieces**>(new Pieces*(new Pieces(Norm(text_of(a[0])))), [](Pieces** p) { delete *p; delete p; }); });
    def(m, "pieces_split", FN { Pieces& p = pieces(a[0]); const V f = a[1]; std::vector<Piece> was = std::move(p.in), o; p.in.clear(); int64_t i = -1; for (auto& x : was) { ++i; if (x.done) { o.push_back(std::move(x)); continue; } const V r = callv(f, V::Int(i), of(std::move(x.n))); for (auto& y : to_vec(r)) if (Norm& n = norm(y); n.size()) o.push_back({n}); } pieces(a[0]).in = std::move(o); return V::Nil(); });
    def(m, "pieces_normalize", FN { const V f = a[1]; for (size_t i = 0; i < pieces(a[0]).in.size(); ++i) { if (pieces(a[0]).in[i].done) continue; Norm n = pieces(a[0]).in[i].n; { V h = handle<Norm**>(new Norm*(&n), [](Norm** x) { delete x; }); struct End { const V& h; ~End() { *get<Norm**>(h) = nullptr; } } end{h}; callv(f, h); } if (i < pieces(a[0]).in.size()) pieces(a[0]).in[i].n = std::move(n); } return V::Nil(); });
    def(m, "pieces_tokenize", FN { const V f = a[1]; for (size_t i = 0; i < pieces(a[0]).in.size(); ++i) { if (pieces(a[0]).in[i].done) continue; const V r = callv(f, text(pieces(a[0]).in[i].n.text())); Tokens t; for (auto& x : to_vec(r)) { auto p = to_vec(x), q = to_vec(p[2]); t.push_back({(uint32_t)integer(p[0]), p[1], (size_t)integer(q[0]), (size_t)integer(q[1])}); } if (i < pieces(a[0]).in.size()) { pieces(a[0]).in[i].t = std::move(t); pieces(a[0]).in[i].done = true; } } return V::Nil(); });
    def(m, "pieces_encoding", FN { return of(to_encoding(pieces(a[0]), a[2].none() ? NO_WORD : (uint64_t)integer(a[2]), (uint32_t)integer(a[1]), CHARS_)); });
    def(m, "pieces_list", FN { Pieces& p = pieces(a[0]); const bool original = truth(a[1]), chars = truth(a[2]); CharOffsets to(*p.original); size_t at = 0; std::vector<V> r; for (auto& x : p.in) { size_t b = x.n.o0, e = x.n.o1; if (!original) { b = at; e = at += x.n.size(); } if (chars) to.move(b, e); r.push_back(tuple({text(x.n.text()), pair(b, e), x.done ? token_rows(x.t) : V::Nil()})); } return list(std::move(r)); });
    // models
    def(m, "bpe", FN {                           // (vocab, merges, cache, dropout, unk, prefix, suffix, fuse, fallback, whole words first); None: a part has the wrong type
        auto b = std::make_shared<Model>(BPE); b->capacity = (size_t)integer(a[2]); if (!a[3].none()) b->dropout = (float)number(a[3]); b->unk = maybe(a[4]); b->prefix = maybe(a[5]); b->suffix = maybe(a[6]); b->fuse = truth(a[7]); b->fallback = truth(a[8]); b->whole = truth(a[9]); if (!fill(b->v, a[0])) return V::Nil();
        MergeList l; for (auto& x : to_vec(a[1])) { if (!x.is(K_TUPLE)) return V::Nil(); auto p = to_vec(x); if (p.size() != 2 || !unwrapped(p[0]).is(K_STR) || !unwrapped(p[1]).is(K_STR)) return V::Nil(); l.push_back({text_of(p[0]), text_of(p[1])}); } b->set_merges(l); gc_weight((uint32_t)std::min<size_t>(b->v.e.size() / 4, 100000)); return owned(b); });
    def(m, "wordpiece", FN { auto b = std::make_shared<Model>(WORDPIECE); if (!fill(b->v, a[0])) return V::Nil(); b->unk = text_of(a[1]); b->prefix = text_of(a[2]); b->most_chars = (size_t)integer(a[3]); return owned(b); });
    def(m, "wordlevel", FN { auto b = std::make_shared<Model>(WORDLEVEL); if (!fill(b->v, a[0])) return V::Nil(); b->unk = text_of(a[1]); return owned(b); });
    def(m, "unigram", FN { auto b = std::make_shared<Model>(UNIGRAM); for (auto& x : to_vec(a[0])) { auto p = to_vec(x); b->list.push_back({str(text_of(p[0])), number(p[1])}); } if (!a[1].none()) b->unk_id = (uint64_t)integer(a[1]); b->fallback = truth(a[2]); if (!a[3].none()) b->alpha = number(a[3]); if (!a[4].none()) b->nbest = (uint64_t)integer(a[4]); b->set_list(); return owned(b); });
    def(m, "model_load", FN { return loaded(data(a[0]), data(a[1]), E_Exception, [&](Doc&, const J& j) { return owned(within(j, [&] { return model_from(j); })); }); });
    def(m, "model_text", FN { return written(model_of(a[0]), a[1]); }); def(m, "model_name", FN { return str(MODELS[model_of(a[0]).kind]); });
    def(m, "model_get", FN { Model& b = model_of(a[0]); const std::string k = data(a[1]); if (k == "dropout") return b.dropout ? V::Flt(*b.dropout) : V::Nil(); if (k == "unk_token") return maybe(b.unk); if (k == "continuing_subword_prefix") return maybe(b.prefix); if (k == "end_of_word_suffix") return maybe(b.suffix); if (k == "fuse_unk") return V::Bool(b.fuse); if (k == "byte_fallback") return V::Bool(b.fallback); if (k == "ignore_merges") return V::Bool(b.whole); if (k == "max_input_chars_per_word") return big(b.most_chars); if (k == "alpha") return b.alpha ? V::Flt(*b.alpha) : V::Nil(); return b.nbest ? big(*b.nbest) : V::Nil(); });
    def(m, "model_set", FN { Model& b = model_of(a[0]); const std::string k = data(a[1]); const V& v = a[2]; if (k == "dropout") { b.dropout.reset(); if (!v.none()) b.dropout = (float)number(v); } else if (k == "unk_token") b.unk = maybe(v); else if (k == "continuing_subword_prefix") b.prefix = maybe(v); else if (k == "end_of_word_suffix") b.suffix = maybe(v); else if (k == "fuse_unk") b.fuse = truth(v); else if (k == "byte_fallback") b.fallback = truth(v); else if (k == "ignore_merges") b.whole = truth(v); else if (k == "max_input_chars_per_word") b.most_chars = (size_t)integer(v); else if (k == "alpha") { b.alpha.reset(); if (!v.none()) b.alpha = number(v); } else { b.nbest.reset(); if (!v.none()) b.nbest = (uint64_t)integer(v); } return V::Nil(); });
    def(m, "model_tokenize", FN { return token_rows(model_of(a[0]).tokenize(text_of(a[1]))); }); def(m, "model_id", FN { auto x = model_of(a[0]).v.get(text_of(a[1])); return x ? big(x->id) : V::Nil(); }); def(m, "model_token", FN { const V* v = model_of(a[0]).token((uint64_t)integer(a[1])); return v ? *v : V::Nil(); });
    def(m, "model_cache", FN { Model& b = model_of(a[0]); if (a[1].none()) b.cache.clear(); else { b.capacity = (size_t)integer(a[1]); while (b.cache.size() > b.capacity) b.cache.erase(b.cache.begin()); } return V::Nil(); });
    def(m, "model_files", FN {                   // what save() writes: [(end of the name, text)]
        Model& b = model_of(a[0]); if (b.kind == UNIGRAM) return list({tuple({str("unigram.json"), written(b, V::Int(1))})}); std::string v; if (b.kind == WORDPIECE) { std::vector<const Vocab::E*> o; for (auto& x : b.v.e) o.push_back(&x); std::stable_sort(o.begin(), o.end(), [](auto x, auto y) { return x->id < y->id; }); for (auto x : o) { v += Vocab::view(x->s); v += '\n'; } return list({tuple({str("vocab.txt"), str(v)})}); }
        Writer w(Writer::JSON); w.open('{'); for (auto x : b.v.ordered()) w.key(Vocab::view(x->s), [&] { w.number(x->id); }); w.close('}'); V first = tuple({str("vocab.json"), str(w.o)}); if (b.kind != BPE) return list({first}); std::vector<const Pairs::E*> o; for (auto& x : b.merges.t) if (x.k != UINT64_MAX) o.push_back(&x); std::sort(o.begin(), o.end(), [](auto x, auto y) { return x->a < y->a; }); v = "#version: 0.2\n"; for (auto x : o) { v += Vocab::view(*b.v.token((uint32_t)(x->k >> 32))); v += ' '; v += Vocab::view(*b.v.token((uint32_t)x->k)); v += '\n'; } return list({first, tuple({str("merges.txt"), str(v)})}); });
    def(m, "read_json_vocab", FN { return loaded(data(a[0]), data(a[1]), E_Exception, [&](Doc&, const J& j) { if (j.k != J::OBJ) fail(data(a[1]) + "Bad vocabulary json file"); V d = dict(); for (uint32_t i = 0; i < j.n; ++i) { const J& x = j.in[2 * i + 1]; if (x.k == J::INT || x.k == J::NUM) fail(data(a[1]) + "Bad vocabulary json file"); if (x.k == J::UINT) setitem(d, text(j.in[2 * i].text()), big((uint32_t)x.u)); } return d; }); });
    def(m, "read_lines_vocab", FN { const std::string s = data(a[0]); V d = dict(); uint32_t n = 0; for (size_t i = 0; i < s.size(); ++n) { View l = line_of(s, i); while (!l.empty()) { size_t k = before(l.data(), l.size()), q = k; if (!blank(decode(l.data(), q))) break; l = l.substr(0, k); } setitem(d, text(l), big(n)); } return d; });
    def(m, "read_merges", FN { const std::string s = data(a[0]); MergeList l; size_t rank = 0; for (size_t i = 0; i < s.size();) add_merge(l, line_of(s, i), rank); std::vector<V> r; for (auto& x : l) r.push_back(tuple({str(x.first), str(x.second)})); return list(std::move(r)); });
    // Encoding
    def(m, "enc", FN { return of(Encoding()); }); def(m, "enc_len", FN { return big(enc(a[0]).size()); }); def(m, "enc_text", FN { Writer w(Writer::JSON); write(w, enc(a[0])); return str(w.o); }); def(m, "enc_load", FN { return loaded(data(a[0]), data(a[1]), E_Exception, [&](Doc&, const J& j) { return of(encoding_from(j)); }); });
    def(m, "enc_get", FN {
        Encoding& e = enc(a[0]); switch (integer(a[1])) {
            case 0: return numbers(e.ids); case 1: return numbers(e.types); case 2: return list(e.tokens); case 3: return numbers(e.words); case 4: { std::vector<V> r; r.reserve(e.size()); for (auto& x : e.offsets) r.push_back(pair(x.first, x.second)); return list(std::move(r)); } case 5: return numbers(e.special); case 6: return numbers(e.attention); case 7: { std::vector<V> r; for (auto& x : e.more) r.push_back(of(x)); return list(std::move(r)); }
            case 8: { std::vector<uint64_t> r(e.size(), NO_WORD); const size_t n = e.ranges.empty() ? 1 : e.ranges.size(); for (size_t s = 0; s < n; ++s) { auto x = e.range(s); for (size_t i = x.first; i < x.second && i < r.size(); ++i) r[i] = s; } return numbers(r); } default: return big(e.ranges.empty() ? 1 : e.ranges.size()); } });
    def(m, "enc_sequence", FN { enc(a[0]).sequence((size_t)integer(a[1])); return V::Nil(); });
    def(m, "enc_merge", FN { std::vector<Encoding> e; for (auto& x : to_vec(a[0])) e.push_back(enc(x)); return of(merged(std::move(e), truth(a[1]))); });
    def(m, "enc_word", FN { Encoding& e = enc(a[0]); size_t b, n; if (!e.word_tokens((uint64_t)integer(a[1]), (size_t)integer(a[2]), b, n)) return V::Nil(); return truth(a[3]) ? pair(e.offsets[b].first, e.offsets[n - 1].second) : pair(b, n); });
    def(m, "enc_token", FN { Encoding& e = enc(a[0]); const size_t i = (size_t)integer(a[1]); size_t s; if (!e.sequence_of(i, s)) return V::Nil(); const int64_t what = integer(a[2]); if (!what) return big(s); if (i >= e.size()) return V::Nil(); if (what == 1) return pair(e.offsets[i].first, e.offsets[i].second); return e.words[i] == NO_WORD ? V::Nil() : big(e.words[i]); });
    def(m, "enc_char", FN { Encoding& e = enc(a[0]); size_t t, s; if (!e.char_token((size_t)integer(a[1]), (size_t)integer(a[2]), t)) return V::Nil(); if (!truth(a[3])) return big(t); return !e.sequence_of(t, s) || e.words[t] == NO_WORD ? V::Nil() : big(e.words[t]); });
    def(m, "enc_pad", FN { enc(a[0]).pad((size_t)integer(a[1]), (uint32_t)integer(a[2]), (uint32_t)integer(a[3]), str(text_of(a[4])), truth(a[5])); return V::Nil(); }); def(m, "enc_truncate", FN { enc(a[0]).truncate((size_t)integer(a[1]), (size_t)integer(a[2]), truth(a[3])); return V::Nil(); });
    // Tokenizer
    def(m, "tok", FN { auto t = std::make_unique<Tok>(); t->model = *get<std::shared_ptr<Model>*>(a[0]); return handle<Tok*>(t.release(), [](Tok* t) { delete t; }); });
    def(m, "tok_load", FN { return loaded(data(a[0]), data(a[1]), a[2], [&](Doc& d, const J& j) { auto t = tok_from(d, j); gc_weight((uint32_t)std::min<size_t>(t->model->v.e.size() / 4, 100000)); return handle<Tok*>(t.release(), [](Tok* t) { delete t; }); }); });
    def(m, "tok_text", FN { return written(tok(a[0]), a[1]); });
    def(m, "tok_model", FN { Tok& t = tok(a[0]); if (a[1].none()) return owned(t.model); t.model = *get<std::shared_ptr<Model>*>(a[1]); return V::Nil(); });
    def(m, "tok_part", FN { CompP& p = tok(a[0]).part[integer(a[1])]; return p ? owned(p) : V::Nil(); }); def(m, "tok_put", FN { Tok& t = tok(a[0]); const int64_t i = integer(a[1]); CompP c; if (!a[2].none()) c = comp(a[2]); if (i == NORMALIZER) t.set_normalizer(c); else t.part[i] = c; return V::Nil(); });
    def(m, "encode", FN { return of(encoded(tok(a[0]), a[1], a[2], truth(a[3]), (OffsetKind)integer(a[4]))); });
    def(m, "encode_batch", FN { Tok& t = tok(a[0]); const bool add = truth(a[2]); const OffsetKind k = (OffsetKind)integer(a[3]); std::vector<Encoding> r; const V none = V::Nil(); for (auto& x : to_vec(a[1])) { if (x.is(K_TUPLE)) { auto p = to_vec(x); r.push_back(encoded(t, p[0], p.size() > 1 ? p[1] : none, add, k)); } else r.push_back(encoded(t, x, none, add, k)); } if (t.padding) pad(r, *t.padding); std::vector<V> o; for (auto& x : r) o.push_back(of(std::move(x))); return list(std::move(o)); });
    def(m, "tok_process", FN { Encoding b; if (!a[2].none()) b = enc(a[2]); return of(tok(a[0]).finish(enc(a[1]), a[2].none() ? nullptr : &b, truth(a[3]))); });
    def(m, "tok_decode", FN { return str(tok(a[0]).decode(ids_of(a[1]), truth(a[2]))); });
    def(m, "tok_id", FN { uint32_t id; return tok(a[0]).id_of(text_of(a[1]), id) ? big(id) : V::Nil(); }); def(m, "tok_token", FN { Tok& t = tok(a[0]); const uint32_t id = (uint32_t)integer(a[1]); if (auto f = t.tokens.find(id); f != t.tokens.end()) { auto c = t.changed.find(id); return str(c == t.changed.end() ? f->second.content : c->second); } const V* v = t.model->token(id); return v ? *v : V::Nil(); });
    def(m, "tok_vocab", FN { Tok& t = tok(a[0]); V d = dict_of(t.model->v); if (truth(a[1])) { std::vector<std::pair<uint32_t, const std::string*>> o; for (auto& [s, id] : t.ids) o.push_back({id, &s}); std::sort(o.begin(), o.end(), [](auto& x, auto& y) { return x.first != y.first ? x.first < y.first : *x.second < *y.second; }); for (auto& x : o) setitem(d, str(*x.second), big(x.first)); } return d; });
    def(m, "tok_size", FN { Tok& t = tok(a[0]); size_t n = t.model->size(); if (truth(a[1])) for (auto& x : t.ids) n += !t.model->v.get(x.first); return big(n); });
    def(m, "tok_add", FN { std::vector<Added> all; for (auto& x : to_vec(a[1])) { auto p = to_vec(x); all.push_back({text_of(p[0]), truth(p[1]), truth(p[2]), truth(p[3]), truth(p[4]), truth(p[5])}); } return big(tok(a[0]).add(all)); });
    def(m, "tok_added", FN { std::vector<V> r; for (auto& [id, t] : tok(a[0]).tokens) r.push_back(tuple({big(id), str(t.content), V::Bool(t.word), V::Bool(t.left), V::Bool(t.right), V::Bool(t.norm), V::Bool(t.special)})); return list(std::move(r)); });
    def(m, "tok_special", FN { Tok& t = tok(a[0]); if (a[1].none()) return V::Bool(t.encode_special); t.encode_special = truth(a[1]); return V::Nil(); });
    def(m, "tok_cut", FN { Tok& t = tok(a[0]); if (a.n == 1) { if (!t.cut) return V::Nil(); V d = dict(); setitem(d, str("max_length"), big(t.cut->most)); setitem(d, str("stride"), big(t.cut->stride)); setitem(d, str("strategy"), str(STRATEGIES[t.cut->how][1])); setitem(d, str("direction"), str(t.cut->left ? "left" : "right")); return d; } if (a[1].none()) { t.cut.reset(); return V::Nil(); }
        Truncation c{(size_t)integer(a[1]), (int)integer(a[3]), (size_t)integer(a[2]), truth(a[4])}; const size_t n = t.part[POST_PROCESSOR] ? t.part[POST_PROCESSOR]->added_tokens(false) : 0, left = c.most - n; if (left < c.stride) raise(E_ValueError, "tokenizer stride set to " + std::to_string(c.stride) + ", which is greater than or equal to its effective max length of " + std::to_string(left) + " (= " + std::to_string(c.most) + " original max length - " + std::to_string(n) + " added special tokens), "); t.cut = c; return V::Nil(); });
    def(m, "tok_pad", FN { Tok& t = tok(a[0]); if (a.n == 1) { if (!t.padding) return V::Nil(); auto& p = *t.padding; V d = dict(); setitem(d, str("length"), p.to ? big(*p.to) : V::Nil()); setitem(d, str("pad_to_multiple_of"), p.multiple ? big(*p.multiple) : V::Nil()); setitem(d, str("pad_id"), big(p.id)); setitem(d, str("pad_token"), str(p.token)); setitem(d, str("pad_type_id"), big(p.type)); setitem(d, str("direction"), str(p.left ? "left" : "right")); return d; } if (a[1].none()) { t.padding.reset(); return V::Nil(); }
        Padding p; p.left = truth(a[1]); if (!a[2].none()) p.multiple = (uint64_t)integer(a[2]); p.id = (uint32_t)integer(a[3]); p.type = (uint32_t)integer(a[4]); p.token = text_of(a[5]); if (!a[6].none()) p.to = (uint64_t)integer(a[6]); t.padding = p; return V::Nil(); });
    // DecodeStream
    def(m, "stream", FN { return owned(Stream{truth(a[1]), ids_of(a[0]), "", 0}); }); def(m, "stream_copy", FN { return owned(Stream(*get<Stream*>(a[0]))); });
    def(m, "stream_step", FN {
        Stream& s = *get<Stream*>(a[0]); Tok& t = tok(a[1]); auto cut = [](const std::string& x) { return x.size() >= 3 && !x.compare(x.size() - 3, 3, "\xEF\xBF\xBD"); }; if (s.prefix.empty() && !s.ids.empty()) { std::string p = t.decode(s.ids, s.skip); if (!cut(p)) { s.prefix = p; s.at = s.ids.size(); } }
        for (uint32_t x : ids_of(a[2])) s.ids.push_back(x); const std::string o = t.decode(s.ids, s.skip); if (o.size() <= s.prefix.size() || cut(o)) return V::Nil(); if (o.compare(0, s.prefix.size(), s.prefix)) fail("Invalid prefix encountered while decoding stream. Token ID: " + std::to_string(s.ids.back()) + ", Expected prefix: '" + s.prefix + "', Actual string: '" + o + "'");
        const V r = str(o.substr(s.prefix.size())); const size_t n = s.ids.size() - s.at; s.ids.erase(s.ids.begin(), s.ids.begin() + s.at); s.prefix = t.decode(s.ids, s.skip); s.at = n; return r; });
    return m;
}
}
