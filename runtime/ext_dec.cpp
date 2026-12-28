// _dec: the common cases of decimal.Decimal. Everything here may answer None: then the Python version decides.
// Handled: finite numbers whose exact result has at most 38 digits, no clamping, no subnormals, no overflow.
#include "viper_ext.hpp"
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
typedef unsigned __int128 U;
const int64_t FAR = 1000000000000000000;           // exponents beyond this are left to the Python version
struct Num { bool neg; U c; int64_t e; int digits; };
struct Names { int sign = intern("_sign"), coef = intern("_int"), exp = intern("_exp"), special = intern("_is_special"), prec = intern("prec"), emin = intern("Emin"), emax = intern("Emax"), clamp = intern("clamp"), rounding = intern("rounding"), flags = intern("flags"), traps = intern("traps"), ignored = intern("_ignored_flags"); };
const Names& N() { static Names n; return n; }
V *cls_decimal, *sig_inexact, *sig_rounded;        // never freed: other objects may outlive them at exit
U ten(int n) { static const auto t = [] { std::array<U, 39> t; t[0] = 1; for (int i = 1; i < 39; ++i) t[i] = t[i - 1] * 10; return t; }(); return t[n]; }
int count(U c) { int n = 1; while (n < 38 && c >= ten(n)) ++n; return n; }                         // 0 has one digit
std::string text(U c) { char b[40]; int i = 40; do { b[--i] = (char)('0' + (int)(c % 10)); c /= 10; } while (c); return std::string(b + i, 40 - i); }
V* field(const V& o, int id) { return o.as<InstObj>()->attrs.get(id); }
bool read(const V& v, Num& n) {
    if (v.t == INT || v.t == BOOL) { int64_t i = v.t == INT ? v.i : v.b; n.neg = i < 0; n.c = i < 0 ? 0 - (uint64_t)i : (uint64_t)i; n.e = 0; n.digits = count(n.c); return true; }
    if (!v.is(K_INST) || !(v.as<InstObj>()->c() == cls_decimal->as<ClassObj>() || v.as<InstObj>()->c()->subof(cls_decimal->as<ClassObj>()))) return false;
    V *sp = field(v, N().special), *s = field(v, N().sign), *c = field(v, N().coef), *e = field(v, N().exp);
    if (!sp || !s || !c || !e || sp->t != BOOL || sp->b || s->t != INT || e->t != INT || !c->is(K_STR) || e->i > FAR || e->i < -FAR) return false;
    auto& t = c->as<StrObj>()->s; if (t.empty() || t.size() > 38) return false;
    U x = 0; for (char ch : t) { if (ch < '0' || ch > '9') return false; x = x * 10 + (unsigned)(ch - '0'); }
    n = {s->i != 0, x, e->i, (int)t.size()}; return true;
}
enum Mode { EVEN, UP5, DOWN5, DOWN, UP, CEILING, FLOOR, UP05 };
bool mode_of(const V& v, Mode& m) {
    if (!v.is(K_STR)) return false; static const char* names[] = {"ROUND_HALF_EVEN", "ROUND_HALF_UP", "ROUND_HALF_DOWN", "ROUND_DOWN", "ROUND_UP", "ROUND_CEILING", "ROUND_FLOOR", "ROUND_05UP"};
    auto& s = v.as<StrObj>()->s; for (int i = 0; i < 8; ++i) if (s == names[i]) { m = (Mode)i; return true; } return false;
}
struct Context {
    const V& o; int64_t prec, emin, emax; Mode mode; bool ok = false;
    explicit Context(const V& c) : o(c) {
        if (!c.is(K_INST)) return; V *p = field(c, N().prec), *lo = field(c, N().emin), *hi = field(c, N().emax), *cl = field(c, N().clamp), *r = field(c, N().rounding);
        if (!p || !lo || !hi || !cl || !r || p->t != INT || lo->t != INT || hi->t != INT || cl->t != INT || cl->i) return;
        prec = p->i; emin = lo->i; emax = hi->i; ok = mode_of(*r, mode);
    }
    // Sets the flags; false: a trap or an ignored flag needs the Python version.
    bool raise_flags(bool inexact) const {
        V *f = field(o, N().flags), *t = field(o, N().traps), *g = field(o, N().ignored); if (!f || !t || !g || !f->is(K_DICT) || !t->is(K_DICT) || truth(*g)) return false;
        auto trapped = [&](V* s) { V* x = t->as<DictObj>()->get(*s); return !x || truth(*x); }; if (trapped(sig_rounded) || (inexact && trapped(sig_inexact))) return false;
        f->as<DictObj>()->put(*sig_rounded, V::Bool(true)); if (inexact) f->as<DictObj>()->put(*sig_inexact, V::Bool(true)); return true;
    }
};
// Drops the last n digits; more: something nonzero follows them. Returns whether digits other than 0 were lost.
bool cut(U& c, int64_t n, bool neg, Mode m, bool more = false) {
    U q, r, half; if (n > 38) { q = 0; r = c; half = ~(U)0; } else if (n == 38) { q = c / ten(38); r = c % ten(38); half = ten(38) / 2; } else { q = c / ten((int)n); r = c % ten((int)n); half = ten((int)n) / 2; }
    bool lost = r || more, up = false; int cmp = n == 0 ? -1 : r > half ? 1 : r < half ? -1 : more ? 1 : 0;
    if (lost) switch (m) {
        case EVEN: up = cmp > 0 || (cmp == 0 && (q & 1)); break; case UP5: up = cmp >= 0; break; case DOWN5: up = cmp > 0; break; case DOWN: break; case UP: up = true; break;
        case CEILING: up = !neg; break; case FLOOR: up = neg; break; case UP05: up = q % 5 == 0; break;
    }
    c = q + up; return lost;
}
V make(bool neg, U c, int64_t e) {
    auto i = new InstObj; V r(i); i->cls = *cls_decimal; auto& v = i->attrs.v; v.reserve(4); static const V plain = V::Bool(false);
    v.emplace_back(N().sign, V::Int(neg)); v.emplace_back(N().coef, str(text(c))); v.emplace_back(N().exp, V::Int(e)); v.emplace_back(N().special, plain); return r;
}
V finish(const Context& x, bool neg, U c, int64_t e) {  // Decimal._fix
    int64_t tiny = x.emin - x.prec + 1, top = x.emax - x.prec + 1; if (!c) return e < tiny || e > x.emax ? V::Nil() : make(neg, c, e);
    int n = count(c); if (c >= ten(38)) return V::Nil(); int64_t low = n + e - x.prec; if (low > top || low < tiny) return V::Nil();
    if (e < low) { bool lost = cut(c, low - e, neg, x.mode); e = low; if (x.prec <= 38 && c == ten((int)x.prec)) { c /= 10; ++e; } if (e > top || !x.raise_flags(lost)) return V::Nil(); }
    return make(neg, c, e);
}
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
    U c = n / d; if (n % d) { if (c % 5 == 0) ++c; } else while (e < ideal && c % 10 == 0) { c /= 10; ++e; }
    return finish(x, neg, c, e);
}
int order(const Num& p, const Num& q, bool& ok) {  // -1, 0, 1
    ok = true; if (!p.c || !q.c) return p.c ? (p.neg ? -1 : 1) : q.c ? (q.neg ? 1 : -1) : 0; if (p.neg != q.neg) return p.neg ? -1 : 1;
    int s = p.neg ? -1 : 1; int64_t x = p.e + p.digits, y = q.e + q.digits; if (x != y) return x > y ? s : -s;
    Num a = p, b = q; int64_t e = std::min(a.e, b.e); if (!lift(a, e) || !lift(b, e)) { ok = false; return 0; } return a.c == b.c ? 0 : a.c > b.c ? s : -s;
}
}
V mod_dec() {
    V m = new_module("_dec", {});
    def(m, "setup", FN { cls_decimal = new V(a[0]); sig_inexact = new V(a[1]); sig_rounded = new V(a[2]); return V::Nil(); });
    def(m, "arith", FN {                           // (operator, a, b, context)
        Num p, q; Context x(a[3]); if (!x.ok || !read(a[1], p) || !read(a[2], q)) return V::Nil();
        switch (a[0].i) {
            case 0: return add(x, p, q); case 1: q.neg = !q.neg; return add(x, p, q); case 3: return divide(x, p, q);
            default: if (p.c && q.c && p.digits + q.digits > 38) return V::Nil(); return finish(x, p.neg != q.neg, p.c * q.c, p.e + q.e);
        } });
    def(m, "unary", FN {                           // (operator, a, context): 0 +a, 1 -a, 2 abs(a)
        Num p; Context x(a[2]); if (!x.ok || !read(a[1], p)) return V::Nil(); bool neg = a[0].i == 0 ? p.neg : a[0].i == 1 ? !p.neg : false;
        if (!p.c && x.mode != FLOOR) neg = false; return a[0].i != 2 && !p.c && x.mode == FLOOR ? V::Nil() : finish(x, neg, p.c, p.e); });
    def(m, "compare", FN { Num p, q; bool ok; if (!read(a[0], p) || !read(a[1], q)) return V::Nil(); int r = order(p, q, ok); return ok ? V::Int(r) : V::Nil(); });
    def(m, "quantize", FN {                        // (a, exp, rounding, context)
        Num p, q; Context x(a[3]); Mode mode; if (!x.ok || !mode_of(a[2], mode) || !read(a[0], p) || !read(a[1], q)) return V::Nil();
        if (q.e < x.emin - x.prec + 1 || q.e > x.emax) return V::Nil(); if (!p.c) return finish(x, p.neg, 0, q.e);
        int64_t adjusted = p.e + p.digits - 1; if (adjusted > x.emax || adjusted < x.emin || adjusted - q.e + 1 > x.prec) return V::Nil();
        if (q.e <= p.e) { if (!lift(p, q.e)) return V::Nil(); return finish(x, p.neg, p.c, p.e); }
        bool lost = cut(p.c, q.e - p.e, p.neg, mode); int n = count(p.c); if (n > x.prec || (p.c && (q.e + n - 1 > x.emax || q.e + n - 1 < x.emin)) || q.e > x.emax - x.prec + 1 || !x.raise_flags(lost)) return V::Nil();
        return make(p.neg, p.c, q.e); });
    def(m, "parse", FN {                           // (new Decimal, text): fills it in, or returns False
        if (!a[0].is(K_INST) || !a[1].is(K_STR)) return V::Bool(false); auto& s = a[1].as<StrObj>()->s; size_t i = 0; bool neg = false; if (i < s.size() && (s[i] == '-' || s[i] == '+')) neg = s[i++] == '-';
        U c = 0; int n = 0; int64_t frac = 0; bool dot = false, any = false;
        for (; i < s.size(); ++i) { if (s[i] == '.' && !dot) { dot = true; continue; } if (s[i] < '0' || s[i] > '9') return V::Bool(false); any = true; c = c * 10 + (unsigned)(s[i] - '0'); if (c) ++n; if (n > 38) return V::Bool(false); frac += dot; }
        if (!any) return V::Bool(false); auto& t = a[0].as<InstObj>()->attrs; t.put(N().sign, V::Int(neg)); t.put(N().coef, str(text(c))); t.put(N().exp, V::Int(-frac)); t.put(N().special, V::Bool(false)); return V::Bool(true); });
    def(m, "hash", FN {
        const uint64_t P = (1ULL << 61) - 1; Num p; if (!read(a[0], p)) return V::Nil(); uint64_t b = p.e >= 0 ? 10 : 2075258708292324556ULL, r = 1; uint64_t k = p.e >= 0 ? p.e : -p.e;
        for (; k; k >>= 1) { if (k & 1) r = (uint64_t)((U)r * b % P); b = (uint64_t)((U)b * b % P); } int64_t h = (int64_t)((U)(uint64_t)(p.c % P) * r % P); if (p.neg) h = -h; return V::Int(h == -1 ? -2 : h); });
    def(m, "fixed", FN {                           // (a, ".2f" or ",.2f", rounding)
        auto& s = a[1].as<StrObj>()->s; size_t i = 0; bool comma = s.size() && s[0] == ','; i += comma; if (i + 2 >= s.size() || s[i] != '.' || s.back() != 'f') return V::Nil();
        int64_t places = 0; for (++i; i + 1 < s.size(); ++i) { if (s[i] < '0' || s[i] > '9' || places > 38) return V::Nil(); places = places * 10 + (s[i] - '0'); }
        Num p; Mode mode; if (!mode_of(a[2], mode) || !read(a[0], p)) return V::Nil(); if (p.e < -places) { cut(p.c, -places - p.e, p.neg, mode); } else if (!lift(p, -places)) return V::Nil();
        std::string t = text(p.c); if ((int64_t)t.size() <= places) t.insert(0, (size_t)places + 1 - t.size(), '0'); size_t whole = t.size() - (size_t)places; std::string o = p.neg ? "-" : "";
        for (size_t k = 0; k < whole; ++k) { if (comma && k && (whole - k) % 3 == 0) o += ','; o += t[k]; } if (places) { o += '.'; o.append(t, whole, std::string::npos); } return str(o); });
    return m;
}
}
