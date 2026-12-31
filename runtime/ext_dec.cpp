// _dec: the common cases of decimal.Decimal and decimal.Context. The functions below take the place of the methods of
// the Python version (see hook), and leave to it whatever they do not handle.
// Handled: finite numbers whose exact result has at most 38 digits, no clamping, no subnormals, no overflow.
#include "viper_ext.hpp"
#include <charconv>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
typedef unsigned __int128 U;
const int64_t FAR_EXP = 1000000000000000000;           // exponents beyond this are left to the Python version
struct Num { bool neg; U c; int64_t e; int digits; };
struct Names { int sign = intern("_sign"), coef = intern("_int"), exp = intern("_exp"), special = intern("_is_special"), prec = intern("prec"), emin = intern("Emin"), emax = intern("Emax"), clamp = intern("clamp"), rounding = intern("rounding"), flags = intern("flags"), traps = intern("traps"), ignored = intern("_ignored_flags"), capitals = intern("capitals"), get = intern("get"); };
const Names& N() { static Names n; return n; }
V *cls_decimal, *sig_inexact, *sig_rounded, *sig_float, *cls_context, *default_context, *context_var, *get_context, *no_flags, *cls_tuple;        // never freed: other objects may outlive them at exit
U ten(int n) { static const auto t = [] { std::array<U, 39> t; t[0] = 1; for (int i = 1; i < 39; ++i) t[i] = t[i - 1] * 10; return t; }(); return t[n]; }
int count(U c) { if (!c) return 1; uint64_t hi = (uint64_t)(c >> 64); int bits = hi ? 128 - __builtin_clzll(hi) : 64 - __builtin_clzll((uint64_t)c), n = bits * 1233 >> 12; return n >= 38 ? 38 : n + (c >= ten(n)); }      // 0 has one digit
std::string text(U c) {                            // 128 bit divisions are slow: 19 digits at a time
    static const auto two = [] { std::array<char, 200> t; for (int k = 0; k < 100; ++k) { t[2 * k] = (char)('0' + k / 10); t[2 * k + 1] = (char)('0' + k % 10); } return t; }(); auto put = [](char* p, uint64_t k) { std::memcpy(p, two.data() + 2 * k, 2); };
    char b[60]; int i = 60; const uint64_t E19 = 10000000000000000000ULL; while (c > ~(uint64_t)0) { U q = c / E19; uint64_t r = (uint64_t)(c - q * E19); c = q; for (int k = 0; k < 9; ++k) { put(b + (i -= 2), r % 100); r /= 100; } b[--i] = (char)('0' + r); }
    uint64_t r = (uint64_t)c; while (r >= 100) { put(b + (i -= 2), r % 100); r /= 100; } if (r >= 10) put(b + (i -= 2), r); else b[--i] = (char)('0' + r); return std::string(b + i, 60 - i);
}
V* field(const V& o, int id, size_t place = 0) { return o.as<InstObj>()->attrs.get(id, place); }
bool decimal(const V& v) { return v.is(K_INST) && (v.as<InstObj>()->cls.o == cls_decimal->o || v.as<InstObj>()->c()->subof(cls_decimal->as<ClassObj>())); }
bool parts(const V& v, const V*& s, const V*& c, const V*& e) {      // of a finite Decimal
    static const int ids[] = {N().sign, N().coef, N().exp, N().special}; const V* sp;
    if (auto f = v.as<InstObj>()->attrs.fixed(ids)) { s = &f[0].v; c = &f[1].v; e = &f[2].v; sp = &f[3].v; } else { s = field(v, ids[0]); c = field(v, ids[1], 1); e = field(v, ids[2], 2); sp = field(v, ids[3], 3); }
    return sp && s && c && e && sp->t == BOOL && !sp->b && s->t == INT && e->t == INT && c->is(K_STR) && e->i <= FAR_EXP && e->i >= -FAR_EXP;
}
bool eight(const char* p, uint64_t& w) {            // 8 digits at once; false: not all of them are digits
    std::memcpy(&w, p, 8); if (((w & 0xF0F0F0F0F0F0F0F0ull) | ((w + 0x0606060606060606ull) & 0xF0F0F0F0F0F0F0F0ull) >> 4) != 0x3333333333333333ull) return false;
    w = (w & 0x0F0F0F0F0F0F0F0Full) * 2561 >> 8; w = (w & 0x00FF00FF00FF00FFull) * 6553601 >> 16; w = (w & 0x0000FFFF0000FFFFull) * 42949672960001ull >> 32; return true;
}
bool read(const V& v, Num& n) {
    if (v.t == INT || v.t == BOOL) { int64_t i = v.t == INT ? v.i : v.b; n.neg = i < 0; n.c = i < 0 ? 0 - (uint64_t)i : (uint64_t)i; n.e = 0; n.digits = count(n.c); return true; }
    if (!decimal(v)) return false;
    const V *s, *c, *e; if (!parts(v, s, c, e)) return false;
    auto& t = c->as<StrObj>()->s; if (t.empty() || t.size() > 38) return false;
    U x = 0; size_t i = 0; const char* b = t.data(); const size_t z = t.size();
    while (i < z) {                                // 16 digits at a time
        uint64_t part = 0, w; size_t k = 0; for (; k < 16 && i + 8 <= z && eight(b + i, w); k += 8, i += 8) part = part * 100000000 + w;
        for (; k < 16 && i < z; ++k, ++i) { unsigned d = (unsigned char)b[i] - '0'; if (d > 9) return false; part = part * 10 + d; } x = i == k ? (U)part : x * ten((int)k) + part;
    }
    n = {s->i != 0, x, e->i, (int)t.size()}; return true;
}
enum Mode { EVEN, UP5, DOWN5, DOWN, UP, CEILING, FLOOR, UP05 };
bool mode_of(const V& v, Mode& m) {
    if (!v.is(K_STR)) return false; static V last; static Mode known; if (last.set() && last.o == v.o) { m = known; return true; } static const char* names[] = {"ROUND_HALF_EVEN", "ROUND_HALF_UP", "ROUND_HALF_DOWN", "ROUND_DOWN", "ROUND_UP", "ROUND_CEILING", "ROUND_FLOOR", "ROUND_05UP"};
    auto& s = v.as<StrObj>()->s; for (int i = 0; i < 8; ++i) if (s == names[i]) { m = known = (Mode)i; last = v; return true; } return false;
}
struct Context {
    const V& o; int64_t prec, emin, emax; Mode mode; bool ok = false;
    explicit Context(const V& c) : o(c) {
        if (!c.is(K_INST)) return; V *p = field(c, N().prec), *lo = field(c, N().emin, 2), *hi = field(c, N().emax, 3), *cl = field(c, N().clamp, 5), *r = field(c, N().rounding, 1);
        if (!p || !lo || !hi || !cl || !r || p->t != INT || lo->t != INT || hi->t != INT || cl->t != INT || cl->i) return;
        prec = p->i; emin = lo->i; emax = hi->i; ok = mode_of(*r, mode);
    }
    // Sets the flags; false: a trap or an ignored flag needs the Python version.
    bool raise_flags(bool inexact) const {
        V *f = field(o, N().flags), *t = field(o, N().traps), *g = field(o, N().ignored); if (!f || !t || !g || !f->is(K_DICT) || !t->is(K_DICT) || truth(*g)) return false;
        auto trapped = [&](V* s) { V* x = t->as<DictObj>()->get(*s); return !x || truth(*x); }; if (trapped(sig_rounded) || (inexact && trapped(sig_inexact))) return false;
        auto put = [&](V* s) { V* x = f->as<DictObj>()->get(*s); if (!x || x->t != BOOL || !x->b) f->as<DictObj>()->put(*s, V::Bool(true)); }; put(sig_rounded); if (inexact) put(sig_inexact); return true;
    }
};
// Drops the last n digits; more: something nonzero follows them. Returns whether digits other than 0 were lost.
bool cut(U& c, int64_t n, bool neg, Mode m, bool more = false) {
    U q, r, half; if (n > 38) { q = 0; r = c; half = ~(U)0; } else { U d = ten((int)n); q = c / d; r = c - q * d; half = d >> 1; }
    bool lost = r || more, up = false; int cmp = n == 0 ? -1 : r > half ? 1 : r < half ? -1 : more ? 1 : 0;
    if (lost) switch (m) {
        case EVEN: up = cmp > 0 || (cmp == 0 && (q & 1)); break; case UP5: up = cmp >= 0; break; case DOWN5: up = cmp > 0; break; case DOWN: break; case UP: up = true; break;
        case CEILING: up = !neg; break; case FLOOR: up = neg; break; case UP05: up = q % 5 == 0; break;
    }
    c = q + up; return lost;
}
V make(bool neg, U c, int64_t e) {
    auto i = new InstObj; V r(i); i->cls = *cls_decimal; auto& n = N(); i->attrs.start({n.sign, n.coef, n.exp, n.special}, {V::Int(neg), str(text(c)), V::Int(e), V::Bool(false)}); return r;
}
bool fix(const Context& x, bool neg, U& c, int64_t& e) {      // Decimal._fix; false: not handled
    int64_t tiny = x.emin - x.prec + 1, top = x.emax - x.prec + 1; if (!c) return e >= tiny && e <= x.emax;
    int n = count(c); if (c >= ten(38)) return false; int64_t low = n + e - x.prec; if (low > top || low < tiny) return false;
    if (e < low) { bool lost = cut(c, low - e, neg, x.mode); e = low; if (x.prec <= 38 && c == ten((int)x.prec)) { c /= 10; ++e; } if (e > top || !x.raise_flags(lost)) return false; }
    return true;
}
V finish(const Context& x, bool neg, U c, int64_t e) { return fix(x, neg, c, e) ? make(neg, c, e) : V::Nil(); }
bool lift(Num& n, int64_t e) {                     // the same value with a smaller exponent
    int64_t d = n.e - e; if (!d) return true; if (!n.c) { n.e = e; return true; } if (d > 38 - n.digits) return false; n.c *= ten((int)d); n.digits += (int)d; n.e = e; return true;
}
V add(const Context& x, Num p, Num q) {
    int64_t e = std::min(p.e, q.e); if (!lift(p, e) || !lift(q, e) || p.digits > 37 || q.digits > 37) return V::Nil(); bool floor = x.mode == FLOOR && p.neg != q.neg;
    if (!p.c && !q.c) return finish(x, floor || (p.neg && q.neg), 0, e); if (p.neg == q.neg) return finish(x, p.neg, p.c + q.c, e);
    if (p.c == q.c) return finish(x, floor, 0, e); return p.c > q.c ? finish(x, p.neg, p.c - q.c, e) : finish(x, q.neg, q.c - p.c, e);
}
V divide(const Context& x, const Num& p, const Num& q) {
    if (!q.c) return V::Nil(); bool neg = p.neg != q.neg; int64_t ideal = p.e - q.e; if (!p.c) return finish(x, neg, 0, ideal);
    int64_t shift = q.digits - p.digits + x.prec + 1; if (p.digits + std::max<int64_t>(shift, 0) > 38 || q.digits - std::min<int64_t>(shift, 0) > 38) return V::Nil();
    int64_t e = ideal - shift; U n = p.c, d = q.c; if (shift >= 0) n *= ten((int)shift); else d *= ten((int)-shift);
    U c = n / d; if (n != c * d) { if (c % 5 == 0) ++c; } else while (e < ideal && c % 10 == 0) { c /= 10; ++e; }
    return finish(x, neg, c, e);
}
int order(const Num& p, const Num& q, bool& ok) {  // -1, 0, 1
    ok = true; if (!p.c || !q.c) return p.c ? (p.neg ? -1 : 1) : q.c ? (q.neg ? 1 : -1) : 0; if (p.neg != q.neg) return p.neg ? -1 : 1;
    int s = p.neg ? -1 : 1; int64_t x = p.e + p.digits, y = q.e + q.digits; if (x != y) return x > y ? s : -s;
    Num a = p, b = q; int64_t e = std::min(a.e, b.e); if (!lift(a, e) || !lift(b, e)) { ok = false; return 0; } return a.c == b.c ? 0 : a.c > b.c ? s : -s;
}

