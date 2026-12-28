// _dt: arithmetic of datetime. Everything here may answer None: then the Python version decides (subclasses, errors, overflow).
#include "viper_ext.hpp"
#include <cmath>
#include <ctime>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
V *cls_dt, *cls_td;                                // never freed: other objects may outlive them at exit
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
V span(int64_t day, int64_t sec, int64_t us) {
    carry(sec, us, 1000000); carry(day, sec, DAY); if (day > 999999999 || day < -999999999) return V::Nil();
    auto i = new InstObj; V r(i); i->cls = *cls_td; auto& v = i->attrs.v; v.reserve(4); v.emplace_back(N().days, V::Int(day)); v.emplace_back(N().secs, V::Int(sec)); v.emplace_back(N().us, V::Int(us)); v.emplace_back(N().hash, V::Int(-1)); return r;
}
V moment(int64_t day, int64_t sec, int64_t us, const V& tz, int64_t fold = 0) {
    carry(sec, us, 1000000); carry(day, sec, DAY); if (day < 1 || day > MAXDAY) return V::Nil(); int64_t y, m, d; civil(day, y, m, d); int64_t p[7] = {y, m, d, sec / 3600, sec / 60 % 60, sec % 60, us};
    auto i = new InstObj; V r(i); i->cls = *cls_dt; auto& v = i->attrs.v; v.reserve(10); for (int k = 0; k < 7; ++k) v.emplace_back(N().part[k], V::Int(p[k])); v.emplace_back(N().tz, tz); v.emplace_back(N().hash, V::Int(-1)); v.emplace_back(N().fold, V::Int(fold)); return r;
}
// Seconds since 0001-01-01 (day 0) on the local clock.
bool local(int64_t t, int64_t& out) { std::time_t u = (std::time_t)t; std::tm* p = std::localtime(&u); if (!p) return false; int64_t y = p->tm_year + 1900; if (y < 1 || y > 9999) return false; out = ordinal(y, p->tm_mon + 1, p->tm_mday) * DAY + p->tm_hour * 3600 + p->tm_min * 60 + std::min(p->tm_sec, 59); return true; }
const int64_t EPOCH = 719163;
bool digits(const std::string& s, size_t at, int n, int64_t& x) { x = 0; for (int i = 0; i < n; ++i) { char c = at + i < s.size() ? s[at + i] : 0; if (c < '0' || c > '9') return false; x = x * 10 + (c - '0'); } return true; }
}
V mod_dt() {
    V m = new_module("_dt", {});
    def(m, "setup", FN { cls_dt = new V(a[0]); cls_td = new V(a[1]); return V::Nil(); });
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
    return m;
}
}
