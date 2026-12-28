// _dt: arithmetic of datetime. Everything here may answer None: then the Python version decides (subclasses, errors, overflow).
#include "viper_ext.hpp"
#include <cmath>
#include <ctime>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
V *cls_dt, *cls_td, *cls_d, *slow[3][5];                                // never freed: other objects may outlive them at exit
struct Names {
    int part[7] = {intern("_year"), intern("_month"), intern("_day"), intern("_hour"), intern("_minute"), intern("_second"), intern("_microsecond")}, tz = intern("_tzinfo"), hash = intern("_hashcode"), fold = intern("_fold"),
        days = intern("_days"), secs = intern("_seconds"), us = intern("_microseconds");
};
const Names& N() { static Names n; return n; }
const int64_t DAY = 86400, MAXDAY = 3652059;       // 9999-12-31
struct Moment { int64_t day = 0, sec = 0, us = 0; V tz; int64_t fold = 0; };     // day 1: 0001-01-01
struct Span { int64_t day, sec, us; };
V* field(const V& o, int id) { return o.as<InstObj>()->attrs.get(id); }
bool whole(const V& o, int id, int64_t& x) { V* p = field(o, id); if (!p || p->t != INT) return false; x = p->i; return true; }
int64_t ordinal(int64_t y, int64_t m, int64_t d) { y -= m <= 2; int64_t era = y / 400, k = y - era * 400, n = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1; return era * 146097 + k * 365 + k / 4 - k / 100 + n - 305; }
void civil(int64_t n, int64_t& y, int64_t& m, int64_t& d) {
    n += 305; int64_t era = n / 146097, e = n - era * 146097, k = (e - e / 1460 + e / 36524 - e / 146096) / 365, t = e - (365 * k + k / 4 - k / 100), p = (5 * t + 2) / 153;
    d = t - (153 * p + 2) / 5 + 1; m = p < 10 ? p + 3 : p - 9; y = k + era * 400 + (m <= 2);
}
bool exact(const V& v, V* cls) { return v.is(K_INST) && v.as<InstObj>()->c() == cls->as<ClassObj>(); }
bool read(const V& v, Moment& r) {
    if (!exact(v, cls_dt)) return false; int64_t p[7]; for (int i = 0; i < 7; ++i) if (!whole(v, N().part[i], p[i])) return false; V* tz = field(v, N().tz); if (!tz || !whole(v, N().fold, r.fold)) return false;
    r.day = ordinal(p[0], p[1], p[2]); r.sec = p[3] * 3600 + p[4] * 60 + p[5]; r.us = p[6]; r.tz = *tz; return true;
}
bool read(const V& v, Span& r) { return exact(v, cls_td) && whole(v, N().days, r.day) && whole(v, N().secs, r.sec) && whole(v, N().us, r.us); }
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
    auto i = new InstObj; V r(i); i->cls = *cls_td; auto& v = i->attrs; v.v.reserve(4); v.add(N().days, V::Int(day)); v.add(N().secs, V::Int(sec)); v.add(N().us, V::Int(us)); v.add(N().hash, V::Int(-1)); return r;
}
V moment(int64_t day, int64_t sec, int64_t us, const V& tz, int64_t fold = 0) {
    carry(sec, us, 1000000); carry(day, sec, DAY); if (day < 1 || day > MAXDAY) return V::Nil(); int64_t y, m, d; civil(day, y, m, d); int64_t p[7] = {y, m, d, sec / 3600, sec / 60 % 60, sec % 60, us};
    auto i = new InstObj; V r(i); i->cls = *cls_dt; auto& v = i->attrs; v.v.reserve(10); for (int k = 0; k < 7; ++k) v.add(N().part[k], V::Int(p[k])); v.add(N().tz, tz); v.add(N().hash, V::Int(-1)); v.add(N().fold, V::Int(fold)); return r;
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
}
V mod_dt() {
    V m = new_module("_dt", {});
    def(m, "setup", FN { cls_dt = new V(a[0]); cls_td = new V(a[1]); cls_d = new V(a[2]); put_orders<0>(a[0]); put_orders<1>(a[2]); put_orders<2>(a[1]); put_text<0>(a[0], "isoformat"); put_text<1>(a[2], "isoformat"); put_text<2>(a[0], "__str__"); return V::Nil(); });
    def(m, "shift", FN { Moment x; Span d; if (!read(a[0], x) || !read(a[1], d)) return V::Nil(); int64_t s = a[2].i; return moment(x.day + s * d.day, x.sec + s * d.sec, x.us + s * d.us, x.tz); });
    def(m, "minus", FN { Moment x, y; if (!read(a[0], x) || !read(a[1], y) || !is_(x.tz, y.tz)) return V::Nil(); return span(x.day - y.day, x.sec - y.sec, x.us - y.us); });
    def(m, "sum", FN { Span x, y; if (!read(a[0], x) || !read(a[1], y)) return V::Nil(); int64_t s = a[2].i; return span(x.day + s * y.day, x.sec + s * y.sec, x.us + s * y.us); });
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
        static const int len[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31}; if (y < 1 || mo < 1 || mo > 12 || d < 1 || d > len[mo - 1] + (mo == 2 && y % 4 == 0 && (y % 100 || y % 400 == 0)) || h > 23 || mi > 59 || sec > 59) return V::Nil();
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
