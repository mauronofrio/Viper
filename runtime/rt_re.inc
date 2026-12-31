// Backtracking regular expression engine with Python syntax; used by pylib/_sre.py.
bool is_ws(uint32_t c); uint32_t clow(uint32_t c); bool calpha(uint32_t c); bool calnum(uint32_t c); uint32_t cup(uint32_t c); int cdecimal(uint32_t c);
enum ReT { R_SET, R_BOL, R_EOL, R_ABEG, R_AEND, R_WB, R_NWB, R_GS, R_GE, R_ALT, R_REP1, R_REP, R_LOOP, R_LOOK, R_ATOM, R_BREF, R_COND, R_DONE, R_NOP };
struct ReMap {                                                         // a set of characters: those up to 255 one by one, hi if any other may be in it
    uint64_t b[4] = {}; bool hi = false;
    void add(const ReMap& o) { for (int k = 0; k < 4; ++k) b[k] |= o.b[k]; hi = hi || o.hi; }
    void all() { for (auto& x : b) x = ~0ull; hi = true; }
    bool meets(const ReMap& o) const { bool r = hi && o.hi; for (int k = 0; k < 4; ++k) r = r || (b[k] & o.b[k]); return r; }
};
struct ReN {
    ReT t; ReN* next = nullptr; uint32_t c = 0; bool neg = false, icase = false, multi = false, greedy = true; int op = 0, way = 0;
    const uint32_t* set = nullptr; std::vector<ReN*> alts; ReN* body = nullptr; int g = 0, id = 0, w = 0; int64_t lo = 0, hi = 0;
    ReMap map, after; std::vector<ReMap> firsts; bool filter = false, solo = false, optional = false;      // see ReSets
    explicit ReN(ReT x) : t(x) {}
};
struct ReProg : Obj { std::vector<std::unique_ptr<ReN>> own; ReN* start = nullptr; int groups = 1, loops = 0; std::vector<std::pair<std::string, int>> names; ReMap first; bool filter = false, anchored = false, locale = false; std::vector<uint32_t> code; ReProg() : Obj(K_ELLIPSIS) {} };
struct ReFrag { ReN *a, *z; };
// The words of a compiled pattern are those of CPython: re/_compiler.py makes them. Their numbers come from re/_constants.py, by name.
enum ReOp { O_FAILURE, O_SUCCESS, O_ANY, O_ANY_ALL, O_ASSERT, O_ASSERT_NOT, O_AT, O_BRANCH, O_CATEGORY, O_CHARSET, O_BIGCHARSET, O_GROUPREF, O_GROUPREF_EXISTS, O_IN, O_INFO, O_JUMP, O_LITERAL, O_MARK, O_MAX_UNTIL, O_MIN_UNTIL,
            O_NOT_LITERAL, O_NEGATE, O_RANGE, O_REPEAT, O_REPEAT_ONE, O_SUBPATTERN, O_MIN_REPEAT_ONE, O_ATOMIC_GROUP, O_POSSESSIVE_REPEAT, O_POSSESSIVE_REPEAT_ONE, O_GROUPREF_IGNORE, O_IN_IGNORE, O_LITERAL_IGNORE, O_NOT_LITERAL_IGNORE,
            O_GROUPREF_LOC_IGNORE, O_IN_LOC_IGNORE, O_LITERAL_LOC_IGNORE, O_NOT_LITERAL_LOC_IGNORE, O_GROUPREF_UNI_IGNORE, O_IN_UNI_IGNORE, O_LITERAL_UNI_IGNORE, O_NOT_LITERAL_UNI_IGNORE, O_RANGE_UNI_IGNORE, O_COUNT };
static const char* const re_op_names[] = {"FAILURE", "SUCCESS", "ANY", "ANY_ALL", "ASSERT", "ASSERT_NOT", "AT", "BRANCH", "CATEGORY", "CHARSET", "BIGCHARSET", "GROUPREF", "GROUPREF_EXISTS", "IN", "INFO", "JUMP", "LITERAL", "MARK", "MAX_UNTIL", "MIN_UNTIL",
            "NOT_LITERAL", "NEGATE", "RANGE", "REPEAT", "REPEAT_ONE", "SUBPATTERN", "MIN_REPEAT_ONE", "ATOMIC_GROUP", "POSSESSIVE_REPEAT", "POSSESSIVE_REPEAT_ONE", "GROUPREF_IGNORE", "IN_IGNORE", "LITERAL_IGNORE", "NOT_LITERAL_IGNORE",
            "GROUPREF_LOC_IGNORE", "IN_LOC_IGNORE", "LITERAL_LOC_IGNORE", "NOT_LITERAL_LOC_IGNORE", "GROUPREF_UNI_IGNORE", "IN_UNI_IGNORE", "LITERAL_UNI_IGNORE", "NOT_LITERAL_UNI_IGNORE", "RANGE_UNI_IGNORE"};
