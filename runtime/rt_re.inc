// Backtracking regular expression engine with Python syntax; used by pylib/re.py.
bool is_ws(uint32_t c); uint32_t clow(uint32_t c); bool calpha(uint32_t c); bool calnum(uint32_t c); uint32_t cup(uint32_t c); int cdecimal(uint32_t c);
enum ReT { R_CHAR, R_ANY, R_SET, R_BOL, R_EOL, R_ABEG, R_AEND, R_WB, R_NWB, R_GS, R_GE, R_ALT, R_REP1, R_REP, R_LOOP, R_LOOK, R_ATOM, R_BREF, R_COND, R_DONE, R_NOP };
struct ReN {
    ReT t; ReN* next = nullptr; uint32_t c = 0; bool neg = false, icase = false, dotall = false, multi = false, greedy = true, behind = false, ascii = false;
    std::vector<std::pair<uint32_t, uint32_t>> rng; std::vector<std::pair<char, bool>> cls; std::vector<ReN*> alts; ReN* body = nullptr; int g = 0, id = 0, w = 0; int64_t lo = 0, hi = 0;
    explicit ReN(ReT x) : t(x) {}
};
struct ReProg : Obj { std::vector<std::unique_ptr<ReN>> own; ReN* start = nullptr; int groups = 1, loops = 0; std::vector<std::pair<std::string, int>> names; ReProg() : Obj(K_ELLIPSIS) {} };
enum { RF_I = 2, RF_M = 8, RF_S = 16, RF_X = 64, RF_A = 256 };
struct ReFrag { ReN *a, *z; int64_t w; };                              // w: fixed width, or -1
struct ReParser {
    std::vector<uint32_t> p; size_t i = 0; int fl; ReProg* pr; std::vector<bool> open; std::vector<int64_t> gw;
    [[noreturn]] void err(const std::string& m, int64_t at = -1) { throw_exc(mkexc(E_ValueError, {str(m + " at position " + std::to_string(at < 0 ? (int64_t)i : at))})); }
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
            if (f.a == f.z && (t == R_BOL || t == R_NOP) && f.w == 0 && t != R_NOP) err("nothing to repeat", (int64_t)at);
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
    ReFrag chr(uint32_t c) { auto n = mk(R_CHAR); n->c = n->icase ? clow(c) : c; return one(n, 1); }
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
        std::string nm; if (g == -1) nm = name('>'); g = pr->groups++; if (!nm.empty()) { for (auto& n : pr->names) if (n.first == nm) err("redefinition of group name '" + nm + "'"); pr->names.push_back({nm, g}); }
        open.resize(g + 1); gw.resize(g + 1); open[g] = true; auto a = mk(R_GS), z = mk(R_GE); a->g = z->g = g; auto f = close(alt(), at); open[g] = false; gw[g] = f.w; a->next = f.a; f.z->next = z; fl = old; return {a, z, f.w};
    }
    ReFrag look(bool ng, bool bh, size_t at) { int old = fl; auto n = mk(R_LOOK); n->neg = ng; n->behind = bh; auto f = close(alt(), at); if (bh && f.w < 0) err("look-behind requires fixed-width pattern", (int64_t)at); n->w = (int)f.w; f.z->next = mk(R_DONE); n->body = f.a; fl = old; return one(n, 0); }
};
struct ReM {
    const std::vector<uint32_t>& s; int64_t end; bool full; std::vector<int64_t> cap, cnt, last; int64_t stop = 0, refuse = -1;   // refuse: position where an empty match is not acceptable
    static bool word(uint32_t c, bool a) { return c == '_' || ((!a || c < 128) && calnum(c)); }
    static bool incls(char k, uint32_t c, bool a) { return k == 'd' ? (c >= '0' && c <= '9') || (!a && c >= 128 && cdecimal(c) >= 0) : k == 'w' ? word(c, a) : a ? c == ' ' || (c >= 9 && c <= 13) : is_ws(c); }
    static bool inset(const ReN* n, uint32_t c) { for (auto& r : n->rng) if (c >= r.first && c <= r.second) return true; for (auto& k : n->cls) if (incls(k.first, c, n->ascii) != k.second) return true; return false; }
    static bool one(const ReN* n, uint32_t c) {
        if (n->t == R_CHAR) return (n->icase ? clow(c) : c) == n->c; if (n->t == R_ANY) return n->dotall || c != '\n';
        bool r = inset(n, c); if (!r && n->icase) { uint32_t l = clow(c); r = inset(n, l); if (!r && l >= 'a' && l <= 'z') r = inset(n, l - 32); else if (!r && l > 127) r = inset(n, cup(l)); } return r != n->neg;
    }
    bool wb(int64_t i, bool a) { bool x = i > 0 && word(s[i - 1], a), y = i < (int64_t)s.size() && i < end && word(s[i], a); return x != y; }
    bool m(const ReN* n, int64_t i, bool inner = false) {
        for (;;) switch (n->t) {
            case R_NOP: n = n->next; break;
            case R_CHAR: case R_ANY: case R_SET: if (i >= end || !one(n, s[i])) return false; ++i; n = n->next; break;
            case R_BOL: if (!(i == 0 || (n->multi && s[i - 1] == '\n'))) return false; n = n->next; break;
            case R_EOL: if (!(i == end || (i == end - 1 && s[i] == '\n') || (n->multi && s[i] == '\n'))) return false; n = n->next; break;
            case R_ABEG: if (i) return false; n = n->next; break; case R_AEND: if (i != end) return false; n = n->next; break;
            case R_WB: if (!wb(i, n->ascii)) return false; n = n->next; break; case R_NWB: if (wb(i, n->ascii)) return false; n = n->next; break;
            case R_GS: { int64_t o = cnt[n->g]; cnt[n->g] = i; if (m(n->next, i, inner)) return true; cnt[n->g] = o; return false; }
            case R_GE: { int64_t a = cap[2 * n->g], b = cap[2 * n->g + 1]; cap[2 * n->g] = cnt[n->g]; cap[2 * n->g + 1] = i; if (m(n->next, i, inner)) return true; cap[2 * n->g] = a; cap[2 * n->g + 1] = b; return false; }
            case R_ALT: { size_t k = 0; for (; k + 1 < n->alts.size(); ++k) if (m(n->alts[k], i, inner)) return true; n = n->alts[k]; break; }
            case R_REP1: {
                int64_t mx = n->hi > end - i ? end - i : n->hi, k = 0;
                if (n->greedy) { while (k < mx && one(n->body, s[i + k])) ++k; const ReN* x = n->next; while (x->t == R_NOP && x->next) x = x->next; for (; k >= n->lo; --k) { if (x->t == R_CHAR && !(i + k < end && one(x, s[i + k]))) continue; if (m(n->next, i + k, inner)) return true; } return false; }
                while (k < n->lo) { if (k >= mx || !one(n->body, s[i + k])) return false; ++k; }
                for (;;) { if (m(n->next, i + k, inner)) return true; if (k >= mx || !one(n->body, s[i + k])) return false; ++k; }
            }
            case R_REP: { int q = nl + n->id; int64_t c = cnt[q], l = last[n->id]; cnt[q] = 0; last[n->id] = -1; if (loop(n, i, inner)) return true; cnt[q] = c; last[n->id] = l; return false; }
            case R_LOOP: return loop(n->body, i, inner);
            case R_LOOK: { auto sc = cap; auto sn = cnt; auto sl = last; int64_t st = stop; bool r; if (n->behind) r = i - n->w >= 0 && at(n->body, i - n->w, i); else r = m(n->body, i, true); if (n->neg || !r) { cap = sc; } cnt = sn; last = sl; stop = st; if (r == n->neg) return false; if (m(n->next, i, inner)) return true; cap = sc; return false; }
            case R_ATOM: { auto sc = cap; auto sn = cnt; auto sl = last; int64_t w = want, st = stop; want = -1; bool r = m(n->body, i, true); want = w; int64_t e = stop; stop = st; cnt = sn; last = sl; if (r && m(n->next, e, inner)) return true; cap = sc; return false; }
            case R_BREF: { int64_t a = cap[2 * n->g], b = cap[2 * n->g + 1]; if (a < 0 || b - a > end - i) return false; for (; a < b; ++a, ++i) if (n->icase ? clow(s[a]) != clow(s[i]) : s[a] != s[i]) return false; n = n->next; break; }
            case R_COND: n = n->alts[cap[2 * n->g + 1] >= 0 ? 0 : 1]; break;
            case R_DONE: if (!inner && ((full && i != end) || i == refuse)) return false; if (inner && want >= 0 && i != want) return false; stop = i; return true;
            default: return false;
        }
    }
    int nl = 0; int64_t want = -1;
    bool at(const ReN* b, int64_t i, int64_t w) { int64_t o = want; want = w; bool r = m(b, i, true); want = o; return r; }
    bool loop(const ReN* n, int64_t i, bool inner) {
        int q = nl + n->id; int64_t c = cnt[q], l = last[n->id];
        auto body = [&]() { cnt[q] = c + 1; last[n->id] = i; if (m(n->body, i, inner)) return true; cnt[q] = c; last[n->id] = l; return false; };
        if (c < n->lo) return body();
        if (n->greedy) { if (c < n->hi && i != l && body()) return true; return m(n->next, i, inner); }
        if (m(n->next, i, inner)) return true; return c < n->hi && i != l && body();
    }
};
// _re.compile(pattern, flags) -> (program, group count, {name: index}, flags)
static V re_compile(const Args& a) {
    ReParser p; auto pr = new ReProg; V r(pr); p.pr = pr; p.fl = (int)index_of(a[1]); p.p = cps(a[0].is(K_BYTES) ? a[0].as<BytesObj>()->s : S(a[0])); p.open = {false}; p.gw = {-1};
    if (p.p.size() > 3 && p.p[0] == '(' && p.p[1] == '?') for (size_t k = 2; k < p.p.size() && p.p[k] >= 'a' && p.p[k] <= 'z'; ++k) if (p.p[k + 1] == ')') for (size_t j = 2; j <= k; ++j) p.fl |= p.p[j] == 'x' ? RF_X : 0;
    auto f = p.alt(); if (p.more()) p.err("unbalanced parenthesis"); f.z->next = p.mk(R_DONE); pr->start = f.a;
    V d = dict(); for (auto& n : pr->names) d.as<DictObj>()->put(str(n.first), V::Int(n.second)); return tuple({r, V::Int(pr->groups - 1), d, V::Int(p.fl)});
}
// _re.run(program, text, pos, endpos, mode) -> flat tuple of spans or None; mode 0 search, 1 match, 2 fullmatch; +4: refuse empty match at pos
static V re_run(const Args& a) {
    static V held; static std::vector<uint32_t> text; if (!held.set() || held.o != a[1].o) { text = cps(S(a[1])); held = a[1]; }
    auto p = static_cast<ReProg*>(a[0].o); int64_t n = (int64_t)text.size(), pos = std::max<int64_t>(0, index_of(a[2])), end = std::min(n, index_of(a[3])); int mode = (int)index_of(a[4]); bool noempty = mode & 4; mode &= 3;
    ReM m{text, end, mode == 2}; m.nl = p->groups; const ReN* st = p->start; while (st->t == R_NOP && st->next) st = st->next;
    for (int64_t i = pos; i <= end; ++i) {
        if (mode == 0 && st->t == R_CHAR && !(i < end && ReM::one(st, text[i]))) continue;
        m.cap.assign(p->groups * 2, -1); m.cnt.assign(p->groups + p->loops, 0); m.last.assign(p->loops, -1);
        m.refuse = noempty && i == pos ? i : -1;
        if (m.m(p->start, i)) { std::vector<V> r{V::Int(i), V::Int(m.stop)}; for (size_t k = 2; k < m.cap.size(); ++k) r.push_back(V::Int(m.cap[k])); return tuple(r); }
        if (mode) break;
    }
    return V::Nil();
}
