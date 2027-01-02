// Regular expressions for extension modules (ext_tik.cpp, ext_tok.cpp): a tree of nodes, which each of them reads from its own language, and the engine that runs it.
// Included in an anonymous namespace, after the tables with GROUPS (the names of the groups of Unicode) and RUNS (first character << 5 | group).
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
const Spans& words();                              // what \b looks at: of the module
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
struct Bad { bool unknown; std::string what; };      // unknown: right for the original, but not known here
enum Kind_ { EMPTY, SET, SEQ, ALT, REP, LOOK, BEHIND, ATOM, START, END, LINE_START, LINE_END, EDGE, NO_EDGE };
struct Node { Kind_ k = EMPTY; std::vector<Node> in; Spans set; int min = 0, max = 0; char mode = 0; bool no = false; int bag = 0; };      // mode: 0 greedy, '?' lazy, '+' keeps what it took; bag: 1 a group with options, 2 one that captures
struct Width { int min, max; };                    // how many characters a node takes; max -1: any number
Width width(const Node& n) {
    auto plus = [](int a, int b) { return a < 0 || b < 0 ? -1 : a + b; };
    switch (n.k) {
        case SET: return {1, 1}; case SEQ: { Width w{0, 0}; for (auto& x : n.in) { Width v = width(x); w = {w.min + v.min, plus(w.max, v.max)}; } return w; }
        case ALT: { Width w = width(n.in[0]); for (auto& x : n.in) { Width v = width(x); w = {std::min(w.min, v.min), w.max < 0 || v.max < 0 ? -1 : std::max(w.max, v.max)}; } return w; }
        case REP: { Width v = width(n.in[0]); return {n.min * v.min, !v.max ? 0 : n.max < 0 || v.max < 0 ? -1 : n.max * v.max}; } case ATOM: return width(n.in[0]); default: return {0, 0}; }
}
struct Regex {
    enum { ONE, MANY, SPLIT, GO, FOUND, SUB_LOOK, SUB_BEHIND, SUB_ATOM, AT_START, AT_END, AT_LINE, AT_LINE_END, AT_EDGE, AT_AIM, MARK, MOVED };
    struct Step { int op, a = 0, b = 0, min = 0, max = 0; char mode = 0; bool no = false; int only = -1; };      // only: the ASCII characters with which a can start
    std::vector<Step> code; std::vector<Set> sets; std::vector<std::bitset<128>> starts; std::map<Spans, int> known; int marks = 0, word = -1;
    explicit Regex(const Node& n) { put(n); code.push_back({FOUND}); }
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
            case LOOK: case BEHIND: case ATOM: { Step s{n.k == LOOK ? SUB_LOOK : n.k == BEHIND ? SUB_BEHIND : SUB_ATOM}; s.no = n.no; if (n.k == BEHIND) { Width w = width(n.in[0]); s.min = w.min; s.max = w.max; } int k = add(s); put(n.in[0]); if (n.k == BEHIND) add({AT_AIM}); add({FOUND}); code[k].a = (int)code.size(); break; }
            case START: add({AT_START}); break; case END: add({AT_END}); break; case LINE_START: { Step s{AT_LINE}; s.no = n.no; add(s); break; } case LINE_END: add({AT_LINE_END}); break; case EDGE: case NO_EDGE: { word = set(words()); Step s{AT_EDGE}; s.no = n.k == NO_EDGE; add(s); break; }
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
    const Regex& r; const char* s; size_t n; struct Choice { int kind, pc; size_t at, low; }; std::vector<Choice> todo; std::vector<size_t> mark; size_t aim = 0, tries = 0; void (*over)() = nullptr;      // kind 0: go on at pc from `at`; 1: give back one more character; 2: take one more; 3: mark pc was `at`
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
                case Regex::SUB_BEHIND: {
                    size_t from = i, e; int k = c.min; while (k && from) { from = before(s, from); --k; } const size_t was = aim; aim = i; bool y = false;
                    if (!k) for (int w = c.min;; ++w) { if (run(pc + 1, from, e)) { y = true; break; } if (!from || w == c.max) break; from = before(s, from); } aim = was; ok = y != c.no; pc = c.a; break; }
                case Regex::SUB_ATOM: { size_t e; ok = run(pc + 1, i, e); if (ok) i = e; pc = c.a; break; }
                case Regex::AT_START: ok = !i; ++pc; break; case Regex::AT_END: ok = i == n; ++pc; break; case Regex::AT_LINE: ok = !i || (s[i - 1] == '\n' && !(c.no && i == n)); ++pc; break; case Regex::AT_LINE_END: ok = i == n || s[i] == '\n'; ++pc; break;
                case Regex::AT_AIM: ok = i == aim; ++pc; break; case Regex::AT_EDGE: ok = (word(i, false) != word(i, true)) != c.no; ++pc; break;
                case Regex::MARK: todo.push_back({3, c.a, mark[c.a], 0}); mark[c.a] = i; ++pc; break; case Regex::MOVED: if (mark[c.a] == i) pc += 2; else ++pc; break;      // a turn that took nothing is the last
            }
            while (!ok) {
                if (todo.size() == base) return false; if (over && ++tries > 10000000) over(); Choice x = todo.back(); todo.pop_back();
                if (x.kind == 0) { pc = x.pc; i = x.at; ok = true; } else if (x.kind == 3) mark[x.pc] = x.at;
                else if (x.kind == 1) { i = before(s, x.at); pc = x.pc; if (i > x.low) todo.push_back({1, x.pc, i, x.low}); ok = true; }
                else { const Regex::Step& m = r.code[x.pc]; size_t j = x.at; if (j < n && r.sets[m.a].has(decode(s, j))) { i = j; if (m.max < 0 || (int64_t)x.low + 1 < m.max) todo.push_back({2, x.pc, i, x.low + 1}); pc = x.pc + 1; ok = true; } }
            }
        }
    }
    bool find(size_t from, size_t& b, size_t& e) { for (b = from;; decode(s, b)) { tries = 0; if (run(0, b, e)) return true; if (b >= n) return false; } }
};