enum { W_ASCII, W_LOCALE, W_UNICODE };                                 // whose idea of a letter
struct ReCat { char kind = 0; int way = W_ASCII; bool no = false; };   // kind: d, s, w, or n for the end of a line
struct ReAt { ReT t = R_NOP; bool multi = false; int way = W_ASCII; };
static std::vector<int> re_ops; static std::vector<ReCat> re_cats; static std::vector<ReAt> re_ats;
struct ReM0 {                                                          // what one character matches
    static uint32_t low(uint32_t c, int way) { return way == W_UNICODE ? clow(c) : way == W_LOCALE ? (c < 256 ? (uint32_t)std::tolower((int)c) : c) : c >= 'A' && c <= 'Z' ? c + 32 : c; }
    static uint32_t up(uint32_t c) { return c < 256 ? (uint32_t)std::toupper((int)c) : c; }
    static bool word(uint32_t c, int way) { return c == '_' || (way == W_UNICODE ? calnum(c) : c < (way ? 256u : 128u) && (way ? std::isalnum((int)c) : calnum(c))); }
    static bool cat(const ReCat& k, uint32_t c) {
        bool r = k.kind == 'w' ? word(c, k.way) : k.kind == 'd' ? (c >= '0' && c <= '9') || (k.way == W_UNICODE && c >= 128 && cdecimal(c) >= 0) : k.kind == 's' ? (k.way == W_UNICODE ? is_ws(c) : c == ' ' || (c >= 9 && c <= 13))
               : c == '\n' || (k.way == W_UNICODE && ((c > 10 && c < 14) || (c > 27 && c < 31) || c == 0x85 || c == 0x2028 || c == 0x2029));
        return r != k.no;
    }
    static bool inset(const uint32_t* p, uint32_t c) {
        for (bool ok = true;;) switch (re_ops[*p++]) {
            case O_FAILURE: return !ok;
            case O_NEGATE: ok = !ok; break;
            case O_LITERAL: if (c == *p++) return ok; break;
            case O_CATEGORY: if (cat(re_cats[*p++], c)) return ok; break;
            case O_CHARSET: if (c < 256 && p[c / 32] >> (c & 31) & 1) return ok; p += 8; break;
            case O_RANGE: if (p[0] <= c && c <= p[1]) return ok; p += 2; break;
            case O_RANGE_UNI_IGNORE: { if (p[0] <= c && c <= p[1]) return ok; uint32_t u = cup(c); if (p[0] <= u && u <= p[1]) return ok; p += 2; break; }
            case O_BIGCHARSET: { uint32_t n = *p++; if (c < 0x10000) { uint32_t b = reinterpret_cast<const unsigned char*>(p)[c >> 8], at = b * 256 + (c & 255); if (p[64 + at / 32] >> (c & 31) & 1) return ok; } p += 64 + n * 8; break; }
            default: return false;
        }
    }
    static bool one(const ReN* n, uint32_t c) {
        switch (n->op) {
            case O_ANY: return c != '\n'; case O_ANY_ALL: return true; case O_CATEGORY: return cat(re_cats[n->c], c);
            case O_LITERAL: return c == n->c; case O_NOT_LITERAL: return c != n->c;
            case O_LITERAL_IGNORE: case O_LITERAL_UNI_IGNORE: return low(c, n->way) == n->c; case O_NOT_LITERAL_IGNORE: case O_NOT_LITERAL_UNI_IGNORE: return low(c, n->way) != n->c;
            case O_LITERAL_LOC_IGNORE: case O_NOT_LITERAL_LOC_IGNORE: return (c == n->c || low(c, W_LOCALE) == n->c || up(c) == n->c) == (n->op == O_LITERAL_LOC_IGNORE);
            case O_IN: return inset(n->set, c); case O_IN_IGNORE: case O_IN_UNI_IGNORE: return inset(n->set, low(c, n->way));
            default: { uint32_t l = low(c, W_LOCALE), u = up(c); return inset(n->set, l) || (u != l && inset(n->set, u)); }
        }
    }
    static bool wide(const ReN* n) {                                   // may a character after the first 256 match?
        if (n->op == O_LITERAL || n->op == O_LITERAL_IGNORE) return n->c > 255; if (n->op != O_IN) return true;
        for (const uint32_t* p = n->set;;) switch (re_ops[*p++]) { case O_FAILURE: return false; case O_CHARSET: p += 8; break; case O_LITERAL: if (*p++ > 255) return true; break; case O_RANGE: if (p[1] > 255) return true; p += 2; break; default: return true; }
    }
};
struct ReLoad {                                                        // from the words to the nodes
    ReProg* pr; const std::vector<uint32_t>& c;
    [[noreturn]] void bad() { raise(E_RuntimeError, "invalid SRE code"); }
    ReN* mk(ReT t) { pr->own.emplace_back(new ReN(t)); return pr->own.back().get(); }
    uint32_t at(size_t i) { if (i >= c.size()) bad(); return c[i]; }
    static void add(ReFrag& r, ReFrag f) { r.z->next = f.a; r.z = f.z; }
    ReFrag inner(size_t i, size_t z) { ReFrag f = seq(i, z); auto d = mk(R_DONE); f.z->next = d; return {f.a, d}; }
    ReFrag repeat(ReFrag b, int64_t lo, int64_t hi, bool greedy) {
        auto n = mk(R_REP), l = mk(R_LOOP); n->lo = lo; n->hi = hi; n->greedy = greedy; n->body = b.a; n->id = pr->loops++; l->body = n; b.z->next = l; return {n, n};
    }
    static int way(int op) { return op == O_GROUPREF_IGNORE || op == O_IN_IGNORE || op == O_LITERAL_IGNORE || op == O_NOT_LITERAL_IGNORE ? W_ASCII : op == O_GROUPREF_LOC_IGNORE || op == O_IN_LOC_IGNORE || op == O_LITERAL_LOC_IGNORE || op == O_NOT_LITERAL_LOC_IGNORE ? W_LOCALE : W_UNICODE; }
    ReFrag seq(size_t i, size_t z) {                                   // the words from i to z
        ReN* s = mk(R_NOP); ReFrag r{s, s}; if (z > c.size()) bad();
        while (i < z) {
            uint32_t w = c[i++]; int op = w < re_ops.size() ? re_ops[w] : -1;
            switch (op) {
                case O_SUCCESS: return r;
                case O_INFO: i += at(i); break;
                case O_MARK: { uint32_t m = at(i++); if ((int)m >= 2 * (pr->groups - 1)) bad(); auto n = mk(m & 1 ? R_GE : R_GS); n->g = (int)m / 2 + 1; add(r, {n, n}); break; }
                case O_AT: { uint32_t a = at(i++); if (a >= re_ats.size()) bad(); auto n = mk(re_ats[a].t); n->multi = re_ats[a].multi; n->way = re_ats[a].way; pr->locale = pr->locale || n->way == W_LOCALE; add(r, {n, n}); break; }
                case O_FAILURE: { auto n = mk(R_SET); n->op = O_IN; n->way = way(O_IN); n->set = c.data() + i - 1; add(r, {n, n}); break; }      // (?!): a set with nothing in it
                case O_ANY: case O_ANY_ALL: case O_LITERAL: case O_NOT_LITERAL: case O_LITERAL_IGNORE: case O_NOT_LITERAL_IGNORE: case O_LITERAL_LOC_IGNORE: case O_NOT_LITERAL_LOC_IGNORE: case O_LITERAL_UNI_IGNORE: case O_NOT_LITERAL_UNI_IGNORE: case O_CATEGORY: {
                    auto n = mk(R_SET); n->op = op; n->way = way(op); if (op != O_ANY && op != O_ANY_ALL) n->c = at(i++); if (op == O_CATEGORY && n->c >= re_cats.size()) bad();
                    pr->locale = pr->locale || op == O_LITERAL_LOC_IGNORE || op == O_NOT_LITERAL_LOC_IGNORE || (op == O_CATEGORY && re_cats[n->c].way == W_LOCALE); add(r, {n, n}); break;
                }
                case O_IN: case O_IN_IGNORE: case O_IN_LOC_IGNORE: case O_IN_UNI_IGNORE: {
                    auto n = mk(R_SET); n->op = op; n->way = way(op); n->set = c.data() + i + 1; pr->locale = pr->locale || op == O_IN_LOC_IGNORE || has_locale(i + 1); i += at(i); add(r, {n, n}); break;
                }
                case O_REPEAT_ONE: case O_MIN_REPEAT_ONE: case O_POSSESSIVE_REPEAT_ONE: {
                    size_t e = i + at(i); int64_t lo = at(i + 1), hi = at(i + 2); ReFrag b = seq(i + 3, e); i = e; if (b.a->next != b.z || b.z->t != R_SET) bad();
                    auto n = mk(R_REP1); n->lo = lo; n->hi = most(hi); n->greedy = op != O_MIN_REPEAT_ONE; n->body = b.z; add(r, op == O_POSSESSIVE_REPEAT_ONE ? atomic({n, n}) : ReFrag{n, n}); break;
                }
                case O_REPEAT: { size_t e = i + at(i); int64_t lo = at(i + 1), hi = at(i + 2); ReFrag b = seq(i + 3, e); int u = re_ops[at(e)]; if (u != O_MAX_UNTIL && u != O_MIN_UNTIL) bad(); i = e + 1; add(r, repeat(b, lo, most(hi), u == O_MAX_UNTIL)); break; }
                case O_POSSESSIVE_REPEAT: { size_t e = i + at(i); int64_t lo = at(i + 1), hi = at(i + 2); ReFrag b = seq(i + 3, e); i = e; if (re_ops[at(i)] == O_SUCCESS) ++i; add(r, atomic(repeat(b, lo, most(hi), true))); break; }
                case O_ATOMIC_GROUP: { size_t e = i + at(i); add(r, atomic(seq(i + 1, e))); i = e; break; }
                case O_ASSERT: case O_ASSERT_NOT: { size_t e = i + at(i); auto n = mk(R_LOOK); n->neg = op == O_ASSERT_NOT; n->w = (int)at(i + 1); n->body = inner(i + 2, e).a; i = e; add(r, {n, n}); break; }
                case O_BRANCH: {
                    auto n = mk(R_ALT), e = mk(R_NOP); while (uint32_t k = at(i)) { ReFrag f = seq(i + 1, i + k - 2); f.z->next = e; n->alts.push_back(f.a); i += k; } ++i; if (n->alts.empty()) bad(); add(r, {n, e}); break;
                }
                case O_GROUPREF: case O_GROUPREF_IGNORE: case O_GROUPREF_LOC_IGNORE: case O_GROUPREF_UNI_IGNORE: { auto n = mk(R_BREF); n->g = group(at(i++)); n->icase = op != O_GROUPREF; n->way = way(op); add(r, {n, n}); break; }
                case O_GROUPREF_EXISTS: {                              // the word before the part for "no", if there is one, tells how long that part is; before it a JUMP
                    auto n = mk(R_COND), e = mk(R_NOP); n->g = group(at(i)); size_t no = i + at(i + 1), yes = i + 2, end = no;
                    if (no >= yes + 2 && jumps(yes, no - 2)) { end = no - 1 + at(no - 1); ReFrag y = seq(yes, no - 2), x = seq(no, end); y.z->next = x.z->next = e; n->alts = {y.a, x.a}; } else { ReFrag y = seq(yes, no); y.z->next = e; n->alts = {y.a, e}; }
                    i = end; add(r, {n, e}); break;
                }
                default: bad();
            }
        }
        return r;
    }
    int group(uint32_t g) { if ((int64_t)g >= pr->groups - 1) bad(); return (int)g + 1; }
    static int64_t most(int64_t hi) { return hi == UINT32_MAX ? INT64_MAX : hi; }
    ReFrag atomic(ReFrag f) { auto n = mk(R_ATOM); f.z->next = mk(R_DONE); n->body = f.a; return {n, n}; }
    bool has_locale(size_t i) {
        for (;;) switch (re_ops[at(i++)]) { case O_FAILURE: return false; case O_LITERAL: ++i; break; case O_CATEGORY: if (re_cats[at(i++)].way == W_LOCALE) return true; break; case O_CHARSET: i += 8; break; case O_RANGE: case O_RANGE_UNI_IGNORE: i += 2; break; case O_BIGCHARSET: i += 65 + 8 * (size_t)at(i); break; default: break; }
    }
    bool jumps(size_t i, size_t z) {                                   // is the word at z a JUMP, and not the end of the instruction before it?
        while (i < z) switch (re_ops[at(i++)]) {
            case O_INFO: case O_IN: case O_IN_IGNORE: case O_IN_LOC_IGNORE: case O_IN_UNI_IGNORE: case O_REPEAT_ONE: case O_MIN_REPEAT_ONE: case O_POSSESSIVE_REPEAT_ONE: case O_ATOMIC_GROUP: case O_ASSERT: case O_ASSERT_NOT: i += at(i); break;
            case O_REPEAT: case O_POSSESSIVE_REPEAT: i += at(i) + 1; break;
            case O_BRANCH: while (uint32_t k = at(i)) i += k; ++i; break;
            case O_GROUPREF_EXISTS: { size_t no = i + at(i + 1); i = no >= i + 4 && jumps(i + 2, no - 2) ? no - 1 + at(no - 1) : no; break; }
            case O_SUCCESS: case O_ANY: case O_ANY_ALL: break;
            default: ++i;
        }
        return i == z && re_ops[at(z)] == O_JUMP;
    }
};
struct ReSets {                                                        // after parsing: the characters each node takes, and those that can follow
    ReProg* p;
    static bool chr(const ReN* n) { return n->t == R_SET; }
    struct Walk { ReMap m; bool empty = false; std::unordered_set<const ReN*> seen; };
    void first(const ReN* n, Walk& w) {                                // superset of the characters a match from n can begin with; empty: it may need none
        for (; n; n = n->next) {
            if (!w.seen.insert(n).second) return;
            switch (n->t) {
                case R_SET: w.m.add(n->map); return;
                case R_ALT: case R_COND: for (auto a : n->alts) first(a, w); return;
                case R_REP1: if (n->hi) w.m.add(n->body->map); if (n->lo) return; break;
                case R_REP: if (n->hi) first(n->body, w); if (n->lo) return; break;
                case R_LOOP: first(n->body->body, w); n = n->body; break;
                case R_ATOM: { bool e = w.empty; w.empty = false; first(n->body, w); bool through = w.empty; w.empty = e; if (!through) return; break; }
                case R_BREF: case R_DONE: w.empty = true; w.m.all(); return;
                default: break;
            }
        }
    }
    void run() {
        for (auto& o : p->own) if (chr(o.get())) { o->map = ReMap(); if (o->op == O_LITERAL) { if (o->c < 256) o->map.b[o->c >> 6] |= 1ull << (o->c & 63); } else if (o->op == O_ANY_ALL) o->map.all(); else for (int c = 0; c < 256; ++c) if (ReM0::one(o.get(), c)) o->map.b[c >> 6] |= 1ull << (c & 63); o->map.hi = ReM0::wide(o.get()); }
        for (auto& o : p->own) {
            if (o->t == R_REP1) { Walk w; first(o->next, w); o->filter = !w.empty; o->after = w.m; o->solo = o->filter && !o->body->map.meets(w.m); }
            if (o->t == R_ALT) o->firsts.clear(); if (o->t == R_ALT) for (auto a : o->alts) { Walk w; first(a, w); if (w.empty) w.m.all(); o->firsts.push_back(w.m); o->optional = o->optional || w.empty; }
        }
        Walk w; first(p->start, w); p->filter = !w.empty; p->first = w.m;
        const ReN* s = p->start; while (s->t == R_NOP && s->next) s = s->next; p->anchored = s->t == R_ABEG || (s->t == R_BOL && !s->multi);
    }
};
// The matcher keeps what it may have to come back to in its own stack, `bt`, so the length of the text does not matter.
template <class Ch> struct ReM : ReM0 {
    enum { UNDO, GO, ALT, GREEDY, LAZY, AGAIN };
    struct Bt { uint64_t kind : 3, k : 61; int64_t i; const ReN* n; };
    const Ch* s; int64_t size, end; const ReProg* p; bool full = false; int64_t refuse = -1, stop = 0;     // refuse: position where an empty match is not acceptable
    std::vector<int64_t>& reg; std::vector<Bt>& bt; int G, C, L, I;     // reg: spans of the groups, starts of the open ones (G), loop counts (C), loop positions (L), lastindex (I)
    ReM(const Ch* t, int64_t n, int64_t e, const ReProg* pr) : s(t), size(n), end(e), p(pr), reg(regs()), bt(stack()), G(2 * pr->groups), C(3 * pr->groups), L(C + pr->loops), I(L + pr->loops) { bt.clear(); clear(); }
    ~ReM() { if (bt.capacity() > 100000) std::vector<Bt>().swap(bt); }
    static std::vector<int64_t>& regs() { static std::vector<int64_t> r; return r; }          // the interpreter lock is held for the whole search
    static std::vector<Bt>& stack() { static std::vector<Bt> r; return r; }
    void clear() { reg.assign(I + 1, -1); reg[I] = 0; }
    static bool has(const ReMap& m, Ch c) { if constexpr (sizeof(Ch) > 1) if (c > 255) return m.hi; return m.b[c >> 6] >> (c & 63) & 1; }
    static bool is(const ReN* n, Ch c) { if constexpr (sizeof(Ch) > 1) if (c > 255) return n->map.hi && one(n, c); return n->map.b[c >> 6] >> (c & 63) & 1; }
    bool wb(int64_t i, int a) { bool x = i > 0 && word(s[i - 1], a), y = i < end && word(s[i], a); return x != y; }
    void set(int slot, int64_t v) { bt.push_back({UNDO, (uint64_t)slot, reg[slot], nullptr}); reg[slot] = v; }
    void keep(size_t base) { size_t w = base; for (size_t r = base; r < bt.size(); ++r) if (bt[r].kind == UNDO) bt[w++] = bt[r]; bt.resize(w); }
    void unwind(size_t base) { while (bt.size() > base) { if (bt.back().kind == UNDO) reg[bt.back().k] = bt.back().i; bt.pop_back(); } }
    bool run(const ReN* n, int64_t i, bool inner = false) {
        const size_t base = bt.size(); int64_t k; Bt e;
        for (;;) {
            switch (n->t) {
                case R_NOP: n = n->next; continue;
                case R_SET: if (i >= end || !is(n, s[i])) goto back; ++i; n = n->next; continue;
                case R_BOL: if (!(i == 0 || (n->multi && s[i - 1] == '\n'))) goto back; n = n->next; continue;
                case R_EOL: if (!(i == end || (i == end - 1 && s[i] == '\n') || (n->multi && s[i] == '\n'))) goto back; n = n->next; continue;
                case R_ABEG: if (i) goto back; n = n->next; continue;
                case R_AEND: if (i != end) goto back; n = n->next; continue;
                case R_WB: if (!end || !wb(i, n->way)) goto back; n = n->next; continue;
                case R_NWB: if (!end || wb(i, n->way)) goto back; n = n->next; continue;
                case R_GS: set(G + n->g, i); n = n->next; continue;
                case R_GE: set(2 * n->g, reg[G + n->g]); set(2 * n->g + 1, i); set(I, n->g); n = n->next; continue;
                case R_ALT: k = 0; goto alt;
                case R_REP1: {
                    int64_t mx = std::min(n->hi, end - i); const ReN* b = n->body; k = 0;
                    if (n->greedy) { const Ch* t = s + i; while (k < mx && is(b, t[k])) ++k; if (n->solo) { if (k < n->lo) goto back; i += k; n = n->next; continue; } goto greedy; }
                    while (k < n->lo) { if (k >= mx || !is(b, s[i + k])) goto back; ++k; }
                    goto lazy;
                }
                case R_REP: set(C + n->id, 0); set(L + n->id, -1); goto loop;
                case R_LOOP: n = n->body; goto loop;
                case R_LOOK: {
                    size_t here = bt.size(); int64_t st = stop; bool r = i >= n->w && run(n->body, i - n->w, true); stop = st;
                    if (r == n->neg) { unwind(here); goto back; } if (r) keep(here); n = n->next; continue;
                }
                case R_ATOM: { size_t here = bt.size(); int64_t st = stop; if (!run(n->body, i, true)) { stop = st; goto back; } keep(here); i = stop; stop = st; n = n->next; continue; }
                case R_BREF: {
                    int64_t a = reg[2 * n->g], b = reg[2 * n->g + 1]; if (a < 0 || b - a > end - i) goto back;
                    for (; a < b; ++a, ++i) if (n->icase ? low(s[a], n->way) != low(s[i], n->way) : s[a] != s[i]) goto back;
                    n = n->next; continue;
                }
                case R_COND: n = n->alts[reg[2 * n->g + 1] >= 0 ? 0 : 1]; continue;
                case R_DONE: if (!inner && ((full && i != end) || i == refuse)) goto back; stop = i; return true;
            }
        alt: {
                auto fits = [&](size_t j) { return i < end ? has(n->firsts[j], s[i]) : n->optional; };
                size_t c = (size_t)k, z = n->alts.size(); while (c < z && !fits(c)) ++c; if (c == z) goto back;
                size_t j = c + 1; while (j < z && !fits(j)) ++j; if (j < z) bt.push_back({ALT, j, i, n});
                n = n->alts[c]; continue;
            }
        greedy:
            if (n->filter) while (k >= n->lo && !(i + k < end && has(n->after, s[i + k]))) --k;
            if (k < n->lo) goto back;
            if (k > n->lo) bt.push_back({GREEDY, (uint64_t)(k - 1), i, n});
            i += k; n = n->next; continue;
        lazy: {
                int64_t mx = std::min(n->hi, end - i);
                if (n->filter) while (!(i + k < end && has(n->after, s[i + k]))) { if (k >= mx || !is(n->body, s[i + k])) goto back; ++k; }
                if (k < mx) bt.push_back({LAZY, (uint64_t)k, i, n});
                i += k; n = n->next; continue;
            }
        loop: {
                int64_t c = reg[C + n->id]; bool more = c < n->hi && i != reg[L + n->id];
                if (c >= n->lo) { if (!more) { n = n->next; continue; } if (!n->greedy) { bt.push_back({AGAIN, 0, i, n}); n = n->next; continue; } bt.push_back({GO, 0, i, n->next}); }
            }
        again: if (reg[C + n->id] >= n->lo) set(L + n->id, i);          // as in CPython, required repetitions may be empty again and again
            set(C + n->id, reg[C + n->id] + 1); n = n->body; continue;
        back:
            for (;;) {
                if (bt.size() == base) return false;
                e = bt.back(); bt.pop_back(); if (e.kind == UNDO) { reg[e.k] = e.i; continue; }
                n = e.n; i = e.i; k = e.k; break;
            }
            switch (e.kind) { case ALT: goto alt; case GREEDY: goto greedy; case AGAIN: goto again; case LAZY: if (!is(n->body, s[i + k])) goto back; ++k; goto lazy; default: continue; }
        }
    }
    int64_t search(int64_t pos, int mode, bool noempty) {               // where the match begins, or -1; mode 0 search, 1 match, 2 fullmatch
        full = mode == 2;
        for (int64_t i = pos; i <= end; ++i) {
            if (p->filter) { if (mode) { if (i >= end || !has(p->first, s[i])) return -1; } else { while (i < end && !has(p->first, s[i])) ++i; if (i == end) return -1; } }
            refuse = noempty && i == pos ? i : -1; if (run(p->start, i)) return i;
            if (mode || p->anchored) return -1;
        }
        return -1;
    }
    template <class F> void each(int64_t pos, F f) {                    // f() for each match, until it returns false
        bool noempty = false;
        while (pos <= end) { int64_t i = search(pos, 0, noempty); if (i < 0) return; reg[0] = i; reg[1] = stop; if (!f()) return; noempty = stop == i; pos = stop; bt.clear(); clear(); }
    }
};
struct ReLocale { bool on; explicit ReLocale(ReProg* p); ~ReLocale(); };     // re.LOCALE: the letters are those of the current locale. In rt_lib.inc
struct ReText {                                                        // the text of a search: bytes, a string of ASCII letters as it is, or the characters of another string
    V own; bool bytes; const std::string* raw; std::shared_ptr<std::vector<uint32_t>> wide; int64_t size;
    explicit ReText(const V& v) : own(uw(v)), bytes(own.is(K_BYTES)), raw(bytes ? &own.as<BytesObj>()->s : &S(own)) {
        size = (int64_t)raw->size(); if (bytes || own.as<StrObj>()->ascii()) return;
        static struct { V text; std::shared_ptr<std::vector<uint32_t>> w; } held[4]; static int turn = 0;       // texts searched last
        for (auto& h : held) if (h.text.set() && h.text.o == own.o) wide = h.w;
        if (!wide) { wide = std::make_shared<std::vector<uint32_t>>(cps(*raw)); auto& h = held[turn++ & 3]; h.text = own; h.w = wide; }
        size = (int64_t)wide->size();
    }
    std::string cut(int64_t a, int64_t b) const { b = std::min(b, size); a = std::min(a, b); if (wide) { auto o = own.as<StrObj>(); size_t p = o->off(a); return raw->substr(p, o->off(b) - p); } return raw->substr(a, b - a); }
    V make(std::string x) const { return bytes ? V(new BytesObj(std::move(x))) : str(std::move(x)); }
    V part(int64_t a, int64_t b) const { return make(cut(a, b)); }
    template <class F> auto with(const V& prog, int64_t end, F f) const { auto p = static_cast<ReProg*>(prog.o); ReLocale loc(p); end = std::max<int64_t>(0, std::min(size, end)); if (wide) { ReM<uint32_t> m(wide->data(), size, end, p); return f(m); } ReM<uint8_t> m((const uint8_t*)raw->data(), size, end, p); return f(m); }
};
// _re.compile(code, groups) -> program
static V re_compile(const Args& a) {
    auto pr = new ReProg; V r(pr); pr->groups = (int)index_of(a[1]) + 1; for (auto& x : to_vec(a[0])) { V v = uw(x); if (v.t != INT || v.i < 0 || v.i > UINT32_MAX) raise(E_OverflowError, "regular expression code size limit exceeded"); pr->code.push_back((uint32_t)v.i); }
    ReLoad l{pr, pr->code}; auto f = l.inner(0, pr->code.size()); pr->start = f.a; ReSets{pr}.run(); return r;
}
// _re.words([names of the operations], [of the places], [of the categories]): what the words of a program stand for
static V re_words(const Args& a) {
    re_ops.clear(); re_ats.clear(); re_cats.clear(); auto ends = [](const std::string& s, const char* e) { size_t n = std::strlen(e); return s.size() >= n && !s.compare(s.size() - n, n, e); };
    for (auto& x : to_vec(a[0])) { int k = 0; while (k < O_COUNT && S(x) != re_op_names[k]) ++k; re_ops.push_back(k); }
    for (auto& x : to_vec(a[1])) {
        const std::string& s = S(x); ReAt t; t.way = s.find("_LOC_") != std::string::npos ? W_LOCALE : s.find("_UNI_") != std::string::npos ? W_UNICODE : W_ASCII;
        t.multi = ends(s, "_LINE"); t.t = ends(s, "BEGINNING_LINE") ? R_BOL : ends(s, "END_LINE") || s == "AT_END" ? R_EOL : s == "AT_END_STRING" ? R_AEND : ends(s, "NON_BOUNDARY") ? R_NWB : ends(s, "BOUNDARY") ? R_WB : R_ABEG; re_ats.push_back(t);
    }
    for (auto& x : to_vec(a[2])) {
        const std::string& s = S(x); ReCat c; c.way = s.find("_LOC_") != std::string::npos ? W_LOCALE : s.find("_UNI_") != std::string::npos ? W_UNICODE : W_ASCII; c.no = s.find("_NOT_") != std::string::npos;
        c.kind = ends(s, "DIGIT") ? 'd' : ends(s, "SPACE") ? 's' : ends(s, "WORD") ? 'w' : 'n'; re_cats.push_back(c);
    }
    return V::Nil();
}
static V re_lower(const Args& a) { return V::Int(clow((uint32_t)index_of(a[0]))); }
static V re_cased(const Args& a) { uint32_t c = (uint32_t)index_of(a[0]); return V::Bool(clow(c) != c || cup(c) != c); }
// _re.run(program, text, pos, endpos, mode) -> flat tuple of spans, then lastindex, or None; mode as in search(); +4: refuse empty match at pos
static V re_run(const Args& a) {
    ReText t(a[1]); int64_t pos = std::max<int64_t>(0, std::min(t.size, index_of(a[2]))); int mode = (int)index_of(a[4]);
    return t.with(a[0], index_of(a[3]), [&](auto& m) {
        int64_t i = m.search(pos, mode & 3, mode & 4); if (i < 0) return V::Nil(); m.reg[0] = i; m.reg[1] = m.stop;
        std::vector<V> r; r.reserve(m.G + 1); for (int k = 0; k < m.G; ++k) r.push_back(V::Int(m.reg[k])); r.push_back(V::Int(m.reg[m.I])); return tuple(std::move(r));
    });
}
// _re.findall(program, text, pos, endpos)
static V re_findall(const Args& a) {
    ReText t(a[1]); std::vector<V> out;
    t.with(a[0], index_of(a[3]), [&](auto& m) {
        auto group = [&](int g) { int64_t x = m.reg[2 * g]; return x < 0 ? t.make("") : t.part(x, m.reg[2 * g + 1]); }; int n = m.p->groups;
        m.each(std::max<int64_t>(0, std::min(t.size, index_of(a[2]))), [&] { if (n < 3) out.push_back(group(n - 1)); else { std::vector<V> v; for (int g = 1; g < n; ++g) v.push_back(group(g)); out.push_back(tuple(std::move(v))); } return true; });
        return 0;
    });
    return list(std::move(out));
}
// _re.split(program, text, maxsplit)
static V re_split(const Args& a) {
    ReText t(a[1]); std::vector<V> out; int64_t max = index_of(a[2]), last = 0, n = 0; if (max < 0) return list({t.part(0, t.size)});
    t.with(a[0], t.size, [&](auto& m) {
        m.each(0, [&] { out.push_back(t.part(last, m.reg[0])); for (int g = 1; g < m.p->groups; ++g) out.push_back(m.reg[2 * g] < 0 ? V::Nil() : t.part(m.reg[2 * g], m.reg[2 * g + 1])); last = m.reg[1]; return ++n != max; });
        return 0;
    });
    out.push_back(t.part(last, t.size)); return list(std::move(out));
}
// _re.sub(program, [text or group number, ...], text, count) -> (result, number of replacements)
static V re_sub(const Args& a) {
    ReText t(a[2]); std::vector<V> parts = to_vec(a[1]); for (auto& p : parts) p = V(uw(p)); std::string out; int64_t max = index_of(a[3]), last = 0, n = 0;
    if (max >= 0) t.with(a[0], t.size, [&](auto& m) {
        m.each(0, [&] {
            out += t.cut(last, m.reg[0]); last = m.reg[1];
            for (auto& p : parts) if (!p.is(K_STR) && !p.is(K_BYTES)) { int64_t g = index_of(p); if (m.reg[2 * g] >= 0) out += t.cut(m.reg[2 * g], m.reg[2 * g + 1]); } else out += p.is(K_BYTES) ? p.as<BytesObj>()->s : S(p);
            return ++n != max;
        });
        return 0;
    });
    if (!n && !(t.bytes && t.own.as<BytesObj>()->mut)) return tuple({t.own, V::Int(0)});
    out += t.cut(last, t.size); return tuple({t.make(std::move(out)), V::Int(n)});
}
// The methods of Pattern and Match that programs call most. re_slow: the Python versions, for wrong and unusual arguments.
static V *re_slow[9], *re_match_class;
enum { RE_MATCH = 1, RE_FULL = 2 };
static V new_match(const V& pattern, const V& text, const V& t, const V& spans, int64_t from, int64_t to) {      // t: text, or its bytes
    static const int re = intern("re"), string = intern("string"), t_ = intern("_t"), s_ = intern("_s"), pos_ = intern("pos"), endpos_ = intern("endpos");
    int64_t n = len(t); auto o = new InstObj; V r(o); o->cls = *re_match_class; o->attrs.start({re, string, t_, s_, pos_, endpos_}, {pattern, text, t, spans, V::Int(std::max<int64_t>(0, std::min(from, n))), V::Int(std::max<int64_t>(0, std::min(to, n)))}); return r;
}
template <int mode> static V pattern_run(const Args& a) {       // search, match, fullmatch
    static const int P = intern("_p"), B = intern("_bytes");
    if (a.n >= 2 && a.n <= 4 && !a.named() && a[0].is(K_INST) && (a.n < 3 || a[2].t == INT) && (a.n < 4 || a[3].t == INT)) {
        auto& at = a[0].as<InstObj>()->attrs; V *p = at.get(P), *b = at.get(B); const V& text = uw(a[1]);
        if (p && b && b->t == BOOL && text.is(b->b ? K_BYTES : K_STR)) {
            V from = a.n > 2 ? a[2] : V::Int(0), to = a.n > 3 ? a[3] : V::Int(INT64_C(1) << 62), way = V::Int(mode), v[] = {*p, a[1], from, to, way}, spans = re_run(Args{v, 5, nullptr}); return spans.none() ? spans : new_match(a[0], a[1], a[1], spans, from.i, to.i);
        }
    }
    return call(*re_slow[mode], a);
}
struct ReIter : IterObj {                              // finditer; hold: a view that keeps a bytearray from changing its size
    V pattern, text, t, hold; int64_t at, end, from; int mode = 0;
    ReIter(const Args& a) : pattern(a[0]), text(a[1]), t(a[2]), hold(a[3]), at(std::max<int64_t>(0, std::min(index_of(a[4]), len(a[2])))), end(index_of(a[5])), from(at) { tname = "callable_iterator"; gc_track(this); }
    void gc_visit(const Visitor& g) override { g(pattern); g(text); g(t); g(hold); }
    bool next(V& o) override {
        if (!t.set()) return false; static const int P = intern("_p"); V v[] = {getattr(pattern, P), t, V::Int(at), V::Int(end), V::Int(mode)}, spans = re_run(Args{v, 5, nullptr});
        if (spans.none()) { pattern = text = t = hold = V(); return false; }
        o = new_match(pattern, text, t, spans, from, end); int64_t b = T(spans)[0].i; at = T(spans)[1].i; mode = b == at ? 4 : 0; return true;       // after an empty match the next one must advance
    }
};
static V re_finditer(const Args& a) { return V(new ReIter(a)); }
// _re.sub_calls(arguments of finditer, function, count) -> as re_sub, with what the function makes of each match
static V re_sub_calls(const Args& a) {
    auto it = new ReIter(a); V keep(it), text = a[2], f = a[6], m; int64_t max = index_of(a[7]), last = 0, n = 0; std::vector<V> out; ReText t(text); static const int join = intern("join"), S_ = intern("_s");
    while (it->next(m)) {
        if (max && n >= max) break; V s = *m.as<InstObj>()->attrs.get(S_); int64_t from = T(s)[0].i, to = T(s)[1].i; if (last < from) out.push_back(t.part(last, from));
        V x = callv(f, m); if (!x.none()) out.push_back(std::move(x)); last = to; ++n;
    }
    if (last < t.size) out.push_back(t.part(last, t.size)); return tuple({callm(t.bytes ? bytes("") : str(""), join, list(std::move(out))), V::Int(n)});
}
struct MatchView { const V *text = nullptr, *spans = nullptr; int64_t groups = 0;
    explicit MatchView(const Args& a) { static const int t_ = intern("_t"), s_ = intern("_s"); if (a.named() || !a.n || !a[0].is(K_INST)) return; auto& at = a[0].as<InstObj>()->attrs; V *t = at.get(t_), *s = at.get(s_); if (!t || !s || !s->is(K_TUPLE)) return; text = t; spans = s; groups = (int64_t)T(*s).size() / 2; }
    V place(const Args& a, const V& g) const {                 // the number of the group with that name
        static const int re = intern("re"), ix = intern("_index"); if (!text || !g.is(K_STR)) return g; V* p = a[0].as<InstObj>()->attrs.get(re); V* d = p && p->is(K_INST) ? p->as<InstObj>()->attrs.get(ix) : nullptr; V* n = d ? d->as<DictObj>()->get(g) : nullptr; return n ? *n : g;
    }
    bool has(const V& g) const { return text && g.t == INT && g.i >= 0 && g.i < groups; }
    V group(const ReText& t, int64_t g, const V& none) const { auto& s = T(*spans); return s[2 * g].i < 0 ? none : t.part(s[2 * g].i, s[2 * g + 1].i); }
};
static V match_group(const Args& a) {
    MatchView m(a); if (m.text && a.n == 1) return m.group(ReText(*m.text), 0, V::Nil()); if (a.n == 2) { V g = m.place(a, a[1]); if (m.has(g)) return m.group(ReText(*m.text), g.i, V::Nil()); }
    if (m.text && a.n > 2) { std::vector<V> at; for (int i = 1; i < a.n; ++i) { at.push_back(m.place(a, a[i])); if (!m.has(at.back())) return call(*re_slow[3], a); } ReText t(*m.text); for (V& g : at) g = m.group(t, g.i, V::Nil()); return tuple(at); }
    return call(*re_slow[3], a);
}
static V match_item(const Args& a) {
    MatchView m(a); if (a.n == 2) { V g = m.place(a, a[1]); if (m.has(g)) return m.group(ReText(*m.text), g.i, V::Nil()); } return call(*re_slow[8], a);
}
static V match_groups(const Args& a) {
    MatchView m(a); if (!m.text || a.n > 2) return call(*re_slow[4], a); ReText t(*m.text); V none = a.n == 2 ? a[1] : V::Nil(); auto o = TupleObj::make((size_t)m.groups - 1); V r(o); for (int64_t g = 1; g < m.groups; ++g) o->v[g - 1] = m.group(t, g, none); return r;
}
template <int kind> static V match_place(const Args& a) {       // 0 start, 1 end, 2 span
    MatchView m(a); V g = a.n == 2 ? m.place(a, a[1]) : V::Int(0); if (a.n > 2 || !m.has(g)) return call(*re_slow[5 + kind], a); auto& s = T(*m.spans); return kind == 2 ? tuple({s[2 * g.i], s[2 * g.i + 1]}) : s[2 * g.i + kind];
}
static V re_setup(const Args& a) {                 // (Pattern, Match)
    auto hook = [](const V& c, int slot, const char* name, NF f) { auto& at = c.as<ClassObj>()->attrs; int id = intern(name); V* p = at.get(id); if (!p) return; re_slow[slot] = new V(*p); auto n = new NativeObj(name, f); n->meth = true; at.put(id, V(n)); };
    re_match_class = new V(a[1]); hook(a[0], 0, "search", pattern_run<0>); hook(a[0], RE_MATCH, "match", pattern_run<RE_MATCH>); hook(a[0], RE_FULL, "fullmatch", pattern_run<RE_FULL>);
    hook(a[1], 3, "group", match_group); hook(a[1], 8, "__getitem__", match_item); hook(a[1], 4, "groups", match_groups); hook(a[1], 5, "start", match_place<0>); hook(a[1], 6, "end", match_place<1>); hook(a[1], 7, "span", match_place<2>); ++class_ver; return V::Nil();
}
static V re_slice(const Args& a) { return ReText(a[0]).part(index_of(a[1]), index_of(a[2])); }
