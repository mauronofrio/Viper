// Complex numbers, with the algorithms of CPython 3.13.
struct ComplexObj : Obj { double re, im; ComplexObj(double r, double i) : Obj(K_CPLX), re(r), im(i) {} };
struct Cx { double re, im; };
V complex_(double re, double im) { return V(new ComplexObj(re, im)); }
static V cv(const Cx& c) { return complex_(c.re, c.im); }
static bool cx_of(const V& v, Cx& c) { if (v.is(K_CPLX)) { auto o = v.as<ComplexObj>(); c = {o->re, o->im}; return true; } if (!is_num(v)) return false; c = {num(v), 0.0}; return true; }
static Cx cmul(const Cx& a, const Cx& b) { return {a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re}; }
static Cx cdiv(const Cx& a, const Cx& b) {
    double ar = std::fabs(b.re), ai = std::fabs(b.im);
    if (ar >= ai) { if (ar == 0) raise(E_ZeroDivisionError, "complex division by zero"); double q = b.im / b.re, d = b.re + b.im * q; return {(a.re + a.im * q) / d, (a.im - a.re * q) / d}; }
    if (ai >= ar) { double q = b.re / b.im, d = b.re * q + b.im; return {(a.re * q + a.im) / d, (a.im * q - a.re) / d}; }
    return {NAN, NAN};
}
static Cx cpowu(Cx x, long n) { Cx r{1, 0}; for (long m = 1; m > 0 && n >= m; m <<= 1) { if (n & m) r = cmul(r, x); x = cmul(x, x); } return r; }
static Cx cpow(const Cx& a, const Cx& b) {
    Cx r;
    if (b.im == 0 && b.re == std::floor(b.re) && std::fabs(b.re) <= 100) { long n = (long)b.re; if (n < 0 && a.re == 0 && a.im == 0) raise(E_ZeroDivisionError, "0.0 to a negative or complex power"); r = n > 0 ? cpowu(a, n) : cdiv({1, 0}, cpowu(a, -n)); }
    else if (b.re == 0 && b.im == 0) r = {1, 0};
    else if (a.re == 0 && a.im == 0) { if (b.im != 0 || b.re < 0) raise(E_ZeroDivisionError, "0.0 to a negative or complex power"); r = {0, 0}; }
    else { double v = cm::hypot(a.re, a.im), l = cm::pow(v, b.re), at = cm::atan2(a.im, a.re), ph = at * b.re; if (b.im != 0) { l *= cm::exp(-at * b.im); ph += b.im * cm::log(v); } if (std::isinf(ph)) raise(E_ZeroDivisionError, "0.0 to a negative or complex power"); r = {l * cm::cos(ph), l * cm::sin(ph)}; }
    if (std::isinf(r.re) || std::isinf(r.im)) raise(E_OverflowError, "complex exponentiation"); return r;
}
static V cplx_op(Op op, const V& a, const V& b) {       // unset: not a complex operation
    Cx x, y; if (!cx_of(a, x) || !cx_of(b, y)) return V();
    switch (op) { case ADD: return complex_(x.re + y.re, x.im + y.im); case SUB: return complex_(x.re - y.re, x.im - y.im); case MUL: return cv(cmul(x, y)); case DIV: return cv(cdiv(x, y)); case POW: return cv(cpow(x, y)); default: return V(); }
}
std::string plain_digits(const std::string& s);
static std::string cplx_num(double d) { std::string s = float_repr(d); if (s.size() > 2 && s.compare(s.size() - 2, 2, ".0") == 0) s.resize(s.size() - 2); return s; }
static std::string cplx_repr(const V& v) {
    auto c = v.as<ComplexObj>(); std::string i = cplx_num(c->im); if (c->re == 0 && !std::signbit(c->re)) return i + "j"; return "(" + cplx_num(c->re) + (i[0] == '-' ? "" : "+") + i + "j)";
}
static std::string fmt_float(double d, char ty, int prec, bool alt); static void group(std::string& digits, char sep, int every);
static std::string cplx_text(const V& v, char ty, int prec, bool alt, char sep, char sign, bool coerce) {     // for format(), before the padding
    auto c = v.as<ComplexObj>(); bool plain = !ty, only_im = plain && c->re == 0 && !std::signbit(c->re); if (ty && !std::strchr("eEfFgGn", ty)) raise(E_ValueError, std::string("Unknown format code '") + ty + "' for object of type 'complex'");
    auto one = [&](double d, char sg) { bool neg = std::signbit(d) && !std::isnan(d); d = std::fabs(d); std::string s = plain && prec < 0 ? cplx_num(d) : fmt_float(d, plain || ty == 'n' ? 'g' : ty, prec < 0 ? 6 : prec, alt);
        if (sep && std::isfinite(d)) { size_t e = s.find_first_not_of("0123456789"); std::string ip = s.substr(0, e), rest = e == std::string::npos ? "" : s.substr(e); group(ip, sep, 3); s = ip + rest; } if (coerce && neg && s.substr(0, s.find_first_of("eE")).find_first_of("123456789in") == std::string::npos) neg = false; if (ty == 'n' && !num_locale().plain()) s = localized(s, num_locale(), 0); return (neg ? "-" : sg == '-' ? "" : std::string(1, sg)) + s; };
    if (only_im) return one(c->im, sign) + "j"; std::string s = one(c->re, sign) + one(c->im, '+') + "j"; return plain ? "(" + s + ")" : s;
}
static bool parse_complex(const std::string& s0, Cx& out) {
    size_t b = s0.find_first_not_of(" \t\n\r\f\v"), e = s0.find_last_not_of(" \t\n\r\f\v"); if (b == std::string::npos) return false; std::string s = s0.substr(b, e - b + 1);
    if (s[0] == '(') { if (s.back() != ')') return false; s = s.substr(1, s.size() - 2); b = s.find_first_not_of(" \t\n\r\f\v"); e = s.find_last_not_of(" \t\n\r\f\v"); if (b == std::string::npos) return false; s = s.substr(b, e - b + 1); }
    std::string t; for (size_t i = 0; i < s.size(); ++i) { if (s[i] == '_') { if (!i || i + 1 >= s.size() || !std::isdigit((unsigned char)s[i - 1]) || !std::isdigit((unsigned char)s[i + 1])) return false; continue; } t += s[i]; } s = t;
    auto number = [&](size_t& i, double& d) {                  // one float, with its sign
        size_t j = i; if (j < s.size() && (s[j] == '+' || s[j] == '-')) ++j; size_t k = j; auto word = [&](const char* w) { size_t n = std::strlen(w); for (size_t q = 0; q < n; ++q) if (j + q >= s.size() || std::tolower(s[j + q]) != w[q]) return false; k = j + n; return true; };
        if (!word("infinity") && !word("inf") && !word("nan")) { size_t dg = 0; while (k < s.size() && std::isdigit((unsigned char)s[k])) ++k, ++dg; if (k < s.size() && s[k] == '.') { ++k; while (k < s.size() && std::isdigit((unsigned char)s[k])) ++k, ++dg; } if (!dg) return false;
            if (k < s.size() && (s[k] | 32) == 'e') { size_t q = k + 1; if (q < s.size() && (s[q] == '+' || s[q] == '-')) ++q; if (q < s.size() && std::isdigit((unsigned char)s[q])) { while (q < s.size() && std::isdigit((unsigned char)s[q])) ++q; k = q; } } }
        d = std::strtod(s.substr(i, k - i).c_str(), nullptr); i = k; return true;
    };
    auto is_j = [&](size_t i) { return i < s.size() && (s[i] | 32) == 'j'; }; auto unit = [&](size_t& i, double& d) { d = 1; if (i < s.size() && (s[i] == '+' || s[i] == '-')) d = s[i++] == '-' ? -1 : 1; if (!is_j(i)) return false; ++i; return true; };
    size_t i = 0; double x; out = {0, 0};
    if (number(i, x)) { if (is_j(i)) { ++i; out.im = x; } else { out.re = x; if (i < s.size()) { if (s[i] != '+' && s[i] != '-') return false; double y; size_t j = i; if (number(j, y)) { if (!is_j(j)) return false; out.im = y; i = j + 1; } else if (!unit(i, out.im)) return false; } } }
    else if (!unit(i, out.im)) return false;
    return i == s.size();
}
static V complex_new(const Args& a) {
    if (a.kw) for (auto& p : a.kw->v) if (name_str(p.first) != "real" && name_str(p.first) != "imag") odd_keyword("complex()", name_str(p.first), Names{"real", "imag"}); if (a.n > 2) raise(E_TypeError, "complex() takes at most 2 arguments (" + std::to_string(a.n) + " given)");
    V r = a.opt(0, "real"), i = a.opt(1, "imag"); const V& s = r.set() ? uw(r) : r;
    if (r.set() && s.is(K_STR)) { if (i.set()) raise(E_TypeError, "complex() can't take second arg if first is a string"); Cx c; const std::string t = plain_digits(S(s)); bool ok = parse_complex(t, c);
        if (!ok) for (size_t k = 0; k < t.size(); ++k) if (t[k] == '_' && !(k && k + 1 < t.size() && std::isdigit((unsigned char)t[k - 1]) && std::isdigit((unsigned char)t[k + 1]))) raise(E_ValueError, "could not convert string to complex: " + repr(s));
        if (!ok) raise(E_ValueError, "complex() arg is a malformed string"); return cv(c); }
    if (r.set() && !i.set() && r.is(K_CPLX)) return r;
    if (i.set() && uw(i).is(K_STR)) raise(E_TypeError, "complex() second arg can't be a string");
    auto part = [&](const V& v, bool first) { Cx c{0, 0}; static int cm = intern("__complex__"); if (!v.set() || (!(first && has_class(v) && class_lookup(v, cm)) && cx_of(uw(v), c))) return c; static int fl = intern("__float__"), ix = intern("__index__"); V x;
        if (first && has_class(v)) if (const V* f = class_lookup(v, cm)) { x = call_unbound(*f, v); if (!uw(x).is(K_CPLX)) raise(E_TypeError, "__complex__ returned non-complex (type " + tname(x) + ")"); if (!x.is(K_CPLX)) warn_("DeprecationWarning", "__complex__ returned non-complex (type " + tname(x) + ").  The ability to return an instance of a strict subclass of complex is deprecated, and may be removed in a future version of Python."); cx_of(uw(x), c); return c; }
        if (has_class(v) && (class_lookup(v, fl) || class_lookup(v, ix))) { c.re = num(v); return c; }
        raise(E_TypeError, first ? "complex() first argument must be a string or a number, not '" + tname(v) + "'" : "complex() second argument must be a number, not '" + tname(v) + "'"); return c; };
    Cx x = part(r, true), y = part(i, false); if (i.set()) { x.re -= y.im; x.im = r.set() && !is_num(uw(r)) ? x.im + y.re : y.re; } return cv(x);
}
static double cplx_abs(const V& v) { auto c = v.as<ComplexObj>(); double r = cm::hypot(c->re, c->im); if (std::isinf(r) && std::isfinite(c->re) && std::isfinite(c->im)) raise(E_OverflowError, "absolute value too large"); return r; }
static bool cplx_eq(const V& a, const V& b) {
    if (a.is(K_CPLX) && b.is(K_CPLX)) return a.as<ComplexObj>()->re == b.as<ComplexObj>()->re && a.as<ComplexObj>()->im == b.as<ComplexObj>()->im;
    const V &c = a.is(K_CPLX) ? a : b, &x = a.is(K_CPLX) ? b : a; return c.as<ComplexObj>()->im == 0 && eq(V::Flt(c.as<ComplexObj>()->re), x);
}
static int64_t cplx_hash(const V& v) { auto c = v.as<ComplexObj>(); uint64_t h = (uint64_t)hash_double(c->re) + 1000003ull * (uint64_t)hash_double(c->im); return h == (uint64_t)-1 ? -2 : (int64_t)h; }
static bool cplx_attr(const V& o, int id, V& out) { static int re = intern("real"), im = intern("imag"); if (id != re && id != im) return false; out = V::Flt(id == re ? o.as<ComplexObj>()->re : o.as<ComplexObj>()->im); return true; }
static V cplx_neg(const V& v) { return complex_(-v.as<ComplexObj>()->re, -v.as<ComplexObj>()->im); }
