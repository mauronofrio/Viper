// _dt: arithmetic of datetime. Everything here may answer None: then the Python version decides (subclasses, errors, overflow).
#include "viper_ext.hpp"
#include <cmath>
#include <ctime>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
V *cls_dt, *cls_td, *cls_d, *cls_t, *cls_tz, *slow[3][5];                                // never freed: other objects may outlive them at exit
struct Names {
    int part[7] = {intern("_year"), intern("_month"), intern("_day"), intern("_hour"), intern("_minute"), intern("_second"), intern("_microsecond")}, tz = intern("_tzinfo"), hash = intern("_hashcode"), fold = intern("_fold"),
        days = intern("_days"), secs = intern("_seconds"), us = intern("_microseconds");
};
const Names& N() { static Names n; return n; }
const int64_t DAY = 86400, MAXDAY = 3652059;       // 9999-12-31
struct Moment { int64_t day = 0, sec = 0, us = 0; V tz; int64_t fold = 0; };     // day 1: 0001-01-01
struct Span { int64_t day, sec, us; };
V* field(const V& o, int id, size_t place = 0) { return o.as<InstObj>()->attrs.get(id, place); }
bool whole(const V& o, int id, int64_t& x, size_t place = 0) { V* p = field(o, id, place); if (!p || p->t != INT) return false; x = p->i; return true; }
int64_t ordinal(int64_t y, int64_t m, int64_t d) { y -= m <= 2; int64_t era = y / 400, k = y - era * 400, n = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1; return era * 146097 + k * 365 + k / 4 - k / 100 + n - 305; }
void civil(int64_t n, int64_t& y, int64_t& m, int64_t& d) {
    n += 305; int64_t era = n / 146097, e = n - era * 146097, k = (e - e / 1460 + e / 36524 - e / 146096) / 365, t = e - (365 * k + k / 4 - k / 100), p = (5 * t + 2) / 153;
    d = t - (153 * p + 2) / 5 + 1; m = p < 10 ? p + 3 : p - 9; y = k + era * 400 + (m <= 2);
}
bool exact(const V& v, V* cls) { return v.is(K_INST) && v.as<InstObj>()->c() == cls->as<ClassObj>(); }
bool read(const V& v, Moment& r) {
    if (!exact(v, cls_dt)) return false; static const int ids[] = {N().part[0], N().part[1], N().part[2], N().part[3], N().part[4], N().part[5], N().part[6], N().tz, N().hash, N().fold};
    if (auto e = v.as<InstObj>()->attrs.fixed(ids)) {      // as moment() and __new__ leave it
        int64_t q[10]; bool ok = true; for (int i = 0; i < 10; ++i) { q[i] = e[i].v.i; ok &= i == 7 || i == 8 || e[i].v.t == INT; }
        if (ok) { r.day = ordinal(q[0], q[1], q[2]); r.sec = q[3] * 3600 + q[4] * 60 + q[5]; r.us = q[6]; r.fold = q[9]; r.tz = e[7].v; return true; }
    }
    int64_t p[7]; for (int i = 0; i < 7; ++i) if (!whole(v, N().part[i], p[i], (size_t)i)) return false; V* tz = field(v, N().tz, 7); if (!tz || !whole(v, N().fold, r.fold, 9)) return false;
    r.day = ordinal(p[0], p[1], p[2]); r.sec = p[3] * 3600 + p[4] * 60 + p[5]; r.us = p[6]; r.tz = *tz; return true;
}
bool read(const V& v, Span& r) {
    if (!exact(v, cls_td)) return false; static const int ids[] = {N().days, N().secs, N().us};
    if (auto e = v.as<InstObj>()->attrs.fixed(ids); e && e[0].v.t == INT && e[1].v.t == INT && e[2].v.t == INT) { r.day = e[0].v.i; r.sec = e[1].v.i; r.us = e[2].v.i; return true; }
    return exact(v, cls_td) && whole(v, N().days, r.day) && whole(v, N().secs, r.sec, 1) && whole(v, N().us, r.us, 2);
}
void carry(int64_t& hi, int64_t& lo, int64_t unit) { int64_t q = lo / unit; if (lo % unit < 0) --q; hi += q; lo -= q * unit; }
// Comparisons. slow: the Python versions, for subclasses, other types and different time zones.
bool order(int kind, const V& a, const V& b, int& r) {
    auto step = [&](int id) { int64_t x, y; if (!whole(a, id, x) || !whole(b, id, y)) return false; r = x < y ? -1 : x > y; return true; };
    if (kind == 2) { if (!exact(a, cls_td) || !exact(b, cls_td)) return false; for (int id : {N().days, N().secs, N().us}) { if (!step(id)) return false; if (r) break; } return true; }
    V* c = kind ? cls_d : cls_dt; if (!exact(a, c) || !exact(b, c)) return false; if (!kind) { V *x = field(a, N().tz), *y = field(b, N().tz); if (!x || !y || !is_(*x, *y)) return false; }
    for (int i = 0; i < (kind ? 3 : 7); ++i) { if (!step(N().part[i])) return false; if (r) break; } return true;
}
template <int kind, int op> V compared(const Args& a) {
    int r; if (a.n == 2 && !a.kw && order(kind, a[0], a[1], r)) return V::Bool(op == 0 ? r < 0 : op == 1 ? r <= 0 : op == 2 ? r > 0 : op == 3 ? r >= 0 : r == 0); return call(*slow[kind][op], a);
}
template <int kind, int op> void put_order(const V& cls) {
    static const char* names[] = {"__lt__", "__le__", "__gt__", "__ge__", "__eq__"}; auto& at = cls.as<ClassObj>()->attrs; int id = intern(names[op]); V* p = at.get(id); if (!p) return;
    slow[kind][op] = new V(*p); auto n = new NativeObj(names[op], compared<kind, op>); n->meth = true; at.put(id, V(n));
}
template <int kind> void put_orders(const V& cls) { put_order<kind, 0>(cls); put_order<kind, 1>(cls); put_order<kind, 2>(cls); put_order<kind, 3>(cls); put_order<kind, 4>(cls); }
V* slow_text[3];                                   // the Python versions of datetime.isoformat, date.isoformat, datetime.__str__
template <int kind> V text_(const Args& a) {
    int64_t p[7] = {0, 0, 0, 0, 0, 0, 0}; bool ok = a.n == 1 && !a.kw && exact(a[0], kind == 1 ? cls_d : cls_dt); for (int i = 0; ok && i < (kind == 1 ? 3 : 7); ++i) ok = whole(a[0], N().part[i], p[i]); if (ok && kind != 1) { V* tz = field(a[0], N().tz); ok = tz && tz->none(); }
    if (!ok) {
        if (a.n && !(a[0].is(K_INST) && a[0].as<InstObj>()->cls.as<ClassObj>()->subof((kind == 1 ? cls_d : cls_dt)->as<ClassObj>()))) raise(E_TypeError, std::string("descriptor '") + (kind == 2 ? "__str__" : "isoformat") + "' for 'datetime." + (kind == 1 ? "date" : "datetime") + "' objects doesn't apply to a '" + type_name(a[0]) + "' object");
        if (kind == 0) if (V s = a.opt(1, "sep"); s.set() && (!unwrapped(s).is(K_STR) || len(s) != 1)) raise(E_TypeError, "isoformat() argument 1 must be a unicode character, not " + type_name(s));
        return call(*slow_text[kind], a);
    }
    char b[40], *q = b; auto put = [&](int64_t x, int n) { for (int i = n; i--; x /= 10) q[i] = (char)('0' + x % 10); q += n; };
    put(p[0], 4); *q++ = '-'; put(p[1], 2); *q++ = '-'; put(p[2], 2); if (kind != 1) { *q++ = kind ? ' ' : 'T'; put(p[3], 2); *q++ = ':'; put(p[4], 2); *q++ = ':'; put(p[5], 2); if (p[6]) { *q++ = '.'; put(p[6], 6); } } return str(std::string(b, q));
}
template <int kind> void put_text(const V& cls, const char* name) { auto& at = cls.as<ClassObj>()->attrs; int id = intern(name); V* p = at.get(id); if (!p) return; slow_text[kind] = new V(*p); auto n = new NativeObj(name, text_<kind>); n->meth = true; at.put(id, V(n)); }
V span(int64_t day, int64_t sec, int64_t us) {
    carry(sec, us, 1000000); carry(day, sec, DAY); if (day > 999999999 || day < -999999999) return V::Nil();
    auto i = new InstObj; V r(i); i->cls = *cls_td; i->attrs.start({N().days, N().secs, N().us, N().hash}, {V::Int(day), V::Int(sec), V::Int(us), V::Int(-1)}); return r;
}
V moment(int64_t day, int64_t sec, int64_t us, const V& tz, int64_t fold = 0) {
    carry(sec, us, 1000000); carry(day, sec, DAY); if (day < 1 || day > MAXDAY) return V::Nil(); int64_t y, m, d; civil(day, y, m, d); int64_t p[7] = {y, m, d, sec / 3600, sec / 60 % 60, sec % 60, us};
    auto i = new InstObj; V r(i); i->cls = *cls_dt; auto& n = N(); i->attrs.start({n.part[0], n.part[1], n.part[2], n.part[3], n.part[4], n.part[5], n.part[6], n.tz, n.hash, n.fold}, {V::Int(p[0]), V::Int(p[1]), V::Int(p[2]), V::Int(p[3]), V::Int(p[4]), V::Int(p[5]), V::Int(p[6]), tz, V::Int(-1), V::Int(fold)}); return r;
}
int64_t month_days(int64_t y, int64_t m);
// The constructors with whole numbers in range (n of them, from the at-th field); None: the Python code decides.
bool numbers(const Args& a, int at, int n, int64_t* p) {
    static const int64_t most[] = {9999, 12, 31, 23, 59, 59, 999999}; for (int i = 0; i < n; ++i) { const V& x = a[(size_t)i + 1]; int k = at + i; if (x.t != INT || x.i < (k < 3) || x.i > most[k]) return false; p[i] = x.i; }
    return at || p[2] < 29 || p[2] <= month_days(p[0], p[1]);
}
bool zone_fold(const V& tz, const V& fold) { return fold.t == INT && (fold.i == 0 || fold.i == 1) && (tz.none() || (tz.is(K_INST) && tz.as<InstObj>()->c()->subof(cls_tz->as<ClassObj>()))); }
V new_date(const Args& a) {
    int64_t p[3]; if (!cls_tz || !is_(a[0], *cls_d) || !numbers(a, 0, 3, p)) return V::Nil(); auto i = new InstObj; V r(i); i->cls = *cls_d; auto& n = N();
    i->attrs.start({n.part[0], n.part[1], n.part[2], n.hash}, {V::Int(p[0]), V::Int(p[1]), V::Int(p[2]), V::Int(-1)}); return r;
}
V new_datetime(const Args& a) {
    int64_t p[7]; if (!cls_tz || !is_(a[0], *cls_dt) || !numbers(a, 0, 7, p) || !zone_fold(a[8], a[9])) return V::Nil(); auto i = new InstObj; V r(i); i->cls = *cls_dt; auto& n = N();
    i->attrs.start({n.part[0], n.part[1], n.part[2], n.part[3], n.part[4], n.part[5], n.part[6], n.tz, n.hash, n.fold}, {V::Int(p[0]), V::Int(p[1]), V::Int(p[2]), V::Int(p[3]), V::Int(p[4]), V::Int(p[5]), V::Int(p[6]), a[8], V::Int(-1), a[9]}); return r;
}
V new_time(const Args& a) {
    int64_t p[4]; if (!cls_tz || !is_(a[0], *cls_t) || !numbers(a, 3, 4, p) || !zone_fold(a[5], a[6])) return V::Nil(); auto i = new InstObj; V r(i); i->cls = *cls_t; auto& n = N();
    i->attrs.start({n.part[3], n.part[4], n.part[5], n.part[6], n.tz, n.hash, n.fold}, {V::Int(p[0]), V::Int(p[1]), V::Int(p[2]), V::Int(p[3]), a[5], V::Int(-1), a[6]}); return r;
}
V new_timedelta(const Args& a) {                   // days, seconds, microseconds, milliseconds, minutes, hours, weeks
    if (!cls_tz || !is_(a[0], *cls_td)) return V::Nil(); int64_t p[7]; for (int i = 0; i < 7; ++i) { const V& x = a[(size_t)i + 1]; if (x.t != INT || x.i > 1000000000000 || x.i < -1000000000000) return V::Nil(); p[i] = x.i; }
    return span(p[0] + p[6] * 7, p[1] + p[4] * 60 + p[5] * 3600, p[2] + p[3] * 1000);
}
// Seconds since 0001-01-01 (day 0) on the local clock.
bool local(int64_t t, int64_t& out) { std::time_t u = (std::time_t)t; std::tm* p = std::localtime(&u); if (!p) return false; int64_t y = p->tm_year + 1900; if (y < 1 || y > 9999) return false; out = ordinal(y, p->tm_mon + 1, p->tm_mday) * DAY + p->tm_hour * 3600 + p->tm_min * 60 + std::min(p->tm_sec, 59); return true; }
const int64_t EPOCH = 719163;
bool digits(const std::string& s, size_t at, int n, int64_t& x) { x = 0; for (int i = 0; i < n; ++i) { char c = at + i < s.size() ? s[at + i] : 0; if (c < '0' || c > '9') return false; x = x * 10 + (c - '0'); } return true; }
// ---------- ISO 8601 ----------
int64_t separator(const std::string& s) {           // where the date ends
    size_t n = s.size(); auto num = [&](size_t i) { return i < n && s[i] >= '0' && s[i] <= '9'; }; if (n <= 7) return n == 7 ? 7 : -1;
    if (s[4] == '-') { if (s[5] != 'W') return 10; if (n > 8 && s[8] == '-') { if (n == 9) return -1; return n > 10 && num(10) ? 8 : 10; } return 8; }
    if (s[4] != 'W') return 8; size_t p = 7; while (num(p)) ++p; return p < 9 ? (int64_t)p : p % 2 ? 8 : 7;
}
bool iso_date(const std::string& s, int64_t end, int64_t* o) {
    if (!digits(s, 0, 4, o[0])) return false; size_t p = 4; auto at = [&](size_t i) { return i < s.size() ? s[i] : '\0'; }; bool sep = at(p) == '-'; if (sep) ++p;
    if (at(p) == 'W') {
        int64_t w, d = 1; if (!digits(s, p + 1, 2, w)) return false; p += 3; if ((int64_t)p < end) { if (sep && at(p++) != '-') return false; if (!digits(s, p, 1, d)) return false; }
        if (o[0] < 1 || w < 1 || w > 53 || d < 1 || d > 7) return false; int64_t first = ordinal(o[0], 1, 1), wd = (first + 6) % 7; bool leap = o[0] % 4 == 0 && (o[0] % 100 || o[0] % 400 == 0);
        if (w == 53 && !(wd == 3 || (wd == 2 && leap))) return false; int64_t monday = first - wd + (wd > 3 ? 7 : 0); civil(monday + (w - 1) * 7 + d - 1, o[0], o[1], o[2]); return true;
    }
    if (!digits(s, p, 2, o[1])) return false; p += 2; if (sep && at(p++) != '-') return false; return digits(s, p, 2, o[2]);
}
int clock(const std::string& s, size_t p, size_t end, int64_t* o) {      // HH[:MM[:SS[.ffffff]]]; -1 wrong, 1 something follows
    auto at = [&](size_t i) { return i < s.size() ? s[i] : '\0'; }; bool sep = true;
    for (int i = 0; i < 3; ++i) {
        if (!digits(s, p, 2, o[i])) return -1; p += 2; char c = at(p++); if (!i) sep = c == ':'; if (p >= end) return c != '\0';
        if (sep && c == ':') { if (i == 2) return -1; continue; } if (c == '.' || c == ',') break; if (sep) return -1; --p;
    }
    size_t n = std::min<size_t>(end - p, 6); if (!digits(s, p, (int)n, o[3])) return -1; for (size_t i = n; i < 6; ++i) o[3] *= 10; p += n; while (at(p) >= '0' && at(p) <= '9') ++p; return at(p) != '\0';
}
bool iso_time(const std::string& s, int64_t* o, int64_t* z, bool& zone) {
    size_t n = s.size(), k = s.find_first_of("+-Z"); if (k == std::string::npos) k = n; int r = clock(s, 0, k, o); if (r < 0) return false; if (k == n) return !r; zone = true;
    if (s[k] == 'Z') return k + 1 == n; int64_t t[4] = {0, 0, 0, 0}; if (clock(s, k + 1, n, t)) return false; int64_t g = s[k] == '-' ? -1 : 1; z[0] = g * (t[0] * 3600 + t[1] * 60 + t[2]); z[1] = g * t[3]; return true;
}
// + and - of datetime and timedelta; slow_op: the Python versions.
V* slow_op[4];
V shift(const V& a, const V& b, int64_t s) { Moment x; Span d; if (!read(a, x) || !read(b, d)) return V::Nil(); return moment(x.day + s * d.day, x.sec + s * d.sec, x.us + s * d.us, x.tz); }
V sum(const V& a, const V& b, int64_t s) { Span x, y; if (!read(a, x) || !read(b, y)) return V::Nil(); return span(x.day + s * y.day, x.sec + s * y.sec, x.us + s * y.us); }
V minus(const V& a, const V& b) { Moment x, y; if (!read(a, x) || !read(b, y) || !is_(x.tz, y.tz)) return V::Nil(); return span(x.day - y.day, x.sec - y.sec, x.us - y.us); }
template <int kind> V operation(const Args& a) {   // 0 datetime +, 1 datetime -, 2 timedelta +, 3 timedelta -
    if (a.n == 2 && !a.named()) {
        V r = kind < 2 ? shift(a[0], a[1], kind ? -1 : 1) : sum(a[0], a[1], kind == 3 ? -1 : 1); if (kind == 1 && r.none()) r = minus(a[0], a[1]); if (!r.none()) return r;
        if (!(a[0].is(K_INST) && a[0].as<InstObj>()->c()->subof((kind < 2 ? cls_dt : cls_td)->as<ClassObj>()))) raise(E_TypeError, std::string("descriptor '") + (kind % 2 ? "__sub__" : "__add__") + "' requires a 'datetime." + (kind < 2 ? "datetime" : "timedelta") + "' object but received a '" + type_name(a[0]) + "'");
    }
    return call(*slow_op[kind], a);
}
template <int kind> void put_op(const V& cls, const char* name) { auto& at = cls.as<ClassObj>()->attrs; int id = intern(name); V* p = at.get(id); if (!p) return; slow_op[kind] = new V(*p); auto n = new NativeObj(name, operation<kind>); n->meth = true; at.put(id, V(n)); }
bool leap(int64_t y) { return y % 4 == 0 && (y % 100 || y % 400 == 0); }
int64_t month_days(int64_t y, int64_t m) { static const int len[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31}; return len[m - 1] + (m == 2 && leap(y)); }
// strptime for the codes Y y m d H M S f and what is not a code. Like the regular expression of the Python version it takes
// the longest number at every place; where that leads nowhere it gives up, and the Python version tries again and explains.
bool parse_time(const std::string& s, const std::string& f, int64_t* o) {      // o: year month day hour minute second fraction
    size_t p = 0; unsigned seen = 0; auto space = [](char c) { return c == ' ' || (c >= '\t' && c <= '\r'); }; auto dig = [&](size_t i) { return i < s.size() && s[i] >= '0' && s[i] <= '9' ? s[i] - '0' : -1; };
    for (size_t i = 0; i < f.size(); ++i) {
        char c = f[i]; if ((c & 0x80) || (p < s.size() && (s[p] & 0x80))) return false;
        if (space(c)) { while (i + 1 < f.size() && space(f[i + 1])) ++i; if (p >= s.size() || !space(s[p])) return false; while (p < s.size() && space(s[p])) ++p; continue; }
        if (c != '%') { if (p >= s.size() || s[p] != c) return false; ++p; continue; }
        if (++i >= f.size()) return false; c = f[i]; if (c == '%') { if (p >= s.size() || s[p] != '%') return false; ++p; continue; }
        const char* k = std::strchr("YymdHMSf", c); if (!k) return false; unsigned bit = c == 'y' ? 1 : 1u << (k - "YymdHMSf"); if (seen & bit) return false; seen |= bit; int a = dig(p), b = dig(p + 1); if (a < 0) return false;
        auto two = [&](int64_t lo, int64_t hi, int64_t& v) { if (b >= 0 && a * 10 + b >= lo && a * 10 + b <= hi) { v = a * 10 + b; p += 2; return true; } if (a < lo) return false; v = a; ++p; return true; };
        switch (c) {
            case 'Y': if (!digits(s, p, 4, o[0])) return false; p += 4; break; case 'y': if (b < 0) return false; o[0] = a * 10 + b; o[0] += o[0] <= 68 ? 2000 : 1900; p += 2; break;
            case 'm': if (!two(1, 12, o[1])) return false; break; case 'd': if (!two(1, 31, o[2])) return false; break; case 'H': if (!two(0, 23, o[3])) return false; break;
            case 'M': if (!two(0, 59, o[4])) return false; break; case 'S': if (!two(0, 61, o[5])) return false; break;
            case 'f': { int n = 0; int64_t v = 0; for (; n < 6 && dig(p) >= 0; ++n) v = v * 10 + dig(p++); for (; n < 6; ++n) v *= 10; o[6] = v; }
        }
    }
    return p == s.size() && !((seen & 1 << 3) && !(seen & 1)) && o[0] >= 1 && o[2] <= month_days(o[0], o[1]);
}
}
V mod_dt() {
    V m = new_module("_dt", {});
    def(m, "setup", FN { cls_dt = new V(a[0]); cls_td = new V(a[1]); cls_d = new V(a[2]); cls_t = new V(a[3]); cls_tz = new V(a[4]); put_orders<0>(a[0]); put_orders<1>(a[2]); put_orders<2>(a[1]); put_text<0>(a[0], "isoformat"); put_text<1>(a[2], "isoformat"); put_text<2>(a[0], "__str__"); put_op<0>(a[0], "__add__"); put_op<0>(a[0], "__radd__"); put_op<1>(a[0], "__sub__"); put_op<2>(a[1], "__add__"); put_op<2>(a[1], "__radd__"); put_op<3>(a[1], "__sub__"); ++class_ver; return V::Nil(); });
    def(m, "new_date", new_date); def(m, "new_datetime", new_datetime); def(m, "new_time", new_time); def(m, "new_timedelta", new_timedelta);
    def(m, "strptime", FN {                        // (datetime or None, text, format) -> a datetime, or what _strptime._strptime returns
        if (!a[1].is(K_STR) || !a[2].is(K_STR)) return V::Nil(); int64_t o[7] = {1900, 1, 1, 0, 0, 0, 0}; if (!parse_time(a[1].as<StrObj>()->s, a[2].as<StrObj>()->s, o)) return V::Nil(); int64_t day = ordinal(o[0], o[1], o[2]);
        if (!a[0].none()) { if (!is_(a[0], *cls_dt) || o[5] > 59) return V::Nil(); return moment(day, o[3] * 3600 + o[4] * 60 + o[5], o[6], V::Nil()); }
        std::vector<V> r; for (int i = 0; i < 6; ++i) r.push_back(V::Int(o[i])); r.push_back(V::Int((day + 6) % 7)); r.push_back(V::Int(day - ordinal(o[0], 1, 1) + 1)); r.push_back(V::Int(-1)); r.push_back(V::Nil()); r.push_back(V::Nil());
        return tuple({tuple(std::move(r)), V::Int(o[6]), V::Int(0)}); });
    def(m, "strftime", FN {                        // (date or datetime, format)
        bool d = exact(a[0], cls_d); if ((!d && !exact(a[0], cls_dt)) || !a[1].is(K_STR)) return V::Nil(); int64_t p[7] = {0, 0, 0, 0, 0, 0, 0}; for (int i = 0; i < (d ? 3 : 7); ++i) if (!whole(a[0], N().part[i], p[i])) return V::Nil();
        const std::string& f = a[1].as<StrObj>()->s; std::string g; V* tz = d ? nullptr : field(a[0], N().tz);
        for (size_t i = 0; i < f.size(); ++i) {
            char c = i + 1 < f.size() ? f[i + 1] : 0; if (f[i] != '%') { g += f[i]; continue; } ++i;
            if (c == 'f') { std::string u = std::to_string(p[6]); g.append(6 - u.size(), '0'); g += u; } else if (c == 'z' || c == 'Z' || c == ':') { if (tz && !tz->none()) return V::Nil(); if (c == ':' && (++i >= f.size() || f[i] != 'z')) return V::Nil(); } else { g += '%'; if (c) g += c; }
        }
        if (p[0] < 1900 && g.find("%y") != std::string::npos) return V::Nil(); int64_t n = ordinal(p[0], p[1], p[2]);
        std::tm t{}; t.tm_year = (int)p[0] - 1900; t.tm_mon = (int)p[1] - 1; t.tm_mday = (int)p[2]; t.tm_hour = (int)p[3]; t.tm_min = (int)p[4]; t.tm_sec = (int)p[5]; t.tm_wday = (int)(n % 7); t.tm_yday = (int)(n - ordinal(p[0], 1, 1)); t.tm_isdst = -1; return str(format_time(g, t)); });
    def(m, "from_timestamp", FN {                  // (class, seconds, timezone): only the local clock
        if (!is_(a[0], *cls_dt) || !a[2].none() || (a[1].t != FLOAT && a[1].t != INT)) return V::Nil(); double v = a[1].t == FLOAT ? a[1].f : (double)a[1].i, w; if (!(std::fabs(v) < 1e12)) return V::Nil();
        double frac = std::modf(v, &w); int64_t t = (int64_t)w, us = (int64_t)std::nearbyint(frac * 1e6); if (us >= 1000000) { ++t; us -= 1000000; } else if (us < 0) { --t; us += 1000000; }
        int64_t x, y, fold = 0; if (t < 2 * DAY || !local(t, x) || !local(t - DAY, y)) return V::Nil(); int64_t jump = x - y - DAY; if (jump < 0) { if (!local(t + jump, y)) return V::Nil(); fold = y == x; }
        return moment(0, x, us, V::Nil(), fold); });
    def(m, "mktime", FN {                          // datetime._mktime
        Moment x; if (!read(a[0], x)) return V::Nil(); int64_t t = (x.day - EPOCH) * DAY + x.sec, l; auto at = [&](int64_t u) { if (!local(u, l)) return false; l -= EPOCH * DAY; return true; };
        if (!at(t)) return V::Nil(); int64_t p = l - t, u1 = t - p, q; if (!at(u1)) return V::Nil(); int64_t t1 = l;
        if (t1 == t) { int64_t u2 = u1 + (x.fold ? DAY : -DAY); if (!at(u2)) return V::Nil(); q = l - u2; if (p == q) return V::Int(u1); } else q = t1 - u1;
        int64_t u2 = t - q; if (!at(u2)) return V::Nil(); if (l == t) return V::Int(u2); if (t1 == t) return V::Int(u1); return V::Int(x.fold ? std::min(u1, u2) : std::max(u1, u2)); });
    def(m, "parse", FN {                           // (class, "2024-01-02[T03:04[:05[.123[456]]]]")
        if (!is_(a[0], *cls_dt) || !a[1].is(K_STR)) return V::Nil(); auto& s = a[1].as<StrObj>()->s; int64_t y, mo, d, h = 0, mi = 0, sec = 0, us = 0; size_t n = s.size();
        if (n != 10 && n != 16 && n != 19 && n != 23 && n != 26) return V::Nil(); if (!digits(s, 0, 4, y) || s[4] != '-' || !digits(s, 5, 2, mo) || s[7] != '-' || !digits(s, 8, 2, d)) return V::Nil();
        if (n > 10 && ((s[10] != 'T' && s[10] != ' ') || !digits(s, 11, 2, h) || s[13] != ':' || !digits(s, 14, 2, mi))) return V::Nil(); if (n > 16 && (s[16] != ':' || !digits(s, 17, 2, sec))) return V::Nil();
        if (n > 19) { if (s[19] != '.' || !digits(s, 20, (int)n - 20, us)) return V::Nil(); if (n == 23) us *= 1000; }
        if (y < 1 || mo < 1 || mo > 12 || d < 1 || d > month_days(y, mo) || h > 23 || mi > 59 || sec > 59) return V::Nil();
        return moment(ordinal(y, mo, d), h * 3600 + mi * 60 + sec, us, V::Nil()); });
    // (kind, text): the ISO formats, as the C version of datetime reads them. kind 0 date, 1 time, 2 datetime. None: wrong; else the numbers, and the offset in seconds and microseconds or None
    def(m, "iso", FN {
        std::string s = data(a[1]); int64_t kind = integer(a[0]); if (kind == 1 && s[0] == 'T') s.erase(0, 1); int64_t n = (int64_t)s.size(), day[3] = {0, 0, 0}, t[4] = {0, 0, 0, 0}, z[4] = {0, 0, 0, 0}; bool zone = false;
        if (kind != 1) {
            int64_t e = kind ? separator(s) : n; if (kind ? n < 7 || e < 0 : n != 7 && n != 8 && n != 10) return V::Nil(); if (e > n) return V::Nil(); if (!iso_date(s, e, day)) return V::Nil();
            if (n > e) { unsigned char c = s[(size_t)e]; s.erase(0, (size_t)e + (c < 0x80 ? 1 : (c & 0xF0) == 0xE0 ? 3 : (c & 0xF0) == 0xF0 ? 4 : 2)); if (!iso_time(s, t, z, zone)) return V::Nil(); }
        } else if (!iso_time(s, t, z, zone)) return V::Nil();
        std::vector<V> r; if (kind != 1) for (int64_t x : day) r.push_back(V::Int(x)); if (kind) { for (int64_t x : t) r.push_back(V::Int(x)); r.push_back(zone ? tuple({V::Int(z[0]), V::Int(z[1])}) : V::Nil()); } return tuple(std::move(r)); });
    return m;
}
}
