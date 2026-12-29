// Backtracking regular expression engine with Python syntax; used by pylib/re.py.
bool is_ws(uint32_t c); uint32_t clow(uint32_t c); bool calpha(uint32_t c); bool calnum(uint32_t c); uint32_t cup(uint32_t c); int cdecimal(uint32_t c);
enum ReT { R_CHAR, R_ANY, R_SET, R_BOL, R_EOL, R_ABEG, R_AEND, R_WB, R_NWB, R_GS, R_GE, R_ALT, R_REP1, R_REP, R_LOOP, R_LOOK, R_ATOM, R_BREF, R_COND, R_DONE, R_NOP };
struct ReMap {                                                         // a set of characters: those up to 255 one by one, hi if any other may be in it
    uint64_t b[4] = {}; bool hi = false;
    void add(const ReMap& o) { for (int k = 0; k < 4; ++k) b[k] |= o.b[k]; hi = hi || o.hi; }
    void all() { for (auto& x : b) x = ~0ull; hi = true; }
    bool meets(const ReMap& o) const { bool r = hi && o.hi; for (int k = 0; k < 4; ++k) r = r || (b[k] & o.b[k]); return r; }
};
struct ReN {
    ReT t; ReN* next = nullptr; uint32_t c = 0; bool neg = false, icase = false, dotall = false, multi = false, greedy = true, behind = false, ascii = false;
    std::vector<std::pair<uint32_t, uint32_t>> rng; std::vector<std::pair<char, bool>> cls; std::vector<ReN*> alts; ReN* body = nullptr; int g = 0, id = 0, w = 0; int64_t lo = 0, hi = 0;
    ReMap map, after; std::vector<ReMap> firsts; bool filter = false, solo = false, optional = false;      // see ReSets
    explicit ReN(ReT x) : t(x) {}
};
struct ReProg : Obj { std::vector<std::unique_ptr<ReN>> own; ReN* start = nullptr; int groups = 1, loops = 0; std::vector<std::pair<std::string, int>> names; ReMap first; bool filter = false, anchored = false; ReProg() : Obj(K_ELLIPSIS) {} };
enum { RF_I = 2, RF_M = 8, RF_S = 16, RF_X = 64, RF_A = 256 };
struct ReFrag { ReN *a, *z; int64_t w; };                              // w: fixed width, or -1
struct ReParser {
    std::vector<uint32_t> p; size_t i = 0; int fl; ReProg* pr; std::vector<bool> open; std::vector<int64_t> gw;
    [[noreturn]] void err(const std::string& m, int64_t at = -1) { throw_exc(mkexc(E_ValueError, {str(m), V::Int(at < 0 ? (int64_t)i : at)})); }
    ReN* mk(ReT t) { pr->own.emplace_back(new ReN(t)); auto n = pr->own.back().get(); n->icase = fl & RF_I; n->dotall = fl & RF_S; n->multi = fl & RF_M; n->ascii = fl & RF_A; return n; }
    bool more() { return i < p.size(); }
    bool eat(uint32_t c) { if (more() && p[i] == c) { ++i; return true; } return false; }
    ReFrag one(ReN* n, int64_t w) { return {n, n, w}; }
    ReFrag alt() {
        std::vector<ReFrag> v; v.push_back(seq()); while (eat('|')) v.push_back(seq()); if (v.size() == 1) return v[0];
        auto n = mk(R_ALT), e = mk(R_NOP); int64_t w = v[0].w; for (auto& f : v) { n->alts.push_back(f.a); f.z->next = e; if (f.w != w) w = -1; } return {n, e, w};
    }
    ReFrag seq() { ReN* s = mk(R_NOP); ReFrag r = one(s, 0); while (more() && p[i] != '|' && p[i] != ')') { ReFrag f = quant(); r.z->next = f.a; r.z = f.z; r.w = r.w < 0 || f.w < 0 ? -1 : r.w + f.w; } return r; }
    bool num(int64_t& n) { size_t b = i; n = 0; while (more() && p[i] >= '0' && p[i] <= '9') n = n * 10 + (p[i++] - '0'); return i > b; }
    ReFrag quant() {
        size_t at = i; ReFrag f = atom(); bool did = false;
        while (more()) {
            if (fl & RF_X) skipx();
            if (!more()) break;
            int64_t lo, hi; uint32_t c = p[i]; size_t save = i;
            if (c == '*') { lo = 0; hi = INT64_MAX; ++i; } else if (c == '+') { lo = 1; hi = INT64_MAX; ++i; } else if (c == '?') { lo = 0; hi = 1; ++i; }
            else if (c == '{') { ++i; bool l = num(lo), cm = eat(','); bool h = cm ? num(hi) : false; if (!eat('}') || (!l && !cm)) { i = save; break; } if (!l) lo = 0; if (!cm) hi = lo; else if (!h) hi = INT64_MAX; if (hi < lo) err("min repeat greater than max repeat", (int64_t)save); }
            else break;
            if (did) err("multiple repeat", (int64_t)save);
            did = true; bool gr = !eat('?'), poss = gr && eat('+');
            ReT t = f.a->t; bool single = f.a == f.z && (t == R_CHAR || t == R_ANY || t == R_SET);
            if (f.a == f.z && (t == R_BOL || t == R_EOL || t == R_ABEG || t == R_AEND || t == R_WB || t == R_NWB)) err("nothing to repeat", (int64_t)save);
            auto n = mk(single ? R_REP1 : R_REP); n->lo = lo; n->hi = hi; n->greedy = gr; n->body = f.a;
            if (!single) { n->id = pr->loops++; auto l = mk(R_LOOP); l->body = n; f.z->next = l; }
            f = one(n, lo == hi && f.w >= 0 ? f.w * lo : -1); if (poss) f = atomic(f);
        }
        return f;
    }
    ReFrag atomic(ReFrag f) { auto n = mk(R_ATOM); f.z->next = mk(R_DONE); n->body = f.a; return one(n, f.w); }
    void skipx() { while (more()) { if (is_ws(p[i])) ++i; else if (p[i] == '#') { while (more() && p[i] != '\n') ++i; } else break; } }
    uint32_t hexn(int n) { uint32_t v = 0; for (int k = 0; k < n; ++k) { if (!more()) err("incomplete escape"); uint32_t c = p[i++]; int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1; if (d < 0) err("incomplete escape"); v = v * 16 + d; } return v; }
    bool simple_esc(uint32_t c, uint32_t& o) { switch (c) { case 'n': o = '\n'; return true; case 't': o = '\t'; return true; case 'r': o = '\r'; return true; case 'f': o = '\f'; return true; case 'v': o = '\v'; return true; case 'a': o = 7; return true; case 'x': o = hexn(2); return true; case 'u': o = hexn(4); return true; case 'U': o = hexn(8); return true; case '0': o = 0; while (more() && p[i] >= '0' && p[i] <= '7' && o < 32) o = o * 8 + (p[i++] - '0'); return true; default: return false; } }
    bool octal(uint32_t c, uint32_t& o, bool cls) {              // \NNN is octal; inside a set \N and \NN are too
        if (c < '0' || c > '7') return false; size_t j = i; uint32_t v = c - '0'; int n = 1; while (n < 3 && j < p.size() && p[j] >= '0' && p[j] <= '7') { v = v * 8 + (p[j++] - '0'); ++n; }
        if (n < 3 && !cls) return false; if (v > 0377) err("octal escape value \\" + std::string(p.begin() + i - 1, p.begin() + j) + " outside of range 0-0o377", (int64_t)i - 2); i = j; o = v; return true;
    }
    static bool is_cls(uint32_t c) { return c == 'd' || c == 'D' || c == 'w' || c == 'W' || c == 's' || c == 'S'; }
    ReFrag chr(uint32_t c) { auto n = mk(R_CHAR); n->c = !n->icase ? c : n->ascii ? (c >= 'A' && c <= 'Z' ? c + 32 : c) : clow(c); return one(n, 1); }
    std::string name(uint32_t end) { std::string s; while (more() && p[i] != end) put_u8(s, p[i++]); if (!eat(end)) err("missing " + std::string(1, (char)end) + ", unterminated name"); return s; }
    int group_no(const std::string& s) { if (!s.empty() && std::isdigit((unsigned char)s[0])) return std::atoi(s.c_str()); for (auto& n : pr->names) if (n.first == s) return n.second; err("unknown group name '" + s + "'"); }
    ReFrag set() {
        auto n = mk(R_SET); size_t st = i; n->neg = eat('^'); bool first = true;
        for (;;) {
            if (!more()) err("unterminated character set", (int64_t)st - 1);
            uint32_t c = p[i++]; if (c == ']' && !first) break; first = false;
            auto item = [&](uint32_t& o) { if (c != '\\') { o = c; return true; } if (!more()) err("bad escape (end of pattern)"); c = p[i++]; if (is_cls(c)) { n->cls.push_back({(char)std::tolower(c), c < 'a'}); return false; } if (c == 'b') { o = 8; return true; } if (octal(c, o, true)) return true; if (!simple_esc(c, o)) { if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) err("bad escape \\" + std::string(1, (char)c), (int64_t)i - 2); o = c; } return true; };
            uint32_t a, b; if (!item(a)) continue; b = a;
            if (i + 1 < p.size() && p[i] == '-' && p[i + 1] != ']') { ++i; c = p[i++]; if (!item(b)) err("bad character range"); if (b < a) err("bad character range"); }
            n->rng.push_back({a, b});
        }
        return one(n, 1);
    }
    ReFrag atom() {
        if (fl & RF_X) { skipx(); if (!more() || p[i] == '|' || p[i] == ')') return one(mk(R_NOP), 0); }
        size_t at = i; uint32_t c = p[i++];
        switch (c) {
            case '.': return one(mk(R_ANY), 1); case '^': return one(mk(R_BOL), 0); case '$': return one(mk(R_EOL), 0); case '[': return set();
            case '*': case '+': case '?': err("nothing to repeat", (int64_t)at);
            case '(': return paren(at);
            case '\\': {
                if (!more()) err("bad escape (end of pattern)", (int64_t)at);
                c = p[i++]; uint32_t o; if (is_cls(c)) { auto n = mk(R_SET); n->cls.push_back({(char)std::tolower(c), c < 'a'}); return one(n, 1); }
                if (c == 'b') return one(mk(R_WB), 0); if (c == 'B') return one(mk(R_NWB), 0); if (c == 'A') return one(mk(R_ABEG), 0); if (c == 'Z') return one(mk(R_AEND), 0);
                if (c != '0' && octal(c, o, false)) return chr(o);
                if (c >= '1' && c <= '9') { int g = c - '0'; if (more() && p[i] >= '0' && p[i] <= '9') g = g * 10 + (p[i++] - '0'); if (g >= pr->groups) err("invalid group reference " + std::to_string(g), (int64_t)at + 1); if (open[g]) err("cannot refer to an open group", (int64_t)at); auto n = mk(R_BREF); n->g = g; return one(n, gw[g]); }
                if (simple_esc(c, o)) return chr(o); if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) err("bad escape \\" + std::string(1, (char)c), (int64_t)at); return chr(c);
            }
            default: return chr(c);
        }
    }
    ReFrag close(ReFrag f, size_t at) { if (!eat(')')) err("missing ), unterminated subpattern", (int64_t)at); return f; }
    ReFrag paren(size_t at) {
        int g = 0, old = fl;
        if (eat('?')) {
            if (!more()) err("unexpected end of pattern"); uint32_t c = p[i++];
            if (c == ':') { auto f = close(alt(), at); fl = old; return f; }
            if (c == '#') { while (more() && p[i] != ')') ++i; return close(one(mk(R_NOP), 0), at); }
            if (c == '>') { auto f = close(alt(), at); fl = old; return atomic(f); }
            if (c == '=' || c == '!') return look(c == '!', false, at);
            if (c == '<' && more() && (p[i] == '=' || p[i] == '!')) { bool ng = p[i++] == '!'; return look(ng, true, at); }
            if (c == '(') { auto n = mk(R_COND), e = mk(R_NOP); n->g = group_no(name(')')); if (n->g >= pr->groups) err("invalid group reference"); auto y = seq(); y.z->next = e; n->alts = {y.a, e}; if (eat('|')) { auto z = seq(); z.z->next = e; n->alts[1] = z.a; } return close({n, e, -1}, at); }
            if (c == 'P') { if (eat('=')) { std::string s = name(')'); auto n = mk(R_BREF); n->g = group_no(s); return one(n, gw[n->g]); } if (!eat('<')) err("unknown extension ?P"); g = -1; }
            else if (c == '<') err("unknown extension ?<");
            else { bool on = true; int add = 0, del = 0; for (;; c = more() ? p[i++] : 0) { if (c == '-') { on = false; continue; } int b = c == 'i' ? RF_I : c == 'm' ? RF_M : c == 's' ? RF_S : c == 'x' ? RF_X : c == 'a' ? RF_A : c == 'u' ? 32 : c == 'L' ? 4 : 0; if (!b) break; (on ? add : del) |= b; } if (c == ')') { if (at != 0) err("global flags not at the start of the expression", (int64_t)at); fl |= add; return one(mk(R_NOP), 0); } if (c != ':') err("unknown extension"); fl = (fl | add) & ~del; auto f = close(alt(), at); fl = old; return f; }
        }
        std::string nm; if (g == -1) { size_t b = i; nm = name('>'); if (nm.empty()) err("missing group name", (int64_t)b); if (std::any_of(nm.begin(), nm.end(), [](unsigned char c) { return c < 128 && c != '_' && !std::isalnum(c); }) || std::isdigit((unsigned char)nm[0])) err("bad character in group name " + repr(str(nm)), (int64_t)b); } g = pr->groups++; if (!nm.empty()) { for (auto& n : pr->names) if (n.first == nm) err("redefinition of group name '" + nm + "' as group " + std::to_string(g) + "; was group " + std::to_string(n.second), (int64_t)(i - 1 - cps(nm).size())); pr->names.push_back({nm, g}); }
        open.resize(g + 1); gw.resize(g + 1); open[g] = true; auto a = mk(R_GS), z = mk(R_GE); a->g = z->g = g; auto f = close(alt(), at); open[g] = false; gw[g] = f.w; a->next = f.a; f.z->next = z; fl = old; return {a, z, f.w};
    }
    ReFrag look(bool ng, bool bh, size_t at) { int old = fl; auto n = mk(R_LOOK); n->neg = ng; n->behind = bh; auto f = close(alt(), at); if (bh && f.w < 0) throw_exc(mkexc(E_ValueError, {str("look-behind requires fixed-width pattern"), V::Nil()})); n->w = (int)f.w; f.z->next = mk(R_DONE); n->body = f.a; fl = old; return one(n, 0); }
};
struct ReM0 {                                                          // what one character matches
    static uint32_t fold(uint32_t c, bool ascii) { return ascii ? (c >= 'A' && c <= 'Z' ? c + 32 : c) : clow(c); }
    static bool word(uint32_t c, bool a) { return c == '_' || ((!a || c < 128) && calnum(c)); }
    static bool incls(char k, uint32_t c, bool a) { return k == 'd' ? (c >= '0' && c <= '9') || (!a && c >= 128 && cdecimal(c) >= 0) : k == 'w' ? word(c, a) : a ? c == ' ' || (c >= 9 && c <= 13) : is_ws(c); }
    static bool inset(const ReN* n, uint32_t c) { for (auto& r : n->rng) if (c >= r.first && c <= r.second) return true; for (auto& k : n->cls) if (incls(k.first, c, n->ascii) != k.second) return true; return false; }
    static bool one(const ReN* n, uint32_t c) {
        if (n->t == R_CHAR) return (n->icase ? fold(c, n->ascii) : c) == n->c; if (n->t == R_ANY) return n->dotall || c != '\n';
        bool r = inset(n, c); if (!r && n->icase) { uint32_t l = fold(c, n->ascii); r = inset(n, l); if (!r && l >= 'a' && l <= 'z') r = inset(n, l - 32); else if (!r && l > 127 && !n->ascii) r = inset(n, cup(l)); } return r != n->neg;
    }
};
struct ReSets {                                                        // after parsing: the characters each node takes, and those that can follow
    ReProg* p;
    static bool chr(const ReN* n) { return n->t == R_CHAR || n->t == R_ANY || n->t == R_SET; }
    struct Walk { ReMap m; bool empty = false; std::unordered_set<const ReN*> seen; };
    void first(const ReN* n, Walk& w) {                                // superset of the characters a match from n can begin with; empty: it may need none
        for (; n; n = n->next) {
            if (!w.seen.insert(n).second) return;
            switch (n->t) {
                case R_CHAR: case R_ANY: case R_SET: w.m.add(n->map); return;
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
        for (auto& o : p->own) if (chr(o.get())) { for (int c = 0; c < 256; ++c) if (ReM0::one(o.get(), c)) o->map.b[c >> 6] |= 1ull << (c & 63); o->map.hi = o->t != R_CHAR || o->c > 255 || (o->icase && !o->ascii); }
        for (auto& o : p->own) {
            if (o->t == R_REP1) { Walk w; first(o->next, w); o->filter = !w.empty; o->after = w.m; o->solo = o->filter && !o->body->map.meets(w.m); }
            if (o->t == R_ALT) for (auto a : o->alts) { Walk w; first(a, w); if (w.empty) w.m.all(); o->firsts.push_back(w.m); o->optional = o->optional || w.empty; }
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
    bool wb(int64_t i, bool a) { bool x = i > 0 && word(s[i - 1], a), y = i < end && word(s[i], a); return x != y; }
    void set(int slot, int64_t v) { bt.push_back({UNDO, (uint64_t)slot, reg[slot], nullptr}); reg[slot] = v; }
    void keep(size_t base) { size_t w = base; for (size_t r = base; r < bt.size(); ++r) if (bt[r].kind == UNDO) bt[w++] = bt[r]; bt.resize(w); }
    void unwind(size_t base) { while (bt.size() > base) { if (bt.back().kind == UNDO) reg[bt.back().k] = bt.back().i; bt.pop_back(); } }
    bool run(const ReN* n, int64_t i, bool inner = false, int64_t want = -1) {
        const size_t base = bt.size(); int64_t k; Bt e;
        for (;;) {
            switch (n->t) {
                case R_NOP: n = n->next; continue;
                case R_CHAR: case R_ANY: case R_SET: if (i >= end || !is(n, s[i])) goto back; ++i; n = n->next; continue;
                case R_BOL: if (!(i == 0 || (n->multi && s[i - 1] == '\n'))) goto back; n = n->next; continue;
                case R_EOL: if (!(i == end || (i == end - 1 && s[i] == '\n') || (n->multi && s[i] == '\n'))) goto back; n = n->next; continue;
                case R_ABEG: if (i) goto back; n = n->next; continue;
                case R_AEND: if (i != end) goto back; n = n->next; continue;
                case R_WB: if (!end || !wb(i, n->ascii)) goto back; n = n->next; continue;
                case R_NWB: if (!end || wb(i, n->ascii)) goto back; n = n->next; continue;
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
                    size_t here = bt.size(); int64_t st = stop; bool r = n->behind ? i - n->w >= 0 && run(n->body, i - n->w, true, i) : run(n->body, i, true); stop = st;
                    if (r == n->neg) { unwind(here); goto back; } if (r) keep(here); n = n->next; continue;
                }
                case R_ATOM: { size_t here = bt.size(); int64_t st = stop; if (!run(n->body, i, true)) { stop = st; goto back; } keep(here); i = stop; stop = st; n = n->next; continue; }
                case R_BREF: {
                    int64_t a = reg[2 * n->g], b = reg[2 * n->g + 1]; if (a < 0 || b - a > end - i) goto back;
                    for (; a < b; ++a, ++i) if (n->icase ? fold(s[a], n->ascii) != fold(s[i], n->ascii) : s[a] != s[i]) goto back;
                    n = n->next; continue;
                }
                case R_COND: n = n->alts[reg[2 * n->g + 1] >= 0 ? 0 : 1]; continue;
                case R_DONE: if (inner ? want >= 0 && i != want : (full && i != end) || i == refuse) goto back; stop = i; return true;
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
struct ReText {                                                        // the text of a search: bytes, a string of ASCII letters as it is, or the characters of another string
    V own; bool bytes; const std::string* raw; std::shared_ptr<std::vector<uint32_t>> wide; int64_t size;
    explicit ReText(const V& v) : own(uw(v)), bytes(own.is(K_BYTES)), raw(bytes ? &own.as<BytesObj>()->s : &S(own)) {
        size = (int64_t)raw->size(); if (bytes || own.as<StrObj>()->ascii()) return;
        static struct { V text; std::shared_ptr<std::vector<uint32_t>> w; } held[4]; static int turn = 0;       // texts searched last
        for (auto& h : held) if (h.text.set() && h.text.o == own.o) wide = h.w;
        if (!wide) { wide = std::make_shared<std::vector<uint32_t>>(cps(*raw)); auto& h = held[turn++ & 3]; h.text = own; h.w = wide; }
        size = (int64_t)wide->size();
    }
    std::string cut(int64_t a, int64_t b) const { if (wide) { auto o = own.as<StrObj>(); size_t p = o->off(a); return raw->substr(p, o->off(b) - p); } return raw->substr(a, b - a); }
    V make(std::string x) const { return bytes ? V(new BytesObj(std::move(x))) : str(std::move(x)); }
    V part(int64_t a, int64_t b) const { return make(cut(a, b)); }
    template <class F> auto with(const V& prog, int64_t end, F f) const { auto p = static_cast<ReProg*>(prog.o); end = std::max<int64_t>(0, std::min(size, end)); if (wide) { ReM<uint32_t> m(wide->data(), size, end, p); return f(m); } ReM<uint8_t> m((const uint8_t*)raw->data(), size, end, p); return f(m); }
};
// _re.compile(pattern, flags) -> (program, group count, {name: index}, flags)
static V re_compile(const Args& a) {
    ReParser p; auto pr = new ReProg; V r(pr); p.pr = pr; p.fl = (int)index_of(a[1]); p.p = cps(a[0].is(K_BYTES) ? a[0].as<BytesObj>()->s : S(a[0])); p.open = {false}; p.gw = {-1};
    if (p.p.size() > 3 && p.p[0] == '(' && p.p[1] == '?') for (size_t k = 2; k < p.p.size() && p.p[k] >= 'a' && p.p[k] <= 'z'; ++k) if (p.p[k + 1] == ')') for (size_t j = 2; j <= k; ++j) p.fl |= p.p[j] == 'x' ? RF_X : 0;
    auto f = p.alt(); if (p.more()) p.err("unbalanced parenthesis"); f.z->next = p.mk(R_DONE); pr->start = f.a; ReSets{pr}.run();
    V d = dict(); for (auto& n : pr->names) d.as<DictObj>()->put(str(n.first), V::Int(n.second)); return tuple({r, V::Int(pr->groups - 1), d, V::Int(p.fl)});
}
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
static V *re_slow[8], *re_match_class;
enum { RE_MATCH = 1, RE_FULL = 2 };
template <int mode> static V pattern_run(const Args& a) {       // search, match, fullmatch
    static const int P = intern("_p"), B = intern("_bytes"), re = intern("re"), string = intern("string"), t_ = intern("_t"), s_ = intern("_s"), pos_ = intern("pos"), endpos_ = intern("endpos");
    if (a.n >= 2 && a.n <= 4 && !a.named() && a[0].is(K_INST) && (a.n < 3 || a[2].t == INT) && (a.n < 4 || a[3].t == INT)) {
        auto& at = a[0].as<InstObj>()->attrs; V *p = at.get(P), *b = at.get(B); const V& text = uw(a[1]);
        if (p && b && b->t == BOOL && text.is(b->b ? K_BYTES : K_STR)) {
            V from = a.n > 2 ? a[2] : V::Int(0), to = a.n > 3 ? a[3] : V::Int(INT64_C(1) << 62), way = V::Int(mode), v[] = {*p, a[1], from, to, way}, spans = re_run(Args{v, 5, nullptr}); if (spans.none()) return spans;
            int64_t n = len(text); auto o = new InstObj; V r(o); o->cls = *re_match_class; o->attrs.start({re, string, t_, s_, pos_, endpos_}, {a[0], a[1], a[1], spans, V::Int(std::max<int64_t>(0, std::min(from.i, n))), V::Int(std::max<int64_t>(0, std::min(to.i, n)))}); return r;
        }
    }
    return call(*re_slow[mode], a);
}
struct MatchView { const V *text = nullptr, *spans = nullptr; int64_t groups = 0;
    explicit MatchView(const Args& a) { static const int t_ = intern("_t"), s_ = intern("_s"); if (a.named() || !a.n || !a[0].is(K_INST)) return; auto& at = a[0].as<InstObj>()->attrs; V *t = at.get(t_), *s = at.get(s_); if (!t || !s || !s->is(K_TUPLE)) return; text = t; spans = s; groups = (int64_t)T(*s).size() / 2; }
    bool has(const V& g) const { return text && g.t == INT && g.i >= 0 && g.i < groups; }
    V group(const ReText& t, int64_t g, const V& none) const { auto& s = T(*spans); return s[2 * g].i < 0 ? none : t.part(s[2 * g].i, s[2 * g + 1].i); }
};
static V match_group(const Args& a) {
    MatchView m(a); if (m.text && a.n == 1) return m.group(ReText(*m.text), 0, V::Nil()); if (m.text && a.n == 2 && m.has(a[1])) return m.group(ReText(*m.text), a[1].i, V::Nil()); return call(*re_slow[3], a);
}
static V match_groups(const Args& a) {
    MatchView m(a); if (!m.text || a.n > 2) return call(*re_slow[4], a); ReText t(*m.text); V none = a.n == 2 ? a[1] : V::Nil(); auto o = TupleObj::make((size_t)m.groups - 1); V r(o); for (int64_t g = 1; g < m.groups; ++g) o->v[g - 1] = m.group(t, g, none); return r;
}
template <int kind> static V match_place(const Args& a) {       // 0 start, 1 end, 2 span
    MatchView m(a); V g = a.n == 2 ? a[1] : V::Int(0); if (a.n > 2 || !m.has(g)) return call(*re_slow[5 + kind], a); auto& s = T(*m.spans); return kind == 2 ? tuple({s[2 * g.i], s[2 * g.i + 1]}) : s[2 * g.i + kind];
}
static V re_setup(const Args& a) {                 // (Pattern, Match)
    auto hook = [](const V& c, int slot, const char* name, NF f) { auto& at = c.as<ClassObj>()->attrs; int id = intern(name); V* p = at.get(id); if (!p) return; re_slow[slot] = new V(*p); auto n = new NativeObj(name, f); n->meth = true; at.put(id, V(n)); };
    re_match_class = new V(a[1]); hook(a[0], 0, "search", pattern_run<0>); hook(a[0], RE_MATCH, "match", pattern_run<RE_MATCH>); hook(a[0], RE_FULL, "fullmatch", pattern_run<RE_FULL>);
    hook(a[1], 3, "group", match_group); hook(a[1], 4, "groups", match_groups); hook(a[1], 5, "start", match_place<0>); hook(a[1], 6, "end", match_place<1>); hook(a[1], 7, "span", match_place<2>); ++class_ver; return V::Nil();
}
static V re_slice(const Args& a) { return ReText(a[0]).part(index_of(a[1]), index_of(a[2])); }
