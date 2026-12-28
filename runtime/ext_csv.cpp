// _csvrt: the parser and the writer of csv, with the states of CPython's. pylib/_csv.py checks the dialects and raises the errors.
#include "viper_ext.hpp"
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
enum { MINIMAL, ALL, NONNUMERIC, NONE_, STRINGS, NOTNULL };
enum State { RECORD, FIELD, ESCAPED, IN_FIELD, QUOTED, ESCAPED_QUOTED, QUOTE_SEEN, LINE_END, AFTER_ESCAPED_END };
const uint32_t NOT_SET = 0xFFFFFFFE, END = 0xFFFFFFFF;          // END: after the last character of a line
size_t length(unsigned char c) { return c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4; }
uint32_t code(const char* p, size_t n) { auto u = (const unsigned char*)p; uint32_t r = n == 1 ? u[0] : u[0] & (0xFF >> (n + 1)); for (size_t i = 1; i < n; ++i) r = r << 6 | (u[i] & 63); return r; }
uint32_t one(const V& v) { if (v.none()) return NOT_SET; std::string s = data(v); return code(s.data(), s.size()); }
struct Csv {
    uint32_t delim, quote, esc; std::string sdelim, squote, sesc, end; int quoting; bool twice, skip, strict;
    State st = RECORD; std::string field; int64_t chars = 0; bool plain = true; std::vector<V> row;
    explicit Csv(const Args& a) : delim(one(a[0])), quote(one(a[1])), esc(one(a[2])), sdelim(data(a[0])), squote(a[1].none() ? "" : data(a[1])), sesc(a[2].none() ? "" : data(a[2])), end(data(a[3])), quoting((int)integer(a[4])), twice(truth(a[5])), skip(truth(a[6])), strict(truth(a[7])) {}
    void reset() { st = RECORD; field.clear(); chars = 0; plain = true; row.clear(); }
    void save() {
        V v; if (plain && !chars && (quoting == NOTNULL || quoting == STRINGS)) v = V::Nil(); else { v = str(field); if (plain && chars && (quoting == NONNUMERIC || quoting == STRINGS)) v = callv(bi("float"), v); }
        field.clear(); chars = 0; plain = true; row.push_back(std::move(v));
    }
    // 0, or what is wrong: 1 field too long, 2 no delimiter after a quote, 3 a line ends inside the text
    int step(uint32_t c, const char* p, size_t n, int64_t limit) {
        bool eol = c == '\n' || c == '\r'; auto add = [&] { if (chars >= limit) return 1; ++chars; if (c == END) field += '\n'; else field.append(p, n); return 0; };
        switch (st) {
            case RECORD: if (c == END) return 0; if (eol) { st = LINE_END; return 0; } st = FIELD; [[fallthrough]];
            case FIELD:
                if (eol || c == END) { save(); st = c == END ? RECORD : LINE_END; } else if (c == quote && quoting != NONE_) { plain = false; st = QUOTED; } else if (c == esc) st = ESCAPED;
                else if (c == ' ' && skip) {} else if (c == delim) save(); else { st = IN_FIELD; return add(); }
                return 0;
            case ESCAPED: st = eol ? AFTER_ESCAPED_END : IN_FIELD; return add();
            case AFTER_ESCAPED_END: if (c == END) return 0; [[fallthrough]];
            case IN_FIELD: if (eol || c == END) { save(); st = c == END ? RECORD : LINE_END; } else if (c == esc) st = ESCAPED; else if (c == delim) { save(); st = FIELD; } else return add(); return 0;
            case QUOTED: if (c == END) {} else if (c == esc) st = ESCAPED_QUOTED; else if (c == quote && quoting != NONE_) st = twice ? QUOTE_SEEN : IN_FIELD; else return add(); return 0;
            case ESCAPED_QUOTED: st = QUOTED; return add();
            case QUOTE_SEEN:
                if (c == quote && quoting != NONE_) { st = QUOTED; return add(); } if (c == delim) { save(); st = FIELD; } else if (eol || c == END) { save(); st = c == END ? RECORD : LINE_END; }
                else if (!strict) { st = IN_FIELD; return add(); } else return 2; return 0;
            case LINE_END: if (eol) return 0; if (c == END) { st = RECORD; return 0; } return 3;
        }
        return 0;
    }
    int line(const std::string& s, int64_t limit) {
        const char *p = s.data(), *e = p + s.size();
        while (p < e) {
            size_t n = length((unsigned char)*p); if (int r = step(n == 1 ? (unsigned char)*p : code(p, n), p, n, limit)) return r; p += n;
            if (st == IN_FIELD || st == QUOTED) {              // the ordinary characters that follow, all at once
                const char* q = p; auto stop = [&](char c) { return (unsigned char)c >= 0x80 || (uint32_t)c == delim || (uint32_t)c == quote || (uint32_t)c == esc || c == '\n' || c == '\r'; };
                while (q < e && !stop(*q)) ++q; int64_t k = q - p; if (chars + k > limit) return 1; field.append(p, (size_t)k); chars += k; p = q;
            }
        }
        return step(END, nullptr, 0, limit);
    }
    // ---------- writing ----------
    // 0, or what is wrong: 1 no escape character, 2 an empty field that needs quotes
    int put(std::string& o, const std::string* s, bool q, bool first) {
        if (!first) o += sdelim;
        if ((!s || s->empty()) && delim == ' ' && skip) { if (quoting == NONE_ || (!s && (quoting == STRINGS || quoting == NOTNULL))) return 2; q = true; }
        std::string t; if (s) for (size_t i = 0; i < s->size();) {
            size_t n = length((unsigned char)(*s)[i]); uint32_t c = code(&(*s)[i], n); bool want = false;
            if (c == delim || c == esc || c == quote || c == '\n' || c == '\r' || end.find(s->substr(i, n)) != std::string::npos) {
                if (quoting == NONE_) want = true; else { if (c == quote) { if (twice) t += squote; else want = true; } else if (c == esc) want = true; if (!want) q = true; }
                if (want) { if (esc == NOT_SET) return 1; t += sesc; }
            }
            t.append(*s, i, n); i += n;
        }
        if (q) o += squote; o += t; if (q) o += squote; return 0;
    }
};
Csv* C(const V& v) { return get<Csv*>(v); }
}
V mod_csvrt() {
    V m = new_module("_csvrt", {});
    def(m, "new", FN { return handle<Csv*>(new Csv(a), [](Csv* x) { delete x; }); });       // (delimiter, quote, escape, line end, quoting, doublequote, skipinitialspace, strict)
    def(m, "reset", FN { C(a[0])->reset(); return V::Nil(); });
    def(m, "line", FN { return V::Int(C(a[0])->line(data(a[1]), integer(a[2]))); });         // (parser, text, field limit) -> error
    def(m, "complete", FN { return V::Bool(C(a[0])->st == RECORD); });
    def(m, "unfinished", FN { Csv* c = C(a[0]); return V::Bool(c->chars || c->st == QUOTED); });
    def(m, "save", FN { C(a[0])->save(); return V::Nil(); });
    def(m, "take", FN { std::vector<V> r; r.swap(C(a[0])->row); return list(std::move(r)); });
    // (writer, next field of the row or StopIteration, whether an object is a number) -> text, or the number of the error (3: the row is one empty field)
    def(m, "join", FN {
        Csv* c = C(a[0]); std::string o; size_t n = 0; bool null = false;
        for (const V& v : to_vec(a[1])) {
            bool q = c->quoting == ALL || (c->quoting == NONNUMERIC && !(v.t == INT || v.t == FLOAT || v.t == BOOL || (!v.none() && !v.is(K_STR) && truth(callv(a[2], v))))) || (c->quoting == STRINGS && unwrapped(v).is(K_STR)) || (c->quoting == NOTNULL && !v.none());
            null = v.none(); std::string s; if (!null) s = unwrapped(v).is(K_STR) ? data(v) : to_str(v); if (int r = c->put(o, null ? nullptr : &s, q, !n++)) return V::Int(r);
        }
        if (n && o.empty()) { if (c->quoting == NONE_ || (null && (c->quoting == STRINGS || c->quoting == NOTNULL))) return V::Int(3); c->put(o, nullptr, true, true); }
        return str(o + c->end); });
    return m;
}
}
