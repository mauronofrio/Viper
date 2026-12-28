// Dense linear algebra on row-major doubles. Written for precision first: Jacobi rotations for singular values.
static double* dbls(const V& a) { return (double*)nd(a).data; }
// Sum of products in 8 lanes, that the compiler turns into vector code.
static double dotp(const double* __restrict x, const double* __restrict y, int64_t n) {
    double t[8] = {}, r = 0; int64_t i = 0; for (; i + 8 <= n; i += 8) for (int k = 0; k < 8; ++k) t[k] += x[i + k] * y[i + k]; for (; i < n; ++i) r += x[i] * y[i]; for (double k : t) r += k; return r;
}
static void rotate(double* __restrict x, double* __restrict y, double c, double s, int64_t n) { for (int64_t i = 0; i < n; ++i) { double k = x[i], z = y[i]; x[i] = c * k - s * z; y[i] = s * k + c * z; } }
// a (n x n, symmetric) -> eigenvalues in w, ascending, and eigenvectors in the columns of v.
// Householder tridiagonal form, then QL with implicit shifts; the rows of q are the vectors.
static void eigh(std::vector<double>& a, int64_t n, double* w, double* v) {
    std::vector<double> d(n), e(n + 1), q(n * n), u(n), p(n); for (int64_t i = 0; i < n; ++i) q[i * n + i] = 1;
    for (int64_t k = 0; k + 2 < n; ++k) {
        double* x = &a[k * n]; int64_t m = n - k - 1; double top = 0; for (int64_t i = k + 2; i < n; ++i) top = std::max(top, std::fabs(x[i])); if (top == 0) continue; top = std::max(top, std::fabs(x[k + 1]));
        for (int64_t i = 0; i < m; ++i) u[i] = x[k + 1 + i] / top; double r = -std::copysign(std::sqrt(dotp(&u[0], &u[0], m)), u[0]); u[0] -= r; double h = dotp(&u[0], &u[0], m) / 2;
        for (int64_t i = 0; i < m; ++i) p[i] = dotp(&a[(k + 1 + i) * n + k + 1], &u[0], m) / h; double g = dotp(&u[0], &p[0], m) / (2 * h); for (int64_t i = 0; i < m; ++i) p[i] -= g * u[i];
        for (int64_t i = 0; i < m; ++i) { double *y = &a[(k + 1 + i) * n + k + 1], c = u[i], z = p[i]; for (int64_t j = 0; j < m; ++j) y[j] -= c * p[j] + z * u[j]; }
        x[k + 1] = a[(k + 1) * n + k] = r * top; for (int64_t i = k + 2; i < n; ++i) x[i] = a[i * n + k] = 0;
        std::vector<double> t(n); for (int64_t i = 0; i < m; ++i) { double* y = &q[(k + 1 + i) * n]; for (int64_t j = 0; j < n; ++j) t[j] += u[i] * y[j]; } for (int64_t i = 0; i < m; ++i) { double *y = &q[(k + 1 + i) * n], c = u[i] / h; for (int64_t j = 0; j < n; ++j) y[j] -= c * t[j]; }
    }
    for (int64_t i = 0; i < n; ++i) { d[i] = a[i * n + i]; e[i] = i + 1 < n ? a[i * n + i + 1] : 0; }
    for (int64_t l = 0; l < n; ++l) for (int iter = 0;; ++iter) {
        int64_t m = l; for (; m + 1 < n; ++m) if (std::fabs(e[m]) <= 1.1e-16 * (std::fabs(d[m]) + std::fabs(d[m + 1]))) break;
        if (m == l) break; if (iter == 200) raise(E_ValueError, "Eigenvalues did not converge");
        double g = (d[l + 1] - d[l]) / (2 * e[l]), r = std::hypot(g, 1.0), s = 1, c = 1, z = 0; g = d[m] - d[l] + e[l] / (g + std::copysign(r, g)); int64_t i = m - 1;
        for (; i >= l; --i) { double f = s * e[i], b = c * e[i]; e[i + 1] = r = std::hypot(f, g); if (r == 0) { d[i + 1] -= z; e[m] = 0; break; } s = f / r; c = g / r; g = d[i + 1] - z; r = (d[i] - g) * s + 2 * c * b; z = s * r; d[i + 1] = g + z; g = c * r - b; rotate(&q[i * n], &q[(i + 1) * n], c, s, n); }
        if (r == 0 && i >= l) continue; d[l] -= z; e[l] = g; e[m] = 0;
    }
    std::vector<int64_t> o(n); for (int64_t i = 0; i < n; ++i) o[i] = i; std::stable_sort(o.begin(), o.end(), [&](int64_t x, int64_t y) { return d[x] < d[y]; });
    for (int64_t i = 0; i < n; ++i) { w[i] = d[o[i]]; for (int64_t k = 0; k < n; ++k) v[k * n + i] = q[o[i] * n + k]; }
}
// Householder QR of a (m x n) in place; q becomes m x m
static void qr(double* a, int64_t m, int64_t n, std::vector<double>& q) {
    q.assign(m * m, 0); for (int64_t i = 0; i < m; ++i) q[i * m + i] = 1; std::vector<double> v(m);
    for (int64_t k = 0; k < std::min(m - 1, n); ++k) {
        double r = 0; for (int64_t i = k + 1; i < m; ++i) r = std::hypot(r, a[i * n + k]); if (r == 0) continue; double al = a[k * n + k], be = -std::copysign(std::hypot(al, r), al), tau = (be - al) / be; v[k] = 1; for (int64_t i = k + 1; i < m; ++i) v[i] = a[i * n + k] / (al - be);
        for (int64_t j = k; j < n; ++j) { double s = 0; for (int64_t i = k; i < m; ++i) s += v[i] * a[i * n + j]; s *= tau; for (int64_t i = k; i < m; ++i) a[i * n + j] -= s * v[i]; }
        for (int64_t i = 0; i < m; ++i) { double s = 0; for (int64_t j = k; j < m; ++j) s += q[i * m + j] * v[j]; s *= tau; for (int64_t j = k; j < m; ++j) q[i * m + j] -= s * v[j]; }
        for (int64_t i = k + 1; i < m; ++i) a[i * n + k] = 0;
    }
}
// a (m x n, m >= n) by one-sided Jacobi: u is m x m, s descending, vt is n x n
static void svd(const double* a, int64_t m, int64_t n, std::vector<double>& u, std::vector<double>& s, std::vector<double>& vt) {
    std::vector<double> c(n * m), q(n * n); for (int64_t i = 0; i < m; ++i) for (int64_t j = 0; j < n; ++j) c[j * m + i] = a[i * n + j]; for (int64_t i = 0; i < n; ++i) q[i * n + i] = 1;
    for (int sweep = 0; sweep < 60; ++sweep) {
        bool done = true;
        for (int64_t p = 0; p < n; ++p) for (int64_t r = p + 1; r < n; ++r) {
            double *x = &c[p * m], *y = &c[r * m], al = dotp(x, x, m), be = dotp(y, y, m), g = dotp(x, y, m); if (std::fabs(g) <= 1e-16 * std::sqrt(al * be) || g == 0) continue; done = false;
            double z = (be - al) / (2 * g), t = (z >= 0 ? 1 : -1) / (std::fabs(z) + std::sqrt(1 + z * z)), cs = 1 / std::sqrt(1 + t * t), sn = cs * t;
            rotate(x, y, cs, sn, m); rotate(&q[p * n], &q[r * n], cs, sn, n);
        }
        if (done) break;
    }
    std::vector<double> l(n); for (int64_t j = 0; j < n; ++j) { double t = 0; for (int64_t i = 0; i < m; ++i) t = std::hypot(t, c[j * m + i]); l[j] = t; }
    std::vector<int64_t> o(n); for (int64_t i = 0; i < n; ++i) o[i] = i; std::stable_sort(o.begin(), o.end(), [&](int64_t x, int64_t y) { return l[x] > l[y]; });
    s.resize(n); vt.resize(n * n); u.assign(m * m, 0); double top = n ? l[o[0]] : 0;
    std::vector<std::vector<double>> cols;
    for (int64_t j = 0; j < n; ++j) { s[j] = l[o[j]]; std::copy_n(&q[o[j] * n], n, &vt[j * n]); if (s[j] > top * 1e-15 * m && s[j] > 0) { std::vector<double> x(&c[o[j] * m], &c[o[j] * m] + m); for (auto& e : x) e /= s[j]; cols.push_back(x); } }
    for (int64_t e = 0; (int64_t)cols.size() < m && e < m; ++e) {                                  // complete the basis
        std::vector<double> x(m); x[e] = 1; for (int k = 0; k < 2; ++k) for (auto& y : cols) { double d = 0; for (int64_t i = 0; i < m; ++i) d += x[i] * y[i]; for (int64_t i = 0; i < m; ++i) x[i] -= d * y[i]; }
        double t = 0; for (double k : x) t += k * k; t = std::sqrt(t); if (t < 1e-8) continue; for (auto& k : x) k /= t; cols.push_back(x);
    }
    for (size_t j = 0; j < cols.size(); ++j) for (int64_t i = 0; i < m; ++i) u[i * m + j] = cols[j][i];
}
// Eigenvalues of a general matrix: Hessenberg form, then shifted QR (EISPACK hqr2, as in the public domain JAMA package).
static void hqr(std::vector<double>& H, std::vector<double>& Q, int64_t nn, std::vector<double>& d, std::vector<double>& e) {
    #define H(i, j) H[(i) * nn + (j)]
    #define Z(i, j) Q[(i) * nn + (j)]
    std::vector<double> ort(nn); Q.assign(nn * nn, 0); for (int64_t i = 0; i < nn; ++i) Z(i, i) = 1; int64_t hi = nn - 1;
    for (int64_t m = 1; m <= hi - 1; ++m) {
        double sc = 0; for (int64_t i = m; i <= hi; ++i) sc += std::fabs(H(i, m - 1)); if (sc == 0) continue; double h = 0; for (int64_t i = hi; i >= m; --i) { ort[i] = H(i, m - 1) / sc; h += ort[i] * ort[i]; } double g = std::sqrt(h); if (ort[m] > 0) g = -g; h -= ort[m] * g; ort[m] -= g;
        for (int64_t j = m; j < nn; ++j) { double f = 0; for (int64_t i = hi; i >= m; --i) f += ort[i] * H(i, j); f /= h; for (int64_t i = m; i <= hi; ++i) H(i, j) -= f * ort[i]; } for (int64_t i = 0; i <= hi; ++i) { double f = 0; for (int64_t j = hi; j >= m; --j) f += ort[j] * H(i, j); f /= h; for (int64_t j = m; j <= hi; ++j) H(i, j) -= f * ort[j]; } ort[m] = sc * ort[m]; H(m, m - 1) = sc * g;
    }
    for (int64_t m = hi - 1; m >= 1; --m) if (H(m, m - 1) != 0) { for (int64_t i = m + 1; i <= hi; ++i) ort[i] = H(i, m - 1); for (int64_t j = m; j <= hi; ++j) { double g = 0; for (int64_t i = m; i <= hi; ++i) g += ort[i] * Z(i, j); g = (g / ort[m]) / H(m, m - 1); for (int64_t i = m; i <= hi; ++i) Z(i, j) += g * ort[i]; } }
    int64_t n = nn - 1; double eps = std::pow(2.0, -52), ex = 0, p = 0, q = 0, r = 0, s = 0, z = 0, t, w, x, y, norm = 0; for (int64_t i = 0; i < nn; ++i) for (int64_t j = std::max<int64_t>(i - 1, 0); j < nn; ++j) norm += std::fabs(H(i, j)); int iter = 0;
    while (n >= 0) {
        int64_t l = n; while (l > 0) { s = std::fabs(H(l - 1, l - 1)) + std::fabs(H(l, l)); if (s == 0) s = norm; if (std::fabs(H(l, l - 1)) < eps * s) break; --l; }
        if (l == n) { H(n, n) += ex; d[n] = H(n, n); e[n] = 0; --n; iter = 0; }
        else if (l == n - 1) {
            w = H(n, n - 1) * H(n - 1, n); p = (H(n - 1, n - 1) - H(n, n)) / 2.0; q = p * p + w; z = std::sqrt(std::fabs(q)); H(n, n) += ex; H(n - 1, n - 1) += ex; x = H(n, n);
            if (q >= 0) { z = p >= 0 ? p + z : p - z; d[n - 1] = x + z; d[n] = d[n - 1]; if (z != 0) d[n] = x - w / z; e[n - 1] = e[n] = 0; x = H(n, n - 1); s = std::fabs(x) + std::fabs(z); p = x / s; q = z / s; r = std::sqrt(p * p + q * q); p /= r; q /= r;
                for (int64_t j = n - 1; j < nn; ++j) { z = H(n - 1, j); H(n - 1, j) = q * z + p * H(n, j); H(n, j) = q * H(n, j) - p * z; } for (int64_t i = 0; i <= n; ++i) { z = H(i, n - 1); H(i, n - 1) = q * z + p * H(i, n); H(i, n) = q * H(i, n) - p * z; } for (int64_t i = 0; i < nn; ++i) { z = Z(i, n - 1); Z(i, n - 1) = q * z + p * Z(i, n); Z(i, n) = q * Z(i, n) - p * z; } }
            else { d[n - 1] = d[n] = x + p; e[n - 1] = z; e[n] = -z; }
            n -= 2; iter = 0;
        } else {
            x = H(n, n); y = 0; w = 0; if (l < n) { y = H(n - 1, n - 1); w = H(n, n - 1) * H(n - 1, n); }
            if (iter == 10) { ex += x; for (int64_t i = 0; i <= n; ++i) H(i, i) -= x; s = std::fabs(H(n, n - 1)) + std::fabs(H(n - 1, n - 2)); x = y = 0.75 * s; w = -0.4375 * s * s; }
            if (iter == 30) { s = (y - x) / 2.0; s = s * s + w; if (s > 0) { s = std::sqrt(s); if (y < x) s = -s; s = x - w / ((y - x) / 2.0 + s); for (int64_t i = 0; i <= n; ++i) H(i, i) -= s; ex += s; x = y = w = 0.964; } }
            ++iter; int64_t m = n - 2; while (m >= l) { z = H(m, m); r = x - z; s = y - z; p = (r * s - w) / H(m + 1, m) + H(m, m + 1); q = H(m + 1, m + 1) - z - r - s; r = H(m + 2, m + 1); s = std::fabs(p) + std::fabs(q) + std::fabs(r); p /= s; q /= s; r /= s; if (m == l) break; if (std::fabs(H(m, m - 1)) * (std::fabs(q) + std::fabs(r)) < eps * (std::fabs(p) * (std::fabs(H(m - 1, m - 1)) + std::fabs(z) + std::fabs(H(m + 1, m + 1))))) break; --m; }
            for (int64_t i = m + 2; i <= n; ++i) { H(i, i - 2) = 0; if (i > m + 2) H(i, i - 3) = 0; }
            for (int64_t k = m; k <= n - 1; ++k) {
                bool nl = k != n - 1; if (k != m) { p = H(k, k - 1); q = H(k + 1, k - 1); r = nl ? H(k + 2, k - 1) : 0; x = std::fabs(p) + std::fabs(q) + std::fabs(r); if (x == 0) continue; p /= x; q /= x; r /= x; }
                s = std::sqrt(p * p + q * q + r * r); if (p < 0) s = -s; if (s == 0) continue; if (k != m) H(k, k - 1) = -s * x; else if (l != m) H(k, k - 1) = -H(k, k - 1); p += s; x = p / s; y = q / s; z = r / s; q /= p; r /= p;
                for (int64_t j = k; j < nn; ++j) { p = H(k, j) + q * H(k + 1, j); if (nl) { p += r * H(k + 2, j); H(k + 2, j) -= p * z; } H(k, j) -= p * x; H(k + 1, j) -= p * y; } for (int64_t i = 0; i <= std::min(n, k + 3); ++i) { p = x * H(i, k) + y * H(i, k + 1); if (nl) { p += z * H(i, k + 2); H(i, k + 2) -= p * r; } H(i, k) -= p; H(i, k + 1) -= p * q; }
                for (int64_t i = 0; i < nn; ++i) { p = x * Z(i, k) + y * Z(i, k + 1); if (nl) { p += z * Z(i, k + 2); Z(i, k + 2) -= p * r; } Z(i, k) -= p; Z(i, k + 1) -= p * q; }
            }
        }
    }
    for (int64_t i = 0; i < nn; ++i) if (e[i] != 0) return;                                          // complex values: no vectors
    for (n = nn - 1; n >= 0; --n) { p = d[n]; H(n, n) = 1; for (int64_t i = n - 1; i >= 0; --i) { w = H(i, i) - p; r = 0; for (int64_t j = i + 1; j <= n; ++j) r += H(i, j) * H(j, n); H(i, n) = w != 0 ? -r / w : -r / (eps * norm); t = std::fabs(H(i, n)); if ((eps * t) * t > 1) for (int64_t j = i; j <= n; ++j) H(j, n) /= t; } }
    for (int64_t j = nn - 1; j >= 0; --j) for (int64_t i = 0; i < nn; ++i) { z = 0; for (int64_t k = 0; k <= j; ++k) z += Z(i, k) * H(k, j); Z(i, j) = z; }
    for (int64_t j = 0; j < nn; ++j) { double t2 = 0; for (int64_t i = 0; i < nn; ++i) t2 = std::hypot(t2, Z(i, j)); if (t2 > 0) for (int64_t i = 0; i < nn; ++i) Z(i, j) /= t2; }
    #undef H
    #undef Z
}
static V from_vec(const std::vector<double>& v, int64_t r, int64_t c, int64_t stride) { V m = make({r, c}, F8); for (int64_t i = 0; i < r; ++i) std::copy_n(v.data() + i * stride, c, dbls(m) + i * c); return m; }
static void linalg_functions(const V& m) {
    def(m, "eigh", FN { V c = convert(a[0], F8); int64_t n = nd(c).shape[0]; std::vector<double> x(dbls(c), dbls(c) + n * n); for (int64_t i = 0; i < n; ++i) for (int64_t j = 0; j < i; ++j) if (truth(a[1])) x[j * n + i] = x[i * n + j]; else x[i * n + j] = x[j * n + i]; V w = make({n}, F8), v = make({n, n}, F8); eigh(x, n, dbls(w), dbls(v)); return tuple({w, v}); });
    def(m, "qr", FN { V c = convert(a[0], F8); int64_t r = nd(c).shape[0], n = nd(c).shape[1]; std::vector<double> q; qr(dbls(c), r, n, q); int64_t k = truth(a[1]) ? r : std::min(r, n); return tuple({from_vec(q, r, k, r), from_vec(std::vector<double>(dbls(c), dbls(c) + r * n), k, n, n)}); });
    def(m, "svd", FN { V c = convert(a[0], F8); int64_t r = nd(c).shape[0], n = nd(c).shape[1], k = std::min(r, n); std::vector<double> x(dbls(c), dbls(c) + r * n); bool flip = r < n; if (flip) { for (int64_t i = 0; i < r; ++i) for (int64_t j = 0; j < n; ++j) x[j * r + i] = dbls(c)[i * n + j]; std::swap(r, n); }
        std::vector<double> u, s, vt; svd(x.data(), r, n, u, s, vt); V w = make({k}, F8); std::copy(s.begin(), s.end(), dbls(w)); V U = from_vec(u, r, r, r), W = from_vec(vt, n, n, n); return tuple({U, w, W, V::Bool(flip)}); });
    def(m, "eig", FN { V c = convert(a[0], F8); int64_t n = nd(c).shape[0]; std::vector<double> h(dbls(c), dbls(c) + n * n), q, d(n), e(n); hqr(h, q, n, d, e); for (double x : e) if (x != 0) return V::Nil(); V w = make({n}, F8); std::copy(d.begin(), d.end(), dbls(w)); return tuple({w, from_vec(q, n, n, n)}); });
    def(m, "cholesky", FN { V c = convert(a[0], F8); int64_t n = nd(c).shape[0]; double* x = dbls(c); for (int64_t j = 0; j < n; ++j) { double s = x[j * n + j]; for (int64_t k = 0; k < j; ++k) s -= x[j * n + k] * x[j * n + k]; if (!(s > 0)) return V::Nil(); double r = x[j * n + j] = std::sqrt(s); for (int64_t i = j + 1; i < n; ++i) { double t = x[i * n + j]; for (int64_t k = 0; k < j; ++k) t -= x[i * n + k] * x[j * n + k]; x[i * n + j] = t / r; } for (int64_t i = 0; i < j; ++i) x[i * n + j] = 0; } return c; });
}
// text(x, exponent form, precision or -1, unique): digits of a float, the shortest that give it back or as many as asked
static V float_text(const Args& a) {
    int t = scalar_dt(a[0]); double v = number(t >= 0 ? a[0].as<InstObj>()->payload : a[0]); bool ex = truth(a[1]), uniq = truth(a[3]); int pr = (int)integer(a[2]); auto fm = ex ? std::chars_format::scientific : std::chars_format::fixed; char b[1600]; std::string s;
    auto digits = [&](int p) { return std::string(b, std::to_chars(b, b + sizeof b, v, fm, p).ptr); };
    if (!uniq) return str(digits(pr < 0 ? 6 : pr));
    if (t == F4) s.assign(b, std::to_chars(b, b + sizeof b, (float)v, fm).ptr);
    else if (t == F2) { char e[64]; int p = 0; for (; p < 8; ++p) { *std::to_chars(e, e + 60, v, std::chars_format::scientific, p).ptr = 0; if ((double)(f16)std::strtod(e, nullptr) == v) break; } double w = std::strtod(e, nullptr); s.assign(b, std::to_chars(b, b + sizeof b, w, fm).ptr); }
    else s.assign(b, std::to_chars(b, b + sizeof b, v, fm).ptr);
    size_t dot = s.find('.'), e = s.find('e'); if (e == std::string::npos) e = s.size(); if (pr >= 0 && dot != std::string::npos && (int)(e - dot - 1) > pr) s = digits(pr);
    return str(s);
}
