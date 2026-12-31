// _tik: the half of tiktoken written in Rust, for pylib/tiktoken/_tiktoken.py: byte pair encoding, and the regular expressions that cut the text before it.
#include "viper_ext.hpp"
#include <array>
#include <bitset>
#include <map>
#include <set>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
#include "tik_tables.inc"
typedef uint32_t Rank; const Rank NO_RANK = UINT32_MAX;
// ---------- sets of characters ----------
typedef std::vector<std::pair<uint32_t, uint32_t>> Spans;      // sorted, apart from each other
const uint32_t LAST = 0x10FFFF;
Spans tidy(Spans s) { std::sort(s.begin(), s.end()); Spans r; for (auto& x : s) if (!r.empty() && x.first <= r.back().second + 1) r.back().second = std::max(r.back().second, x.second); else r.push_back(x); return r; }
Spans invert(const Spans& s) { Spans r; uint32_t at = 0; for (auto& x : s) { if (x.first > at) r.push_back({at, x.first - 1}); at = x.second + 1; } if (at <= LAST) r.push_back({at, LAST}); return r; }
Spans both(Spans a, const Spans& b) { a = invert(a); for (auto& x : invert(b)) a.push_back(x); return invert(tidy(a)); }
Spans either(Spans a, const Spans& b) { a.insert(a.end(), b.begin(), b.end()); return tidy(a); }
template <size_t N> Spans listed(const uint32_t (&t)[N]) { Spans r; for (size_t i = 0; i < N; i += 2) r.push_back({t[i], t[i + 1]}); return r; }
Spans of_groups(const std::string& names) {        // " Lu Ll "
    std::vector<bool> in; size_t b = 0; const std::string all = GROUPS; while (b < all.size()) { size_t e = std::min(all.find(' ', b), all.size()); in.push_back(names.find(" " + all.substr(b, e - b) + " ") != std::string::npos); b = e + 1; }
    Spans r; const size_t n = sizeof RUNS / sizeof *RUNS; for (size_t i = 0; i < n; ++i) if (in[RUNS[i] & 31]) r.push_back({RUNS[i] >> 5, i + 1 < n ? (RUNS[i + 1] >> 5) - 1 : LAST}); return tidy(r);
}
const Spans& digits() { static const Spans s = of_groups(" Nd "); return s; }
const Spans& words() { static const Spans s = either(of_groups(" Lu Ll Lt Lm Lo Mn Mc Me Nd Nl Pc "), listed(WORD_TOO)); return s; }
const Spans& spaces() { static const Spans s = {{9, 13}, {32, 32}, {0x85, 0x85}, {0xA0, 0xA0}, {0x1680, 0x1680}, {0x2000, 0x200A}, {0x2028, 0x2029}, {0x202F, 0x202F}, {0x205F, 0x205F}, {0x3000, 0x3000}}; return s; }
struct Set {
    std::array<uint16_t, 0x1100> page{}; std::vector<std::array<uint64_t, 4>> bits;
    explicit Set(const Spans& s) {
        std::map<std::array<uint64_t, 4>, uint16_t> known; size_t at = 0;
        for (uint32_t p = 0; p < 0x1100; ++p) {
            std::array<uint64_t, 4> b{}; while (at < s.size() && s[at].second < p << 8) ++at;
            for (size_t k = at; k < s.size() && s[k].first < (p + 1) << 8; ++k) for (uint32_t c = std::max(s[k].first, p << 8), z = std::min(s[k].second, (p << 8) + 255); c <= z; ++c) b[(c & 255) >> 6] |= 1ull << (c & 63);
            auto [i, fresh] = known.emplace(b, (uint16_t)bits.size()); if (fresh) bits.push_back(b); page[p] = i->second; }
    }
    bool has(uint32_t c) const { return bits[page[c >> 8]][(c & 255) >> 6] >> (c & 63) & 1; }
};
// ---------- regular expressions ----------
struct Bad { bool unknown; std::string what; };      // unknown: right for tiktoken, but not known here
enum Kind_ { EMPTY, SET, SEQ, ALT, REP, LOOK, BEHIND, ATOM, START, END, LINE_START, LINE_END, EDGE, NO_EDGE };
struct Node { Kind_ k = EMPTY; std::vector<Node> in; Spans set; int min = 0, max = 0; char mode = 0; bool no = false; };      // mode: 0 greedy, '?' lazy, '+' keeps what it took
struct Flags { bool i = false, m = false, s = false; };
struct Parser {
    const std::string& p; size_t i = 0; int deep = 0; explicit Parser(const std::string& x) : p(x) {}
    [[noreturn]] void bad(size_t at, const std::string& m) { throw Bad{false, "Parsing error at position " + std::to_string(at) + ": " + m}; }
    [[noreturn]] void unknown(const std::string& m) { throw Bad{true, m}; }
    bool more() const { return i < p.size(); }
    bool eat(const char* s) { size_t n = std::strlen(s); if (p.compare(i, n, s)) return false; i += n; return true; }
    uint32_t next() { unsigned char c = p[i++]; if (c < 0x80) return c; int n = c >= 0xF0 ? 3 : c >= 0xE0 ? 2 : 1; uint32_t r = c & (0x3F >> n); while (n--) r = r << 6 | (p[i++] & 63); return r; }
    static bool cased(uint32_t c) { static const Set s(either(of_groups(" Lu Ll Lt "), Spans{{0x345, 0x345}, {0x2160, 0x217F}, {0x24B6, 0x24E9}})); return s.has(c); }
    Spans fold(const Spans& s) {                      // with the other cases of its letters
        Spans r = s; for (auto& x : s) {
            for (uint32_t c = x.first; c <= std::min(x.second, 127u); ++c) if (uint32_t l = c | 32; l >= 'a' && l <= 'z') { r.push_back({l, l}); r.push_back({l - 32, l - 32}); if (l == 's') r.push_back({0x17F, 0x17F}); if (l == 'k') r.push_back({0x212A, 0x212A}); }
            for (uint32_t c = std::max(x.first, 128u); c <= x.second; ++c) if (cased(c)) unknown("letters that are not ASCII after (?i)"); }
        return tidy(r);
    }
    Spans property(size_t at) {                       // after \p or \P
        std::string n; bool no = p[at + 1] == 'P'; if (!more()) bad(at, "Invalid escape: \\p"); if (p[i] == '{') { size_t e = p.find('}', i); if (e == std::string::npos) bad(at, "Invalid escape: \\p"); n = p.substr(i + 1, e - i - 1); i = e + 1; } else n = p[i++];
        const std::string name = n; if (!n.empty() && n[0] == '^') { no = !no; n.erase(0, 1); } std::string k; for (char c : n) if (c != '_' && c != '-' && c != ' ') k += (char)std::tolower((unsigned char)c); for (const char* pre : {"generalcategory=", "gc=", "script=", "sc="}) if (!k.compare(0, std::strlen(pre), pre)) k.erase(0, std::strlen(pre));
        static const std::map<std::string, std::string> GROUP = {
            {"l", "Lu Ll Lt Lm Lo"}, {"letter", "Lu Ll Lt Lm Lo"}, {"lc", "Lu Ll Lt"}, {"casedletter", "Lu Ll Lt"}, {"m", "Mn Mc Me"}, {"mark", "Mn Mc Me"}, {"n", "Nd Nl No"}, {"number", "Nd Nl No"}, {"p", "Pc Pd Ps Pe Pi Pf Po"}, {"punctuation", "Pc Pd Ps Pe Pi Pf Po"},
            {"punct", "Pc Pd Ps Pe Pi Pf Po"}, {"s", "Sm Sc Sk So"}, {"symbol", "Sm Sc Sk So"}, {"z", "Zs Zl Zp"}, {"separator", "Zs Zl Zp"}, {"c", "Cc Cf Co Cn"}, {"other", "Cc Cf Co Cn"}, {"uppercaseletter", "Lu"}, {"lowercaseletter", "Ll"}, {"titlecaseletter", "Lt"}, {"modifierletter", "Lm"}, {"otherletter", "Lo"},
            {"nonspacingmark", "Mn"}, {"spacingmark", "Mc"}, {"enclosingmark", "Me"}, {"decimalnumber", "Nd"}, {"digit", "Nd"}, {"letternumber", "Nl"}, {"othernumber", "No"}, {"connectorpunctuation", "Pc"}, {"dashpunctuation", "Pd"}, {"openpunctuation", "Ps"}, {"closepunctuation", "Pe"}, {"initialpunctuation", "Pi"},
            {"finalpunctuation", "Pf"}, {"otherpunctuation", "Po"}, {"mathsymbol", "Sm"}, {"currencysymbol", "Sc"}, {"modifiersymbol", "Sk"}, {"othersymbol", "So"}, {"spaceseparator", "Zs"}, {"lineseparator", "Zl"}, {"paragraphseparator", "Zp"}, {"control", "Cc"}, {"format", "Cf"}, {"privateuse", "Co"}, {"unassigned", "Cn"}};
        Spans r; std::string two = k; if (!two.empty()) two[0] = (char)std::toupper((unsigned char)two[0]);
        if (auto g = GROUP.find(k); g != GROUP.end()) r = of_groups(" " + g->second + " "); else if (k.size() == 2 && (std::string(GROUPS) + " ").find(two + " ") != std::string::npos) r = of_groups(" " + two + " ");
        else if (k == "han") r = listed(HAN); else if (k == "any") r = {{0, LAST}}; else if (k == "whitespace") r = spaces(); else unknown("\\p{" + name + "}");
        return no ? invert(r) : r;
    }
    // What follows a backslash: a set, or false with one character in c
    bool escape(Spans& s, uint32_t& c, bool in_set, bool& closed) {      // closed: has the other cases of its letters already
        const size_t at = i++; if (!more()) bad(at, "Backslash without following character"); closed = false; c = next();
        switch (c) {
            case 'd': closed = true; s = digits(); return true; case 'D': closed = true; s = invert(digits()); return true; case 's': closed = true; s = spaces(); return true; case 'S': closed = true; s = invert(spaces()); return true;
            case 'w': closed = true; s = words(); return true; case 'W': closed = true; s = invert(words()); return true; case 'p': case 'P': s = property(at); return true;
            case 'n': c = 10; return false; case 'r': c = 13; return false; case 't': c = 9; return false; case 'f': c = 12; return false; case 'v': c = 11; return false; case 'a': c = 7; return false; case 'e': c = 27; return false; case 'b': if (in_set) { c = 8; return false; } break;
            case 'x': case 'u': case 'U': {
                std::string h; if (more() && p[i] == '{') { size_t e = p.find('}', i); if (e == std::string::npos) bad(at, "Invalid hex escape"); h = p.substr(i + 1, e - i - 1); i = e + 1; } else { size_t n = c == 'x' ? 2 : c == 'u' ? 4 : 8; h = p.substr(i, n); if (h.size() < n) bad(at, "Invalid hex escape"); i += n; }
                if (h.empty() || h.size() > 8 || h.find_first_not_of("0123456789abcdefABCDEF") != std::string::npos) bad(at, "Invalid hex escape"); const unsigned long v = std::stoul(h, nullptr, 16); if (v > LAST || (v >= 0xD800 && v < 0xE000)) bad(at, "Invalid codepoint value"); c = (uint32_t)v; return false; }
            default: if (c >= 128 || (!std::isalnum((int)c) && c != '<' && c != '>')) return false; break;
        }
        if (std::strchr("ABGHKRXZhz<>0123456789gk", (int)c)) unknown("\\" + std::string(1, (char)c) + (in_set ? " in a set" : "")); bad(at, "Invalid escape: \\" + std::string(1, (char)c));
    }
    Spans set(Flags f) {                              // from a [
        const size_t at = i++; if (++deep > 200) unknown("so many nested groups"); const bool no = eat("^"); Spans all, now; char op = 0; bool first = true;
        auto settle = [&] { all = !op ? tidy(now) : op == '&' ? both(all, tidy(now)) : op == '-' ? both(all, invert(tidy(now))) : [&] { Spans n = tidy(now); return either(both(all, invert(n)), both(n, invert(all))); }(); now.clear(); };
        for (;; first = false) {
            if (!more()) bad(at + 1, "Invalid character class");
            if (p[i] == ']' && !first) { ++i; break; }
            if (!first && (p.compare(i, 2, "&&") == 0 || p.compare(i, 2, "--") == 0 || p.compare(i, 2, "~~") == 0)) { char o = p[i]; i += 2; settle(); op = o; continue; }
            Spans s; uint32_t c = 0; bool closed = false, many;
            if (p.compare(i, 2, "[:") == 0) {
                size_t e = p.find(":]", i); if (e == std::string::npos) unknown("this set"); std::string n = p.substr(i + 2, e - i - 2); i = e + 2; bool out = !n.empty() && n[0] == '^'; if (out) n.erase(0, 1);
                static const std::map<std::string, Spans> POSIX = {{"alpha", {{65, 90}, {97, 122}}}, {"alnum", {{48, 57}, {65, 90}, {97, 122}}}, {"ascii", {{0, 127}}}, {"blank", {{9, 9}, {32, 32}}}, {"cntrl", {{0, 31}, {127, 127}}}, {"digit", {{48, 57}}}, {"graph", {{33, 126}}}, {"lower", {{97, 122}}},
                    {"print", {{32, 126}}}, {"punct", {{33, 47}, {58, 64}, {91, 96}, {123, 126}}}, {"space", {{9, 13}, {32, 32}}}, {"upper", {{65, 90}}}, {"word", {{48, 57}, {65, 90}, {95, 95}, {97, 122}}}, {"xdigit", {{48, 57}, {65, 70}, {97, 102}}}};
                auto x = POSIX.find(n); if (x == POSIX.end()) unknown("[:" + n + ":]"); s = f.i ? fold(x->second) : x->second; if (out) s = invert(s); closed = many = true;
            } else if (p[i] == '[') { s = set(f); closed = many = true; } else if (p[i] == '\\') many = escape(s, c, true, closed); else { c = next(); many = false; }
            if (!many) {
                uint32_t to = c; if (p.compare(i, 1, "-") == 0 && i + 1 < p.size() && p[i + 1] != ']' && p[i + 1] != '-') { ++i; Spans t; bool x; if (p[i] == '[' || (p[i] == '\\' ? escape(t, to, true, x) : (to = next(), false))) throw Bad{false, "Error compiling regex: Regex error: error parsing pattern 0"}; if (to < c) throw Bad{false, "Error compiling regex: Regex error: error parsing pattern 0"}; }
                s = {{c, to}};
            } else if (p.compare(i, 1, "-") == 0 && i + 1 < p.size() && p[i + 1] != ']' && p[i + 1] != '-') throw Bad{false, "Error compiling regex: Regex error: error parsing pattern 0"};
            if (f.i && !closed) s = fold(s); now.insert(now.end(), s.begin(), s.end());
        }
        settle(); --deep; return no ? invert(all) : all;
    }
    Node group(Flags& f) {                             // from a (
        const size_t at = i++; if (++deep > 200) unknown("so many nested groups"); Node r; Flags g = f; bool done = false;
        if (eat("?")) {
            if (eat("#")) { size_t e = p.find(')', i); if (e == std::string::npos) bad(at + 1, "Opening parenthesis without closing parenthesis"); i = e + 1; --deep; return r; }
            if (eat("=")) r.k = LOOK; else if (eat("!")) { r.k = LOOK; r.no = true; } else if (eat("<=")) r.k = BEHIND; else if (eat("<!")) { r.k = BEHIND; r.no = true; } else if (eat(">")) r.k = ATOM;
            else if (eat("P<") || eat("<")) { size_t e = p.find('>', i); if (e == std::string::npos) bad(i, "Could not parse group name"); i = e + 1; }
            else {
                bool on = true; for (;; ++i) {
                    if (!more()) bad(at + 1, "Opening parenthesis without closing parenthesis"); const char c = p[i];
                    if (c == 'i') g.i = on; else if (c == 'm') g.m = on; else if (c == 's') g.s = on; else if (c == '-' && on) on = false; else if (c == ':') { ++i; break; } else if (c == ')') { ++i; f = g; done = true; break; } else unknown("(?" + std::string(1, c)); } }
        }
        if (!done) { Node x = alternatives(g); if (!eat(")")) bad(at + 1, "Opening parenthesis without closing parenthesis"); if (r.k == EMPTY) r = std::move(x); else r.in.push_back(std::move(x)); if (r.k == BEHIND) width(r.in[0]); }
        --deep; return r;
    }
    int width(const Node& n) {                         // how many characters it takes, always the same
        switch (n.k) {
            case SET: return 1; case SEQ: { int w = 0; for (auto& x : n.in) w += width(x); return w; } case ALT: { int w = width(n.in[0]); for (auto& x : n.in) if (width(x) != w) break; else if (&x == &n.in.back()) return w; break; }
            case REP: if (n.min == n.max) return n.min * width(n.in[0]); break; case ATOM: return width(n.in[0]); default: return 0; }
        unknown("a text of any length after (?<=");
    }
    static bool number(const std::string& s, int& n) { if (s.empty() || s.size() > 5 || s.find_first_not_of("0123456789") != std::string::npos) return false; n = std::stoi(s); return true; }
    bool times(Node& r) {                              // a quantifier
        if (!more()) return false; r.k = REP; r.max = -1;
        if (eat("*")) r.min = 0; else if (eat("+")) r.min = 1; else if (eat("?")) { r.min = 0; r.max = 1; }
        else if (p[i] == '{') {
            size_t e = p.find('}', i); if (e == std::string::npos) return false; std::string b = p.substr(i + 1, e - i - 1), lo = b.substr(0, b.find(',')); const bool comma = lo.size() < b.size(); std::string hi = comma ? b.substr(lo.size() + 1) : "";
            if (!(lo.empty() && !hi.empty()) && !number(lo, r.min)) return false; if (!comma) r.max = r.min; else if (!hi.empty() && !number(hi, r.max)) return false; if (r.max >= 0 && r.max < r.min) unknown("{" + b + "}"); i = e + 1;
        } else return false;
        if (eat("?")) r.mode = '?'; else if (eat("+")) r.mode = '+'; return true;
    }
    Node sequence(Flags& f) {
        Node r; r.k = SEQ;
        while (more() && p[i] != '|' && p[i] != ')') {
            Node x; const size_t at = i; const char c = p[i]; bool closed = false; uint32_t ch;
            auto one = [&](Spans s) { x.k = SET; x.set = f.i && !closed ? fold(s) : std::move(s); };
            if (c == '(') x = group(f); else if (c == '[') { x.k = SET; x.set = set(f); } else if (c == '.') { ++i; x.k = SET; x.set = f.s ? Spans{{0, LAST}} : Spans{{0, 9}, {11, LAST}}; } else if (c == '^') { ++i; x.k = f.m ? LINE_START : START; } else if (c == '$') { ++i; x.k = f.m ? LINE_END : END; }
            else if (c == '*' || c == '+' || c == '?') bad(at, "Target of repeat operator is invalid");
            else if (c == '\\') { if (eat("\\b") && !(more() && p[i] == '{')) x.k = EDGE; else if (i = at; eat("\\B")) x.k = NO_EDGE; else if (eat("\\A")) x.k = START; else if (eat("\\z")) x.k = END; else { i = at; Spans s; if (escape(s, ch, false, closed)) one(std::move(s)); else one({{ch, ch}}); } }
            else { ch = next(); one({{ch, ch}}); }
            const size_t q = i; if (Node t; times(t)) {
                if (x.k >= LOOK && x.k != ATOM) bad(q, "Target of repeat operator is invalid"); t.in.push_back(std::move(x)); x = std::move(t); if (const size_t again = i; more() && std::strchr("*+?", p[i])) bad(again, "Target of repeat operator is invalid"); else if (Node u; times(u)) bad(again, "Target of repeat operator is invalid"); }
            r.in.push_back(std::move(x));
        }
        if (r.in.size() == 1) { Node x = std::move(r.in[0]); return x; } return r;
    }
    Node alternatives(Flags f) { Node r; r.k = ALT; do r.in.push_back(sequence(f)); while (eat("|")); if (r.in.size() == 1) { Node x = std::move(r.in[0]); return x; } return r; }
    Node all() { Node r = alternatives({}); if (more()) bad(i, "General parsing error: end of string not reached"); return r; }
};
struct Regex {
    enum { ONE, MANY, SPLIT, GO, FOUND, SUB_LOOK, SUB_BEHIND, SUB_ATOM, AT_START, AT_END, AT_LINE, AT_LINE_END, AT_EDGE, MARK, MOVED };
    struct Step { int op, a = 0, b = 0, min = 0, max = 0; char mode = 0; bool no = false; int only = -1; };      // only: the ASCII characters with which a can start
    std::vector<Step> code; std::vector<Set> sets; std::vector<std::bitset<128>> starts; std::map<Spans, int> known; int marks = 0, word = -1;
    explicit Regex(const std::string& p) { Node n = Parser(p).all(); put(n); code.push_back({FOUND}); }
    int set(const Spans& s) { auto [i, fresh] = known.emplace(s, (int)sets.size()); if (fresh) sets.emplace_back(s); return i->second; }
    int add(Step s) { if (code.size() > 200000) throw Bad{true, "such a long pattern"}; code.push_back(s); return (int)code.size() - 1; }
    bool first(const Node& n, std::bitset<128>& b) {  // whether it can also take nothing
        switch (n.k) {
            case SET: for (auto& x : n.set) for (uint32_t c = x.first; c <= std::min(x.second, 127u); ++c) b.set(c); return false; case SEQ: for (auto& x : n.in) if (!first(x, b)) return false; return true;
            case ALT: { bool e = false; for (auto& x : n.in) e = first(x, b) || e; return e; } case REP: return first(n.in[0], b) || !n.min; case ATOM: return first(n.in[0], b); default: return true; }
    }
    int filter(const Node& n) { std::bitset<128> b; if (first(n, b)) return -1; starts.push_back(b); return (int)starts.size() - 1; }
    void put(const Node& n) {
        switch (n.k) {
            case EMPTY: break; case SET: add({ONE, set(n.set)}); break; case SEQ: for (auto& x : n.in) put(x); break;
            case ALT: { std::vector<int> ends; for (size_t k = 0; k < n.in.size(); ++k) { if (k + 1 == n.in.size()) { put(n.in[k]); break; } int s = add({SPLIT}); code[s].only = filter(n.in[k]); code[s].a = s + 1; put(n.in[k]); ends.push_back(add({GO})); code[s].b = (int)code.size(); } for (int e : ends) code[e].a = (int)code.size(); break; }
            case LOOK: case BEHIND: case ATOM: { Step s{n.k == LOOK ? SUB_LOOK : n.k == BEHIND ? SUB_BEHIND : SUB_ATOM}; s.no = n.no; if (n.k == BEHIND) s.min = Parser(std::string()).width(n.in[0]); int k = add(s); put(n.in[0]); add({FOUND}); code[k].a = (int)code.size(); break; }
            case START: add({AT_START}); break; case END: add({AT_END}); break; case LINE_START: add({AT_LINE}); break; case LINE_END: add({AT_LINE_END}); break; case EDGE: case NO_EDGE: { word = set(words()); Step s{AT_EDGE}; s.no = n.k == NO_EDGE; add(s); break; }
            case REP: {
                const Node& x = n.in[0]; if (x.k == SET) { Step s{MANY, set(x.set)}; s.min = n.min; s.max = n.max; s.mode = n.mode; add(s); break; }
                if (n.mode == '+') { Node a, g = n; a.k = ATOM; g.mode = 0; a.in.push_back(std::move(g)); put(a); break; }
                for (int k = 0; k < n.min; ++k) put(x); const bool lazy = n.mode == '?'; auto split = [&] { int s = add({SPLIT}); if (!lazy) code[s].only = filter(x); return s; }; auto aim = [&](int s) { int in = s + 1, out = (int)code.size(); code[s].a = lazy ? out : in; code[s].b = lazy ? in : out; };
                if (n.max < 0) { int s = split(), m = marks++; add({MARK, m}); put(x); add({MOVED, m}); add({GO, s}); aim(s); }
                else { std::vector<int> all; for (int k = n.min; k < n.max; ++k) { all.push_back(split()); put(x); } for (int s : all) aim(s); }
                break; }
        }
    }
};
inline uint32_t decode(const char* s, size_t& i) { unsigned char c = s[i++]; if (c < 0x80) return c; int n = c >= 0xF0 ? 3 : c >= 0xE0 ? 2 : 1; uint32_t r = c & (0x3F >> n); while (n--) r = r << 6 | (s[i++] & 63); return r; }
inline size_t before(const char* s, size_t i) { do --i; while ((s[i] & 0xC0) == 0x80); return i; }
struct Matcher {
    const Regex& r; const char* s; size_t n; struct Choice { int kind, pc; size_t at, low; }; std::vector<Choice> todo; std::vector<size_t> mark;      // kind 0: go on at pc from `at`; 1: give back one more character; 2: take one more; 3: mark pc was `at`
    Matcher(const Regex& x, const char* t, size_t k) : r(x), s(t), n(k), mark((size_t)x.marks, SIZE_MAX) {}
    bool word(size_t i, bool ahead) const { if (ahead ? i >= n : !i) return false; size_t k = ahead ? i : before(s, i); return r.sets[r.word].has(decode(s, k)); }
    bool run(int pc, size_t i, size_t& end) {
        const size_t base = todo.size();
        for (;;) {
            const Regex::Step& c = r.code[pc]; bool ok = true;
            switch (c.op) {
                case Regex::ONE: if (ok = i < n; ok) ok = r.sets[c.a].has(decode(s, i)); ++pc; break;
                case Regex::MANY: {
                    const Set& set = r.sets[c.a]; int64_t k = 0; const int64_t want = c.mode == '?' ? c.min : c.max < 0 ? INT64_MAX : c.max; size_t low = i;
                    while (k < want && i < n) { size_t j = i; if (!set.has(decode(s, j))) break; i = j; if (++k == c.min) low = i; }
                    ok = k >= c.min; if (ok && !c.mode && i > low) todo.push_back({1, pc + 1, i, low}); if (ok && c.mode == '?' && c.max != c.min) todo.push_back({2, pc, i, (size_t)c.min}); ++pc; break; }
                case Regex::SPLIT: if (c.only >= 0 && (i >= n || ((unsigned char)s[i] < 128 && !r.starts[c.only][(unsigned char)s[i]]))) { pc = c.b; break; } todo.push_back({0, c.b, i, 0}); pc = c.a; break;
                case Regex::GO: pc = c.a; break;
                case Regex::FOUND: end = i; todo.resize(base); return true;
                case Regex::SUB_LOOK: { size_t e; std::vector<size_t> was = mark; bool y = run(pc + 1, i, e); mark = std::move(was); ok = y != c.no; pc = c.a; break; }
                case Regex::SUB_BEHIND: { size_t from = i, e; int k = c.min; while (k && from) { from = before(s, from); --k; } bool y = !k && run(pc + 1, from, e) && e == i; ok = y != c.no; pc = c.a; break; }
                case Regex::SUB_ATOM: { size_t e; ok = run(pc + 1, i, e); if (ok) i = e; pc = c.a; break; }
                case Regex::AT_START: ok = !i; ++pc; break; case Regex::AT_END: ok = i == n; ++pc; break; case Regex::AT_LINE: ok = !i || s[i - 1] == '\n'; ++pc; break; case Regex::AT_LINE_END: ok = i == n || s[i] == '\n'; ++pc; break;
                case Regex::AT_EDGE: ok = (word(i, false) != word(i, true)) != c.no; ++pc; break;
                case Regex::MARK: todo.push_back({3, c.a, mark[c.a], 0}); mark[c.a] = i; ++pc; break; case Regex::MOVED: if (mark[c.a] == i) pc += 2; else ++pc; break;      // a turn that took nothing is the last
            }
            while (!ok) {
                if (todo.size() == base) return false; Choice x = todo.back(); todo.pop_back();
                if (x.kind == 0) { pc = x.pc; i = x.at; ok = true; } else if (x.kind == 3) mark[x.pc] = x.at;
                else if (x.kind == 1) { i = before(s, x.at); pc = x.pc; if (i > x.low) todo.push_back({1, x.pc, i, x.low}); ok = true; }
                else { const Regex::Step& m = r.code[x.pc]; size_t j = x.at; if (j < n && r.sets[m.a].has(decode(s, j))) { i = j; if (m.max < 0 || (int64_t)x.low + 1 < m.max) todo.push_back({2, x.pc, i, x.low + 1}); pc = x.pc + 1; ok = true; } }
            }
        }
    }
    bool find(size_t from, size_t& b, size_t& e) { for (b = from;; decode(s, b)) { if (run(0, b, e)) return true; if (b >= n) return false; } }
};
// ---------- byte pair encoding ----------
struct Table {                                     // bytes -> rank
    struct E { uint32_t at = 0, n = UINT32_MAX, h = 0; Rank rank = 0; }; std::string bytes; std::vector<E> t; size_t mask = 0;
    static uint64_t hash(const char* p, size_t n) {
        const uint64_t K = 0x9E3779B97F4A7C15ull; uint64_t h = n * K, w; auto four = [](const char* q) { uint32_t x; std::memcpy(&x, q, 4); return (uint64_t)x; };
        for (; n > 8; p += 8, n -= 8) { std::memcpy(&w, p, 8); h = (h ^ w) * K; h ^= h >> 32; } w = n >= 4 ? four(p) | four(p + n - 4) << 32 : n ? (unsigned char)p[0] | (uint64_t)(unsigned char)p[n / 2] << 8 | (uint64_t)(unsigned char)p[n - 1] << 16 : 0; h = (h ^ w) * K; return h ^ h >> 29; }
    void room(size_t n) { size_t c = 16; while (c < 2 * n) c *= 2; t.assign(c, E()); mask = c - 1; }
    void put(const std::string& k, Rank r) { uint64_t h = hash(k.data(), k.size()); size_t i = h & mask; while (t[i].n != UINT32_MAX) i = (i + 1) & mask; t[i] = {(uint32_t)bytes.size(), (uint32_t)k.size(), (uint32_t)(h >> 32), r}; bytes += k; }
    Rank get(const char* p, size_t n) const { const uint64_t h = hash(p, n); for (size_t i = h & mask;; i = (i + 1) & mask) { const E& e = t[i]; if (e.n == UINT32_MAX) return NO_RANK; if (e.h == (uint32_t)(h >> 32) && e.n == n && !std::memcmp(bytes.data() + e.at, p, n)) return e.rank; } }
};
struct Panic { std::string what; };                // where the Rust code stops with a PanicException
const char* const NO_KEY = "no entry found for key";
size_t valid(const std::string& s) {               // how many bytes of s, from its start, are UTF-8
    size_t i = 0, n = s.size(); while (i < n) {
        unsigned char c = s[i]; if (c < 128) { ++i; continue; } const int k = c >= 0xC2 && c < 0xE0 ? 1 : c >= 0xE0 && c < 0xF0 ? 2 : c >= 0xF0 && c < 0xF5 ? 3 : 0; if (!k || i + (size_t)k >= n) return i;
        unsigned char d = s[i + 1]; if (d < (c == 0xE0 ? 0xA0 : c == 0xF0 ? 0x90 : 0x80) || d > (c == 0xED ? 0x9F : c == 0xF4 ? 0x8F : 0xBF)) return i; for (int j = 2; j <= k; ++j) if (((unsigned char)s[i + j] & 0xC0) != 0x80) return i; i += k + 1; }
    return i;
}
typedef std::vector<Rank> Tokens;
struct Core {
    Table ranks; std::vector<std::string> sorted; std::unordered_map<Rank, std::string> decoder, special_decoder; std::unordered_map<std::string, Rank> special; std::vector<std::string> by_length; std::bitset<256> special_start; std::unique_ptr<Regex> regex;
    void merge_small(const char* p, size_t n, Tokens& out) const {
        struct Part { uint32_t at; Rank rank; }; Part here[101]; size_t m = 0; Rank best = NO_RANK; size_t where = 0;
        for (size_t i = 0; i + 1 < n; ++i) { Rank r = ranks.get(p + i, 2); if (r < best) { best = r; where = i; } here[m++] = {(uint32_t)i, r}; } here[m++] = {(uint32_t)n - 1, NO_RANK}; here[m++] = {(uint32_t)n, NO_RANK};
        auto rank = [&](size_t i) { return i + 3 < m ? ranks.get(p + here[i].at, here[i + 3].at - here[i].at) : NO_RANK; };
        while (best != NO_RANK) {
            const size_t i = where; if (i) here[i - 1].rank = rank(i - 1); here[i].rank = rank(i); std::memmove(here + i + 1, here + i + 2, (m - i - 2) * sizeof(Part)); --m;
            best = NO_RANK; for (size_t k = 0; k + 1 < m; ++k) if (here[k].rank < best) { best = here[k].rank; where = k; }
        }
        for (size_t i = 0; i + 1 < m; ++i) out.push_back(known(p + here[i].at, here[i + 1].at - here[i].at));
    }
    Rank known(const char* p, size_t n) const { Rank r = ranks.get(p, n); if (r == NO_RANK) throw Panic{NO_KEY}; return r; }
    void merge_large(const char* p, size_t n, Tokens& out) const {
        struct State { size_t prev, end, next_end; Rank next, cur; }; struct Merge { size_t start; Rank rank; bool operator<(const Merge& o) const { return rank != o.rank ? rank > o.rank : start > o.start; } };
        std::vector<State> st; st.reserve(n); st.push_back({SIZE_MAX, 1, 2, NO_RANK, NO_RANK}); std::vector<Merge> heap; heap.reserve(n);
        auto push = [&](size_t start, Rank r) { heap.push_back({start, r}); std::push_heap(heap.begin(), heap.end()); };
        for (size_t i = 0; i + 1 < n; ++i) { if (Rank r = ranks.get(p + i, 2); r != NO_RANK) { push(i, r); st[i].next = r; } st.push_back({i, i + 2, i + 3, NO_RANK, NO_RANK}); }
        auto maybe = [&](size_t start, size_t end) { st[start].next_end = end; st[start].next = NO_RANK; if (end <= n) if (Rank r = ranks.get(p + start, end - start); r != NO_RANK) { push(start, r); st[start].next = r; } };
        while (!heap.empty()) {
            std::pop_heap(heap.begin(), heap.end()); const Merge m = heap.back(); heap.pop_back(); if (m.rank != st[m.start].next) continue;
            const size_t left = m.start, right = st[left].end, end = st[left].next_end, after = st[right].next_end; st[left].cur = st[left].next; st[left].end = end; maybe(left, after); if (end < n) st[end].prev = left; if (left) maybe(st[left].prev, end); st[right].next = NO_RANK;
        }
        for (size_t i = 0; i < n; i = st[i].end) out.push_back(st[i].cur != NO_RANK ? st[i].cur : known(p + i, st[i].end - i));
    }
    void pieces(const char* p, size_t n, Tokens& out) const { if (!n) throw Panic{"range end index 2 out of range for slice of length 0"}; if (n == 1) out.push_back(known(p, 1)); else if (n < 100) merge_small(p, n, out); else merge_large(p, n, out); }
    size_t ordinary(const char* s, size_t n, Tokens& out) const {      // how many tokens the last piece gave
        Matcher m(*regex, s, n); size_t from = 0, last = SIZE_MAX, b, e, k = 0;
        while (from <= n && m.find(from, b, e)) {
            if (b == e) { if (e < n) { from = e; decode(s, from); } else from = n + 1; if (e == last) continue; } else from = e; last = e;
            if (Rank r = ranks.get(s + b, e - b); r != NO_RANK) { out.push_back(r); k = 1; } else { const size_t was = out.size(); pieces(s + b, e - b, out); k = out.size() - was; }
        }
        return k;
    }
    size_t encode(const std::string& s, const std::set<std::string>& allowed, Tokens& out) const {
        size_t start = 0, last = 0;
        for (;;) {
            size_t at = start; const std::string* found = nullptr; for (; !allowed.empty() && at < s.size() && !found; at += !found) if (special_start[(unsigned char)s[at]]) for (auto& x : by_length) if (!s.compare(at, x.size(), x)) { if (allowed.count(x)) found = &x; break; }
            const size_t end = found ? at : s.size(), was = out.size(), k = ordinary(s.data() + start, end - start, out); if (out.size() > was) last = k; if (!found) return last; out.push_back(special.at(*found)); start = end + found->size(); last = 0;
        }
    }
    const std::string* bytes(Rank r) const { auto i = decoder.find(r); if (i != decoder.end()) return &i->second; i = special_decoder.find(r); return i == special_decoder.end() ? nullptr : &i->second; }
    size_t blanks(const Tokens& t, size_t last) const {      // spaces at the end may still become part of another piece
        auto blank = [&](Rank r) { auto i = decoder.find(r); return i != decoder.end() && i->second.find_first_not_of(" \n\t") == std::string::npos; }; if (last && blank(t[t.size() - last])) while (last < t.size() && blank(t[t.size() - last - 1])) ++last; return last;
    }
    std::string cut(Tokens& t, size_t last) const { std::string b; for (size_t i = t.size() - last; i < t.size(); ++i) b += *bytes(t[i]); t.resize(t.size() - last); return b; }
    void any_bytes(const std::string& s, Tokens& out) const {
        const size_t ok = valid(s); if (ok == s.size()) { ordinary(s.data(), s.size(), out); return; } size_t last = blanks(out, encode(s.substr(0, ok), {}, out)); std::string rest = cut(out, last) + s.substr(ok); if (Rank r = ranks.get(rest.data(), rest.size()); r != NO_RANK) out.push_back(r); else pieces(rest.data(), rest.size(), out);
    }
    std::set<Tokens> unstable(const std::string& s, const std::set<std::string>& allowed, Tokens& t) const {
        std::set<Tokens> r; size_t last = encode(s, allowed, t); if (!last) return r; std::string u = cut(t, blanks(t, last)); if (u.empty()) return r; auto starting = [&](const std::string& p, auto f) { for (auto i = std::lower_bound(sorted.begin(), sorted.end(), p); i != sorted.end() && !i->compare(0, p.size(), p); ++i) f(*i); };
        starting(u, [&](const std::string& x) { r.insert({ranks.get(x.data(), x.size())}); });
        for (size_t i = 1; i < u.size(); ++i) starting(u.substr(i), [&](const std::string& x) {
            std::string p = u.substr(0, i) + x; Tokens e, q; if (valid(p) == p.size()) ordinary(p.data(), p.size(), e); else pieces(p.data(), p.size(), e); size_t n = 0; for (Rank k : e) { q.push_back(k); n += decoder.at(k).size(); if (n >= u.size()) break; } r.insert(q); });
        if (u.size() > 1) { size_t b = u.size(); do --b; while (b && u.size() - b < 4 && ((unsigned char)u[b] & 0xC0) == 0x80); static const Set space(spaces()); size_t j = b; if (b && valid(u.substr(b)) == u.size() - b && space.has(decode(u.data(), j))) { Tokens e; pieces(u.data(), b, e); pieces(u.data() + b, u.size() - b, e); r.insert(e); } }
        return r;
    }
};
Core& core(const V& v) { return *get<Core*>(v); }
bool rank_of(const V& v0, Rank& r) { const V& v = unwrapped(v0); if (v.t == BOOL) { r = v.b; return true; } if (v.t != INT || v.i < 0 || v.i > (int64_t)UINT32_MAX) return false; r = (Rank)v.i; return true; }
V numbers(const Tokens& t) { std::vector<V> r; r.reserve(t.size()); for (Rank x : t) r.push_back(V::Int(x)); return list(std::move(r)); }
std::set<std::string> names(const V& v) { std::set<std::string> r; for (auto& x : to_vec(v)) r.insert(data(x)); return r; }
// f without the global lock; a text says what the Rust code would have stopped with
template <class F> V outside(F f) { std::string error; { Unlocked u; try { f(); } catch (Panic& p) { error = p.what; } } return error.empty() ? V() : str(error); }
}
V mod_tik() {
    V m = new_module("_tik", {});
    // (ranks, special tokens, pattern) -> the core; None: a key or a value is not what it must be; a text: see `outside`
    def(m, "make", FN {
        auto c = std::make_unique<Core>(); auto& es = unwrapped(a[0]).as<DictObj>()->es; std::vector<std::pair<const std::string*, Rank>> all; Rank r;
        for (auto& e : es) if (e.k.set()) { const V& k = unwrapped(e.k); if (!k.is(K_BYTES) || !rank_of(e.v, r)) return V::Nil(); all.push_back({&k.as<BytesObj>()->s, r}); }
        for (auto& e : unwrapped(a[1]).as<DictObj>()->es) if (e.k.set()) { const V& k = unwrapped(e.k); if (!k.is(K_STR) || !rank_of(e.v, r) || valid(data(k)) != data(k).size()) return V::Nil(); c->special.emplace(data(k), r); }
        const std::string pattern = data(a[2]); try { c->regex = std::make_unique<Regex>(pattern); } catch (Bad& b) { if (b.unknown) raise(E_NotImplementedError, "Viper's tiktoken does not know " + b.what + " in a pattern"); raise(E_ValueError, b.what); }
        c->ranks.room(all.size()); c->decoder.reserve(all.size()); c->sorted.reserve(all.size()); for (auto& [k, x] : all) { c->ranks.put(*k, x); c->decoder[x] = *k; c->sorted.push_back(*k); }
        if (all.size() != c->decoder.size()) return str("Encoder and decoder must be of equal length. Encoder length: " + std::to_string(all.size()) + ", decoder length: " + std::to_string(c->decoder.size()) + ".\nMaybe you had duplicate token indices in your encoder?");
        std::sort(c->sorted.begin(), c->sorted.end()); for (auto& [k, x] : c->special) { c->special_decoder[x] = k; c->by_length.push_back(k); if (!k.empty()) c->special_start.set((unsigned char)k[0]); } std::sort(c->by_length.begin(), c->by_length.end(), [](auto& x, auto& y) { return x.size() != y.size() ? x.size() > y.size() : x < y; });
        gc_weight((uint32_t)std::min<size_t>(all.size() / 4, 100000)); return handle<Core*>(c.release(), [](Core* x) { delete x; });
    });
    def(m, "utf8", FN { const std::string& s = a[0].as<StrObj>()->s; return V::Bool(valid(s) == s.size()); });
    // (core, text, special tokens or None, as bytes)
    def(m, "encode", FN { Core& c = core(a[0]); const std::string& s = a[1].as<StrObj>()->s; Tokens t; std::set<std::string> allowed; if (!a[2].none()) for (auto& x : names(a[2])) if (c.special.count(x)) allowed.insert(x); V e = outside([&] { c.encode(s, allowed, t); }); if (e.set()) return e; return truth(a[3]) ? bytes(std::string((const char*)t.data(), t.size() * sizeof(Rank))) : numbers(t); });
    def(m, "encode_bytes", FN { Core& c = core(a[0]); const std::string& s = a[1].as<BytesObj>()->s; Tokens t; V e = outside([&] { c.any_bytes(s, t); }); return e.set() ? e : numbers(t); });
    def(m, "unstable", FN { Core& c = core(a[0]); const std::string& s = a[1].as<StrObj>()->s; Tokens t; std::set<Tokens> more; auto allowed = names(a[2]); V e = outside([&] { more = c.unstable(s, allowed, t); }); if (e.set()) return e; std::vector<V> r; for (auto& x : more) r.push_back(numbers(x)); return tuple({numbers(t), list(std::move(r))}); });
    def(m, "piece", FN { Core& c = core(a[0]); const std::string& s = a[1].as<BytesObj>()->s; Tokens t; V e = outside([&] { if (Rank r = c.ranks.get(s.data(), s.size()); r != NO_RANK) t.push_back(r); else c.pieces(s.data(), s.size(), t); }); return e.set() ? e : numbers(t); });
    def(m, "rank", FN { Core& c = core(a[0]); const std::string& s = a[1].as<BytesObj>()->s; if (Rank r = c.ranks.get(s.data(), s.size()); r != NO_RANK) return V::Int(r); auto i = c.special.find(s); return i == c.special.end() ? V::Nil() : V::Int(i->second); });
    // (core, list or tuple) -> bytes; the first number that is no token; None: something is not such a number
    def(m, "decode", FN { Core& c = core(a[0]); std::string o; Rank r; for (auto& x : to_vec(a[1])) { if (!rank_of(x, r)) return V::Nil(); auto b = c.bytes(r); if (!b) return V::Int(r); o += *b; } return bytes(std::move(o)); });
    def(m, "token", FN { Rank r; if (!rank_of(a[1], r)) return V::Nil(); auto b = core(a[0]).bytes(r); return b ? bytes(*b) : V::Bool(false); });
    def(m, "values", FN { std::vector<V> r; for (auto& x : core(a[0]).sorted) r.push_back(bytes(x)); return list(std::move(r)); });
    return m;
}
}