V context_of(const V& given) {                     // the one passed, or that of the thread
    if (given.set() && !given.none()) return given; static V get = getattr(context_var->as<InstObj>()->cls, N().get); V c = callv(get, *context_var, V::Nil()); return c.none() ? callv(*get_context) : c;
}
// What reading the text of a number needs, whatever its length.
struct Digits { bool neg; const std::string* c; int64_t e; };
bool read(const V& v, Digits& d) {
    const V *s, *c, *e; if (!decimal(v) || !parts(v, s, c, e)) return false;
    d = {s->i != 0, &c->as<StrObj>()->s, e->i}; return true;
}
bool scientific(const Digits& d, std::string& o) {  // Decimal.__str__
    const std::string& c = *d.c; int64_t n = (int64_t)c.size(), left = d.e + n, dot = d.e <= 0 && left > -6 ? left : 1; o = d.neg ? "-" : "";
    if (dot <= 0) { o += "0."; o.append((size_t)-dot, '0'); o += c; } else if (dot >= n) { o += c; o.append((size_t)(dot - n), '0'); } else { o.append(c, 0, (size_t)dot); o += '.'; o.append(c, (size_t)dot, std::string::npos); }
    if (left != dot) { V x = context_of(V()); V* k = x.is(K_INST) ? field(x, N().capitals) : nullptr; if (!k || k->t != INT) return false; o += k->i ? 'E' : 'e'; if (left > dot) o += '+'; o += std::to_string(left - dot); }
    return true;
}
V fill(const V& cls, bool neg, std::string c, int64_t e) {
    auto i = new InstObj; V r(i); i->cls = cls; auto& n = N(); i->attrs.start({n.sign, n.coef, n.exp, n.special}, {V::Int(neg), str(std::move(c)), V::Int(e), V::Bool(false)}); return r;
}
// Decimal(value) for a class that is Decimal or derives from it; unset: not handled.
V create(const V& cls, const V& v, const V& given) {
    if (v.is(K_STR)) {
        auto& s = v.as<StrObj>()->s; size_t i = 0; bool neg = false, dot = false, any = false; if (i < s.size() && (s[i] == '-' || s[i] == '+')) neg = s[i++] == '-';
        std::string c; int64_t frac = 0, e = 0;
        for (; i < s.size(); ++i) { char ch = s[i]; if (ch == '.' && !dot) { dot = true; continue; } if (ch < '0' || ch > '9') break; any = true; frac += dot; if (ch != '0' || !c.empty()) c += ch; }
        if (!any) return V();
        if (i < s.size()) {
            if ((s[i] | 32) != 'e') return V(); bool minus = false; if (++i < s.size() && (s[i] == '-' || s[i] == '+')) minus = s[i++] == '-'; if (i >= s.size() || s.size() - i > 15) return V();
            for (; i < s.size(); ++i) { if (s[i] < '0' || s[i] > '9') return V(); e = e * 10 + (s[i] - '0'); } if (minus) e = -e;
        }
        if (c.empty()) c = "0"; return fill(cls, neg, std::move(c), e - frac);
    }
    if (v.t == INT) return fill(cls, v.i < 0, std::to_string(v.i < 0 ? 0 - (uint64_t)v.i : (uint64_t)v.i), 0);
    if (v.is(K_INST) && v.as<InstObj>()->cls.o == cls_decimal->o) { if (cls.o == cls_decimal->o) return v; Digits d; if (read(v, d)) return fill(cls, d.neg, *d.c, d.e); return V(); }
    if (v.t == FLOAT && std::isfinite(v.f)) {
        V x = context_of(given); if (!x.is(K_INST)) return V(); V *f = field(x, N().flags), *t = field(x, N().traps), *g = field(x, N().ignored); if (!f || !t || !g || !f->is(K_DICT) || !t->is(K_DICT) || truth(*g)) return V();
        V* on = t->as<DictObj>()->get(*sig_float); if (!on || truth(*on)) return V(); f->as<DictObj>()->put(*sig_float, V::Bool(true));
        double a = std::fabs(v.f); int k = 0; if (a) { std::frexp(a, &k); k = 53 - k; uint64_t m = (uint64_t)std::ldexp(a, std::min(k, 1074)); k = std::min(k, 1074); while (k > 0 && !(m & 1)) { m >>= 1; --k; } if (k < 0) k = 0; }
        char b[1500]; auto r = std::to_chars(b, b + sizeof b, a, std::chars_format::fixed, k); if (r.ec != std::errc()) return V(); std::string c; for (char* p = b; p < r.ptr; ++p) if (*p != '.' && (*p != '0' || !c.empty())) c += *p;
        if (c.empty()) c = "0"; return fill(cls, std::signbit(v.f), std::move(c), -k);
    }
    return V();
}
V arith(int op, const V& a, const V& b, const V& ctx) {
    Num p, q; Context x(ctx); if (!x.ok || !read(a, p) || !read(b, q)) return V::Nil();
    switch (op) {
        case 0: return add(x, p, q); case 1: q.neg = !q.neg; return add(x, p, q); case 3: return divide(x, p, q);
        case 2: if (p.c && q.c && p.digits + q.digits > 38) return V::Nil(); return finish(x, p.neg != q.neg, p.c * q.c, p.e + q.e);
    }
    if (!q.c) return V::Nil(); int64_t e = std::min(p.e, q.e); bool neg = p.neg; if (!lift(p, e) || !lift(q, e)) return V::Nil();       // 4 //, 5 %
    U n = p.c / q.c; if (x.prec < 38 && n >= ten((int)x.prec)) return V::Nil(); return op == 4 ? make(neg != q.neg, n, 0) : finish(x, neg, p.c % q.c, e);
}
V unary(int op, const V& a, const V& ctx) {        // 0 +a, 1 -a, 2 abs(a)
    Num p; Context x(ctx); if (!x.ok || !read(a, p)) return V::Nil(); bool neg = op == 0 ? p.neg : op == 1 ? !p.neg : false;
    if (!p.c && x.mode != FLOOR) neg = false; return op != 2 && !p.c && x.mode == FLOOR ? V::Nil() : finish(x, neg, p.c, p.e);
}
V quantize(Num p, int64_t e, Mode mode, const Context& x) {
    if (e < x.emin - x.prec + 1 || e > x.emax) return V::Nil(); if (!p.c) return finish(x, p.neg, 0, e);
    int64_t adjusted = p.e + p.digits - 1; if (adjusted > x.emax || adjusted < x.emin || adjusted - e + 1 > x.prec) return V::Nil();
    if (e <= p.e) { if (!lift(p, e)) return V::Nil(); return finish(x, p.neg, p.c, p.e); }
    bool lost = cut(p.c, e - p.e, p.neg, mode); int n = count(p.c); if (n > x.prec || (p.c && (e + n - 1 > x.emax || e + n - 1 < x.emin)) || e > x.emax - x.prec + 1 || !x.raise_flags(lost)) return V::Nil();
    return make(p.neg, p.c, e);
}
V fixed(const Digits& d, const std::string& s) {   // "f", ".2f", ",.2f", ""
    std::string o; if (s.empty()) return scientific(d, o) ? str(o) : V::Nil();
    size_t i = 0; bool comma = s[0] == ','; i += comma; if (i >= s.size() || s.back() != 'f') return V::Nil(); bool point = s[i] == '.'; if (point ? i + 2 >= s.size() : i + 1 != s.size()) return V::Nil();
    int64_t places = d.e < 0 ? -d.e : 0; std::string t = *d.c; bool neg = d.neg;
    if (point) { places = 0; for (++i; i + 1 < s.size(); ++i) { if (s[i] < '0' || s[i] > '9' || places > 38) return V::Nil(); places = places * 10 + (s[i] - '0'); } }
    if (d.e < -places) {
        if (t.size() > 38) return V::Nil(); Mode mode; V x = context_of(V()); V* m = x.is(K_INST) ? field(x, N().rounding) : nullptr; if (!m || !mode_of(*m, mode)) return V::Nil();
        U c = 0; for (char ch : t) { if (ch < '0' || ch > '9') return V::Nil(); c = c * 10 + (unsigned)(ch - '0'); } cut(c, -places - d.e, neg, mode); t = text(c);
    } else if (t != "0") { if (d.e + places > 4000) return V::Nil(); t.append((size_t)(d.e + places), '0'); }
    if ((int64_t)t.size() <= places) { if (places > 4000) return V::Nil(); t.insert(0, (size_t)places + 1 - t.size(), '0'); } size_t whole = t.size() - (size_t)places; if (neg) o = "-";
    if (comma) for (size_t k = 0; k < whole; ++k) { if (k && (whole - k) % 3 == 0) o += ','; o += t[k]; } else o.append(t, 0, whole); if (places) { o += '.'; o.append(t, whole, std::string::npos); } return str(o);
}
V hashed(const V& a) {
    const uint64_t P = (1ULL << 61) - 1; Num p; if (!read(a, p)) return V::Nil(); uint64_t b = p.e >= 0 ? 10 : 2075258708292324556ULL, r = 1; uint64_t k = p.e >= 0 ? p.e : -p.e;
    for (; k; k >>= 1) { if (k & 1) r = (uint64_t)((U)r * b % P); b = (uint64_t)((U)b * b % P); } int64_t h = (int64_t)((U)(uint64_t)(p.c % P) * r % P); if (p.neg) h = -h; return V::Int(h == -1 ? -2 : h);
}
// Context(...): self is a new instance of Context itself.
bool context_init(const Args& a) {
    if (!default_context || !a.n || a.n > 9 || !a[0].is(K_INST)) return false; auto self = a[0].as<InstObj>(); if (self->cls.o != cls_context->o || self->attrs.p) return false;
    static const int ids[] = {N().prec, N().rounding, N().emin, N().emax, N().capitals, N().clamp, N().flags, N().traps, N().ignored}; V v[9]; for (int i = 1; i < a.n; ++i) v[i - 1] = a[i];
    if (a.kw) for (auto& p : a.kw->v) { int k = 0; while (k < 9 && ids[k] != p.first) ++k; if (k == 9 || v[k].set()) return false; v[k] = p.second; }
    auto dc = default_context->as<InstObj>(); if (dc->attrs.has_dict()) return false; for (int i = 0; i < 6; ++i) if (!v[i].set() || v[i].none()) { V* x = field(*default_context, ids[i]); if (!x) return false; v[i] = *x; }
    Mode m; for (int i : {0, 2, 3, 4, 5}) if (v[i].t != INT) return false; if (!mode_of(v[1], m) || v[0].i < 1 || v[2].i > 0 || v[3].i < 0 || (v[4].i | v[5].i) & ~1LL) return false;
    auto copy = [](const V& d) { auto n = new DictObj; V r(n); auto o = d.as<DictObj>(); n->es = o->es; n->idx = o->idx; n->live = o->live; n->fill = o->fill; n->head = o->head; return r; };
    for (int i : {6, 7}) if (!v[i].set() || v[i].none()) { V* x = i == 6 ? no_flags : field(*default_context, N().traps); if (!x || !x->is(K_DICT)) return false; v[i] = copy(*x); }
        else { if (!v[i].is(K_DICT)) return false; auto d = v[i].as<DictObj>(); if (d->live != no_flags->as<DictObj>()->live) return false; for (auto& e : no_flags->as<DictObj>()->es) if (!d->get(e.k)) return false; }
    if (!v[8].set() || v[8].none()) v[8] = list({}); auto& at = self->attrs; at.reserve(9); for (int i : {0, 1, 2, 3, 4, 5, 8, 7, 6}) at.add(ids[i], v[i]); return true;
}
// Methods in the place of those of a class. `old` keeps the Python versions.
enum Slot { M_NEW, M_INIT, M_STR, M_REPR, M_FORMAT, M_BOOL_, M_INT_, M_TRUNC, M_FLOAT_, M_HASH, M_ROUND, M_QUANTIZE, M_SCALEB, M_INTEGRAL, M_INTEGRAL2, M_NEG, M_POS, M_ABS, M_EQ, M_LT, M_LE, M_GT, M_GE, M_TUPLE, M_OPS, M_SLOTS = M_OPS + 24 };
V* old[M_SLOTS];
V rest(int slot, const Args& a) { V f = *old[slot]; return call(f, a); }
void hook(const V& cls, int slot, const char* name, NF f) {
    auto& at = cls.as<ClassObj>()->attrs; int id = intern(name); V* p = at.get(id); if (!p) return; bool st = p->is(K_STATICM); old[slot] = new V(st ? p->as<WrapObj>()->fn : *p);
    auto n = new NativeObj(name, f); V m(n); n->meth = !st; *p = st ? V(new WrapObj(K_STATICM, m)) : m; ++class_ver;
}
template <int S, int OP, bool SWAP> V operation(const Args& a) {
    if (a.n >= 2 && a.n <= 3 && decimal(a[0])) { V x = context_of(a.opt(2, "context")), r = SWAP ? arith(OP, a[1], a[0], x) : arith(OP, a[0], a[1], x); if (!r.none()) return r; } return rest(S, a);
}
template <int S, int OP> V sign(const Args& a) { if (a.n && decimal(a[0]) && (a.n == 1 && !(OP == 2 && a.kw))) { V r = unary(OP, a[0], context_of(a.kwget("context"))); if (!r.none()) return r; } return rest(S, a); }
template <int S> V relation(const Args& a) {
    Num p, q; bool ok; if (a.n == 2 && !a.kw && decimal(a[0]) && read(a[0], p) && read(a[1], q)) { int r = order(p, q, ok); if (ok) return V::Bool(S == M_EQ ? r == 0 : S == M_LT ? r < 0 : S == M_LE ? r <= 0 : S == M_GT ? r > 0 : r >= 0); } return rest(S, a);
}
template <int S> V to_int(const Args& a) {
    Num p; if (a.n == 1 && !a.kw && decimal(a[0]) && read(a[0], p)) { if (p.e < 0) cut(p.c, -p.e, p.neg, DOWN); else if (!lift(p, 0)) return rest(S, a); if (p.c <= (U)INT64_MAX) return V::Int(p.neg ? -(int64_t)p.c : (int64_t)p.c); } return rest(S, a);
}
template <int S> V integral(const Args& a) {
    if (!a.n || a.n > 3 || !decimal(a[0])) return rest(S, a); V r = a.opt(1, "rounding"), c = a.opt(2, "context"); Num p; Mode m; if (!read(a[0], p)) return rest(S, a);
    if (!r.set() || r.none()) { V x = context_of(c); V* k = x.is(K_INST) ? field(x, N().rounding) : nullptr; if (!k) return rest(S, a); r = *k; } if (!mode_of(r, m)) return rest(S, a);
    if (p.e < 0) { cut(p.c, -p.e, p.neg, m); p.e = 0; } return make(p.neg, p.c, p.e);
}
template <int S, int OP> void pair(const V& d, const char* plain, const char* swapped) { hook(d, S, plain, operation<S, OP, false>); hook(d, S + 1, swapped, operation<S + 1, OP, true>); }
}
V mod_dec() {
    V m = new_module("_dec", {});
    def(m, "setup", FN {                           // (Decimal, Context, DefaultContext, context variable, getcontext, signals..., Inexact, Rounded, FloatOperation, signals, DecimalTuple)
        int k = 0; for (V** p : {&cls_decimal, &cls_context, &default_context, &context_var, &get_context, &sig_inexact, &sig_rounded, &sig_float}) *p = new V(a[k++]);
        no_flags = new V(dict()); for (auto& s : to_vec(a[k])) no_flags->as<DictObj>()->put(s, V::Int(0)); cls_tuple = new V(a[k + 1]); const V &d = *cls_decimal, &c = *cls_context;
        hook(d, M_NEW, "__new__", FN {
            if (a.n && a.n <= 3 && a[0].is(K_CLASS)) { V v = a.opt(1, "value"); if (a[0].as<ClassObj>()->native == K_NONOBJ && v.set()) { V r = create(a[0], v, a.opt(2, "context")); if (r.set()) return r; } } return rest(M_NEW, a); });
        hook(c, M_INIT, "__init__", FN { return context_init(a) ? V::Nil() : rest(M_INIT, a); });
        hook(d, M_STR, "__str__", FN { Digits x; std::string o; if (a.n == 1 && !a.kw && read(a[0], x) && scientific(x, o)) return str(o); return rest(M_STR, a); });
        hook(d, M_REPR, "__repr__", FN { Digits x; std::string o; if (a.n == 1 && a[0].is(K_INST) && a[0].as<InstObj>()->cls.o == cls_decimal->o && read(a[0], x) && scientific(x, o)) return str("Decimal('" + o + "')"); return rest(M_REPR, a); });
        hook(d, M_FORMAT, "__format__", FN { Digits x; if (a.n == 2 && !a.kw && a[1].is(K_STR) && a[0].is(K_INST) && a[0].as<InstObj>()->cls.o == cls_decimal->o && read(a[0], x)) { V r = fixed(x, a[1].as<StrObj>()->s); if (!r.none()) return r; } return rest(M_FORMAT, a); });
        hook(d, M_BOOL_, "__bool__", FN { Digits x; if (a.n == 1 && read(a[0], x)) return V::Bool(*x.c != "0"); return rest(M_BOOL_, a); });
        hook(d, M_FLOAT_, "__float__", FN { Digits x; if (a.n == 1 && read(a[0], x) && x.e > -100000 && x.e < 100000) { std::string t = *x.c + "e" + std::to_string(x.e); double f; auto r = std::from_chars(t.data(), t.data() + t.size(), f); if (r.ec == std::errc() && r.ptr == t.data() + t.size()) return V::Flt(x.neg ? -f : f); } return rest(M_FLOAT_, a); });
        hook(d, M_INT_, "__int__", to_int<M_INT_>); hook(d, M_TRUNC, "__trunc__", to_int<M_TRUNC>);
        hook(d, M_HASH, "__hash__", FN { if (a.n == 1 && decimal(a[0])) { V r = hashed(a[0]); if (!r.none()) return r; } return rest(M_HASH, a); });
        hook(d, M_ROUND, "__round__", FN {
            Num p; if (!a.n || a.n > 2 || a.kw || !decimal(a[0]) || !read(a[0], p)) return rest(M_ROUND, a);
            if (a.n == 1) { if (p.e < 0) cut(p.c, -p.e, p.neg, EVEN); else if (!lift(p, 0)) return rest(M_ROUND, a); if (p.c <= (U)INT64_MAX) return V::Int(p.neg ? -(int64_t)p.c : (int64_t)p.c); return rest(M_ROUND, a); }
            if (a[1].t == INT && a[1].i < FAR_EXP && a[1].i > -FAR_EXP) { V c = context_of(V()); Context x(c); if (x.ok) { V r = quantize(p, -a[1].i, x.mode, x); if (!r.none()) return r; } } return rest(M_ROUND, a); });
        hook(d, M_QUANTIZE, "quantize", FN {
            if (a.n < 1 || a.n > 4 || !decimal(a[0])) return rest(M_QUANTIZE, a); V e = a.opt(1, "exp"), r = a.opt(2, "rounding"), c = context_of(a.opt(3, "context")); Num p, q; Context x(c); Mode mode = x.mode;
            if (!e.set() || !x.ok || (r.set() && !r.none() && !mode_of(r, mode)) || !read(a[0], p) || !read(e, q)) return rest(M_QUANTIZE, a); V o = quantize(p, q.e, mode, x); return o.none() ? rest(M_QUANTIZE, a) : o; });
        hook(d, M_SCALEB, "scaleb", FN {
            if (a.n < 1 || a.n > 3 || !decimal(a[0])) return rest(M_SCALEB, a); V b = a.opt(1, "other"), c = context_of(a.opt(2, "context")); Num p, q; Context x(c); if (!b.set() || !x.ok || x.emax > FAR_EXP / 4 || x.prec > FAR_EXP / 4 || !read(a[0], p) || !read(b, q) || q.e || q.c > (U)(2 * (x.emax + x.prec))) return rest(M_SCALEB, a);
            V o = finish(x, p.neg, p.c, p.e + (q.neg ? -(int64_t)q.c : (int64_t)q.c)); return o.none() ? rest(M_SCALEB, a) : o; });
        hook(d, M_INTEGRAL, "to_integral_value", integral<M_INTEGRAL>); hook(d, M_INTEGRAL2, "to_integral", integral<M_INTEGRAL2>);
        hook(d, M_TUPLE, "as_tuple", FN {
            const V *s, *c, *e; if (a.n != 1 || (a.kw && !a.kw->v.empty()) || !decimal(a[0]) || !parts(a[0], s, c, e)) return rest(M_TUPLE, a); auto& t = c->as<StrObj>()->s; auto digits = TupleObj::make(t.size()); V keep(digits);
            for (size_t i = 0; i < t.size(); ++i) { unsigned x = (unsigned char)t[i] - '0'; if (x > 9) return rest(M_TUPLE, a); digits->v[i] = V::Int(x); }
            auto o = new InstObj; V r(o); o->cls = *cls_tuple; o->payload = tuple({*s, keep, *e}); return r; });
        hook(d, M_NEG, "__neg__", sign<M_NEG, 1>); hook(d, M_POS, "__pos__", sign<M_POS, 0>); hook(d, M_ABS, "__abs__", sign<M_ABS, 2>);
        hook(d, M_EQ, "__eq__", relation<M_EQ>); hook(d, M_LT, "__lt__", relation<M_LT>); hook(d, M_LE, "__le__", relation<M_LE>); hook(d, M_GT, "__gt__", relation<M_GT>); hook(d, M_GE, "__ge__", relation<M_GE>);
        pair<M_OPS, 0>(d, "__add__", "__radd__"); pair<M_OPS + 2, 1>(d, "__sub__", "__rsub__"); pair<M_OPS + 4, 2>(d, "__mul__", "__rmul__"); pair<M_OPS + 6, 3>(d, "__truediv__", "__rtruediv__"); pair<M_OPS + 8, 4>(d, "__floordiv__", "__rfloordiv__"); pair<M_OPS + 10, 5>(d, "__mod__", "__rmod__");
        return V::Nil(); });
    // (number, places): floatformat of Django up to number_format(), for ints and floats: with a "." and |places| digits rounded half up, or whole when it is and places is not above 0. None: let the Python version decide.
    def(m, "half_up", FN {
        if (a[1].t != INT || a[1].i > 20 || a[1].i < -20 || !cls_decimal) return V::Nil(); const int places = (int)std::abs(a[1].i); bool neg; U c = 0; int e = 0;
        if (a[0].t == INT) { neg = a[0].i < 0; c = neg ? 0 - (uint64_t)a[0].i : (uint64_t)a[0].i; if (c >= ten(16)) return V::Nil(); }
        else if (a[0].t == FLOAT) {
            const double x = std::fabs(a[0].f); neg = std::signbit(a[0].f); if (!(x < 1e16) || (x && x < 1e-20)) return V::Nil(); char b[40]; auto r = std::to_chars(b, b + 40, x, std::chars_format::scientific); bool dot = false; char* p = b;
            for (; p < r.ptr && *p != 'e'; ++p) if (*p == '.') dot = true; else { c = c * 10 + (unsigned)(*p - '0'); e -= dot; } int k = 0; std::from_chars(p + (p[1] == '+' ? 2 : 1), r.ptr, k); e += k; while (e < 0 && c % 10 == 0 && c) { c /= 10; ++e; } if (!c) e = 0;
        } else return V::Nil();
        for (const V& given : {context_of(V()), *default_context}) {      // one that rounds more, or that stops when digits are lost
            Context x(given); if (!x.ok || x.prec < 28 || x.emin > -1000 || x.emax < 1000) return V::Nil(); V* t = field(given, N().traps); if (!t || !t->is(K_DICT)) return V::Nil();
            for (V* s : {sig_inexact, sig_rounded}) { V* on = t->as<DictObj>()->get(*s); if (!on || truth(*on)) return V::Nil(); }
        }
        const bool whole = e >= 0; if (whole) { c *= ten(e); e = 0; if (a[1].i <= 0) return str((neg && c ? "-" : "") + text(c)); }
        if (-e > places) cut(c, -e - places, neg, UP5); else c *= ten(places + e);
        std::string t = text(c); if ((int)t.size() <= places) t.insert(0, (size_t)(places + 1) - t.size(), '0'); t.insert(t.size() - (size_t)places, 1, '.'); return str(neg && c ? "-" + t : t); });
    return m;
}
}
