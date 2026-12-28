// _xml: the engine of pylib/pyexpat.py. An incremental XML parser with the events, positions and error codes of expat.
#include "viper_ext.hpp"
#include <map>
#include <set>
#include <unordered_map>
#include <unordered_set>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
enum { H_START, H_END, H_CHARS, H_COMMENT, H_PI, H_NS, H_ENDNS, H_CDATA, H_ENDCDATA, H_DECL, H_DOCTYPE, H_ENDDOCTYPE, H_ELEMENT, H_ATTLIST, H_ENTITY, H_NOTATION, H_UNPARSED, H_SKIPPED, H_EXTERNAL, H_DEFAULT, H_STANDALONE, H_COUNT };
enum { NONE_ = 0, SYNTAX = 2, NO_ELEMENTS = 3, INVALID = 4, UNCLOSED = 5, PARTIAL = 6, MISMATCH = 7, DUPLICATE = 8, JUNK = 9, PARAM_REF = 10, UNDEFINED = 11, RECURSIVE = 12, ASYNC = 13, BAD_CHAR = 14, BINARY_REF = 15, ATTR_EXTERNAL = 16, MISPLACED_PI = 17,
       UNKNOWN_ENC = 18, WRONG_ENC = 19, UNCLOSED_CDATA = 20, EXTERNAL = 21, NOT_STANDALONE = 22, IN_PE = 24, UNBOUND = 27, UNDECLARE = 28, BAD_DECL = 30, PUBLIC_ID = 32, FINISHED = 36, RES_XML = 38, RES_XMLNS = 39, RES_URI = 40, AMPLIFIED = 43 };
struct Bad { int code; size_t at; };               // `at` is an offset in the text being scanned
struct More {};                                    // the token goes on after the end of the text
struct Entity { std::string text, sys, pub, note; bool internal = false, open = false, has_pub = false; };
struct Att { std::string name, value; bool cdata = true, has = false; };
struct AttList {                                   // of an element, in the order of the declarations
    std::vector<Att> all; std::unordered_map<std::string, size_t> where;
    const Att* find(const std::string& n) const { auto i = where.find(n); return i == where.end() ? nullptr : &all[i->second]; }
    void add(const Att& a) { if (where.emplace(a.name, all.size()).second) all.push_back(a); }
};
struct Bind { std::string prefix, uri, old; bool def = false, had = false; };
struct Tag { std::string raw, shown; size_t binds = 0; };
const std::string XML_NS = "http://www.w3.org/XML/1998/namespace", XMLNS_NS = "http://www.w3.org/2000/xmlns/";
bool blank(char c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r'; }
bool name_start(uint32_t c) { return c < 0x80 ? std::isalpha((int)c) || c == '_' || c == ':' : (c >= 0xC0 && c != 0xD7 && c != 0xF7 && c < 0x300) || (c >= 0x370 && c != 0x37E && c < 0x2000) || c == 0x200C || c == 0x200D || (c >= 0x2070 && c < 0x2190) || (c >= 0x2C00 && c < 0x2FF0) || (c > 0x3000 && c < 0xD800) || (c >= 0xF900 && c < 0xFFFE); }
bool name_char(uint32_t c) { return name_start(c) || (c < 0x80 ? std::isdigit((int)c) || c == '-' || c == '.' : c == 0xB7 || (c >= 0x300 && c < 0x370) || c == 0x203F || c == 0x2040); }

struct Parser {
    std::string b; size_t pos = 0, base = 0, lp = 0, ev = 0; int line = 1, col = 0;        // lp: where `line` and `col` belong
    enum State { START, PROLOG, SUBSET, CONTENT, CDATA, EPILOG, DONE } st = START;
    V h[H_COUNT]; bool expand = true, ns = false, triplets = false, ordered = false, specified = false, buffered = false, busy = false, child = false; std::string sep;
    std::string pending; size_t buffer_size = 8192; std::vector<Tag> tags; std::vector<Bind> binds; std::map<std::string, std::pair<std::string, bool>> bound;       // prefix -> uri, or unbound
    std::map<std::string, Entity> ents, pents; std::map<std::string, AttList> atts; std::map<std::string, V> names;
    std::string doctype, dsys, dpub; bool has_sys = false, has_pub = false, pe_refs = false, standalone = false, keep = true; int pe_mode = 0; uint64_t direct = 0, indirect = 0; std::string xbase; bool has_base = false;
    int depth = 0; int err = 0; size_t nspec = 0;
    std::string enc; bool enc_given = false; std::vector<std::string> table; std::string rawrest; int wide = 0;        // wide: 1 UTF-16LE, 2 UTF-16BE
    V find_table;                                                                                // encoding name -> 256 characters, or None

    // ---------- positions ----------
    void place(size_t at) {
        if (at < lp) return; for (size_t i = lp; i < at; ++i) { unsigned char c = b[i]; if (c == '\n') { if (!(i && b[i - 1] == '\r')) { ++line; } col = 0; } else if (c == '\r') { ++line; col = 0; } else if ((c & 0xC0) != 0x80) ++col; } lp = at;
    }
    int64_t units(size_t a, size_t e) const {                           // bytes of the original document
        if (!wide && table.empty()) return (int64_t)(e - a); int64_t n = 0; for (size_t i = a; i < e; ++i) { unsigned char c = b[i]; if ((c & 0xC0) != 0x80) n += !wide ? 1 : c >= 0xF0 ? 4 : 2; } return n;
    }
    void at(size_t p) { if (!depth) { ev = p; } }
    // ---------- calls ----------
    void flush() { if (!pending.empty()) { std::string s; s.swap(pending); if (h[H_CHARS].set()) callv(h[H_CHARS], str(std::move(s))); } }
    template <class... A> V emit(int k, const A&... x) { flush(); return callv(h[k], x...); }
    void chars(std::string s) {
        if (!buffered) { callv(h[H_CHARS], str(std::move(s))); return; }
        if (pending.size() + s.size() > buffer_size) { flush(); if (s.size() > buffer_size) { callv(h[H_CHARS], str(std::move(s))); return; } } pending += s;
    }
    bool dflt(const std::string& s, size_t p, size_t e) { if (!h[H_DEFAULT].set()) return false; emit(H_DEFAULT, str(s.substr(p, e - p))); return true; }
    void text(const std::string& s, size_t p, size_t e) { if (h[H_CHARS].set()) chars(s[p] == '\r' ? "\n" : s.substr(p, e - p)); else dflt(s, p, e); }
    V name(const std::string& s) { auto it = names.find(s); if (it == names.end()) it = names.emplace(s, str(s)).first; return it->second; }
    V opt(bool has, const std::string& s) { return has ? str(s) : V::Nil(); }
    // ---------- characters and small tokens ----------
    uint32_t get(const std::string& s, size_t& p) const {                 // the character at p, which moves on
        if (p >= s.size()) throw More(); size_t a = p; unsigned char c = s[p];
        if (c < 0x80) { if (c < 0x20 && c != '\t' && c != '\n' && c != '\r') throw Bad{INVALID, a}; ++p; return c; }
        int n = c >= 0xF0 ? 4 : c >= 0xE0 ? 3 : 2; if (c < 0xC2 || c > 0xF4) throw Bad{INVALID, a}; uint32_t r = c & (0xFF >> (n + 1));
        if (p + n > s.size()) throw More(); for (int i = 1; i < n; ++i) { unsigned char d = s[p + i]; if ((d & 0xC0) != 0x80) throw Bad{INVALID, a}; r = r << 6 | (d & 63); }
        if ((n == 3 && (r < 0x800 || (r >= 0xD800 && r < 0xE000) || r >= 0xFFFE)) && !(r >= 0x800 && r < 0xD800) || (n == 4 && (r < 0x10000 || r > 0x10FFFF))) throw Bad{INVALID, a}; p += n; return r;
    }
    char look(const std::string& s, size_t p) const { if (p >= s.size()) throw More(); return s[p]; }
    void scan_name(const std::string& s, size_t& p, bool qname) const {      // p is on the first character
        size_t a = p; uint32_t c = get(s, p); if (!name_start(c) || (qname && ns && c == ':')) throw Bad{INVALID, a}; bool colon = false;
        for (;;) {
            if (p >= s.size()) throw More(); a = p; c = get(s, p); if (!name_char(c)) { p = a; return; }
            if (qname && ns && c == ':') { if (colon) throw Bad{INVALID, a}; colon = true; a = p; c = get(s, p); if (!name_start(c) || c == ':') throw Bad{INVALID, a}; }
        }
    }
    void scan_ref(const std::string& s, size_t& p) const {                // p is on '&'; stops after ';'
        ++p; if (look(s, p) == '#') {
            ++p; bool hex = look(s, p) == 'x'; if (hex) ++p; if (!(hex ? std::isxdigit((unsigned char)look(s, p)) : std::isdigit((unsigned char)s[p]))) throw Bad{INVALID, p};
            while (hex ? std::isxdigit((unsigned char)look(s, p)) : std::isdigit((unsigned char)look(s, p))) ++p; if (s[p] != ';') throw Bad{INVALID, p}; ++p; return;
        }
        size_t a = p; scan_name(s, p, false); if (ns) for (size_t i = a; i < p; ++i) if (s[i] == ':') throw Bad{INVALID, i}; if (s[p] != ';') throw Bad{INVALID, p}; ++p;
    }
    static void put(std::string& o, uint32_t c) {
        if (c < 0x80) o += (char)c; else if (c < 0x800) { o += (char)(0xC0 | c >> 6); o += (char)(0x80 | (c & 63)); } else if (c < 0x10000) { o += (char)(0xE0 | c >> 12); o += (char)(0x80 | (c >> 6 & 63)); o += (char)(0x80 | (c & 63)); }
        else { o += (char)(0xF0 | c >> 18); o += (char)(0x80 | (c >> 12 & 63)); o += (char)(0x80 | (c >> 6 & 63)); o += (char)(0x80 | (c & 63)); }
    }
    static std::string char_ref(const std::string& r, size_t at) {         // r: "&#...;"
        bool hex = r[2] == 'x'; uint64_t c = 0; for (size_t i = hex ? 3 : 2; r[i] != ';'; ++i) { c = c * (hex ? 16 : 10) + (std::isdigit((unsigned char)r[i]) ? r[i] - '0' : std::tolower(r[i]) - 'a' + 10); if (c > 0x10FFFF) throw Bad{BAD_CHAR, at}; }
        if ((c < 32 && c != 9 && c != 10 && c != 13) || (c >= 0xD800 && c < 0xE000) || c == 0xFFFE || c == 0xFFFF) throw Bad{BAD_CHAR, at}; std::string o; put(o, (uint32_t)c); return o;
    }
    static const char* predefined(const std::string& n) { return n == "lt" ? "<" : n == "gt" ? ">" : n == "amp" ? "&" : n == "quot" ? "\"" : n == "apos" ? "'" : nullptr; }
    void grow(size_t n) { indirect += n; if (direct + indirect > (8u << 20) && (double)(direct + indirect) > 100.0 * (double)std::max<uint64_t>(direct, 22)) throw Bad{AMPLIFIED, ev}; }
    // ---------- attribute values ----------
    void value(const std::string& s, size_t p, size_t e, bool cdata, std::string& o, bool inner) {       // checked text; `o` grows
        while (p < e) {
            size_t a = p, w = inner ? ev : p; char c = s[p];
            if (c == '&') {
                size_t q = p; scan_ref(s, q); std::string r = s.substr(p, q - p); p = q;
                if (r[1] == '#') { std::string x = char_ref(r, w); if (!cdata && x == " " && (o.empty() || o.back() == ' ')) continue; o += x; continue; }
                std::string n = r.substr(1, r.size() - 2); if (auto d = predefined(n)) { o += d; continue; }
                auto it = ents.find(n); if (it == ents.end()) { if (!pe_refs || standalone) throw Bad{UNDEFINED, ev}; continue; }
                Entity& x = it->second; if (x.open) throw Bad{RECURSIVE, w}; if (!x.note.empty()) throw Bad{BINARY_REF, w}; if (!x.internal) throw Bad{ATTR_EXTERNAL, w};
                x.open = true; grow(x.text.size()); 
                try { size_t t = 0; while (t < x.text.size()) { if (x.text[t] == '&') scan_ref(x.text, t); else { size_t u = t; if (get(x.text, t) == '<') throw Bad{INVALID, u}; } } value(x.text, 0, x.text.size(), cdata, o, true); }
                catch (Bad& y) { x.open = false; throw Bad{y.code, ev}; } catch (More&) { x.open = false; throw Bad{INVALID, ev}; }
                x.open = false;
            }
            else if (blank(c)) { ++p; if (c == '\r' && p < e && s[p] == '\n') ++p; if (cdata || !(o.empty() || o.back() == ' ')) o += ' '; }
            else { o += c; ++p; }
        }
        if (!inner && !cdata && !o.empty() && o.back() == ' ') o.pop_back();
    }
    // ---------- tags ----------
    struct Raw { size_t n, ne, v, ve; };
    bool scan_tag(const std::string& s, size_t& p, size_t& ne, std::vector<Raw>& at) const {     // p on '<'; true: empty element
        ++p; scan_name(s, p, true); ne = p;
        for (;;) {
            bool sp = false; while (blank(look(s, p))) { ++p; sp = true; }
            if (s[p] == '>') { ++p; return false; } if (s[p] == '/') { ++p; if (look(s, p) != '>') throw Bad{INVALID, p}; ++p; return true; }
            if (!sp) throw Bad{INVALID, p}; Raw r; r.n = p; scan_name(s, p, true); r.ne = p; while (blank(look(s, p))) ++p; if (s[p] != '=') throw Bad{INVALID, p}; ++p;
            while (blank(look(s, p))) ++p; char q = s[p]; if (q != '"' && q != '\'') throw Bad{INVALID, p}; r.v = ++p;
            for (;;) { char c = look(s, p); if (c == q) break; if (c == '&') scan_ref(s, p); else if (c == '<') throw Bad{INVALID, p}; else get(s, p); }
            r.ve = p++; at.push_back(r); char c = look(s, p); if (!blank(c) && c != '/' && c != '>') throw Bad{INVALID, p};
        }
    }
    void bind(const std::string& p, bool def, const std::string& uri) {
        if (!def && uri.empty()) throw Bad{UNDECLARE, ev}; bool isxml = uri == XML_NS;
        if (!def && p == "xmlns") throw Bad{RES_XMLNS, ev}; if (!def && p == "xml" && !isxml) throw Bad{RES_XML, ev}; if ((isxml && (def || p != "xml")) || uri == XMLNS_NS) throw Bad{RES_URI, ev};
        if (!sep.empty() && !std::isalnum((unsigned char)sep[0]) && !std::strchr("%-._~:/?#[]@!$&'()*+,;=", sep[0]) && uri.find(sep) != std::string::npos) throw Bad{SYNTAX, ev};
        std::string key = def ? "" : p; auto& x = bound[key]; Bind o; o.prefix = p; o.def = def; o.uri = uri; o.old = x.first; o.had = x.second; x = {uri, !uri.empty()}; binds.push_back(o); ++tags.back().binds;
        if (h[H_NS].set()) emit(H_NS, opt(!def, p), opt(!uri.empty(), uri));
    }
    std::string qualify(const std::string& q, bool attr) {
        if (!ns) return q; size_t c = q.find(':'); std::string p = c == std::string::npos ? "" : q.substr(0, c); if (attr && p.empty()) return q; if (p == "xml") { return XML_NS + sep + q.substr(c + 1) + (triplets ? sep + p : ""); }
        auto it = bound.find(p); if (it == bound.end() || !it->second.second) { if (p.empty()) return q; throw Bad{UNBOUND, ev}; }
        return it->second.first + sep + (p.empty() ? q : q.substr(c + 1)) + (triplets && !p.empty() ? sep + p : "");
    }
    void open_tag(const std::string& s, size_t p, size_t e, size_t ne, std::vector<Raw>& ra, bool empty) {
        tags.push_back({s.substr(p + 1, ne - p - 1), "", 0}); try { open_tag2(s, p, e, ra, empty); } catch (Bad& y) { this->at(y.at); if (empty) unbind(); throw; }
    }
    void open_tag2(const std::string& s, size_t p, size_t e, std::vector<Raw>& ra, bool empty) {
        std::string raw = tags.back().raw; auto dit = atts.find(raw); AttList* da = dit == atts.end() ? nullptr : &dit->second;
        std::vector<std::pair<std::string, std::string>> at; std::unordered_set<std::string> seen; seen.reserve(ra.size());
        auto add = [&](const std::string& n, const std::string& v) { if (ns && n == "xmlns") bind("", true, v); else if (ns && n.compare(0, 6, "xmlns:") == 0) bind(n.substr(6), false, v); else at.emplace_back(n, v); };
        for (auto& r : ra) {
            std::string n = s.substr(r.n, r.ne - r.n), v; if (!seen.insert(n).second) throw Bad{DUPLICATE, r.n};
            bool cd = true; if (da) if (auto d = da->find(n)) cd = d->cdata; value(s, r.v, r.ve, cd, v, false); add(n, v);
        }
        nspec = at.size() * 2; if (da) for (auto& d : da->all) if (d.has && seen.insert(d.name).second) add(d.name, d.value);
        if (ns) { for (auto& x : at) x.first = qualify(x.first, true); seen.clear(); if (at.size() > 1) for (auto& x : at) if (!seen.insert(x.first).second) throw Bad{DUPLICATE, ev}; }
        tags.back().shown = qualify(raw, false); V nm = name(tags.back().shown); if (specified && at.size() * 2 > nspec) at.resize(nspec / 2); bool none = true;
        if (h[H_START].set()) {
            none = false; V x; if (ordered) { std::vector<V> l; for (auto& y : at) { l.push_back(name(y.first)); l.push_back(str(y.second)); } x = list(std::move(l)); } else { x = dict(); for (auto& y : at) setitem(x, name(y.first), str(y.second)); }
            emit(H_START, nm, x);
        }
        if (empty) { if (h[H_END].set()) { if (!none) this->at(e); none = false; emit(H_END, nm); } if (none) dflt(s, p, e); unbind(); }
        else if (none) dflt(s, p, e);
    }
    void unbind() {
        size_t n = tags.back().binds; while (n--) { Bind o = binds.back(); binds.pop_back(); if (h[H_ENDNS].set()) emit(H_ENDNS, opt(!o.def, o.prefix)); bound[o.def ? "" : o.prefix] = {o.old, o.had}; } tags.pop_back();
    }
    // ---------- comments and processing instructions ----------
    static std::string lines(const std::string& s) { std::string o; for (size_t i = 0; i < s.size(); ++i) if (s[i] == '\r') { o += '\n'; if (i + 1 < s.size() && s[i + 1] == '\n') ++i; } else o += s[i]; return o; }
    void scan_comment(const std::string& s, size_t& p) const {             // p on "<!-"
        p += 3; if (look(s, p) != '-') throw Bad{INVALID, p}; ++p;
        for (;;) { if (look(s, p) == '-') { ++p; if (look(s, p) == '-') { ++p; if (look(s, p) != '>') throw Bad{INVALID, p}; ++p; return; } } else get(s, p); }
    }
    bool scan_pi(const std::string& s, size_t& p, size_t& ne) const {        // p on "<?"; true: it is <?xml ...?>
        p += 2; size_t a = p; scan_name(s, p, false); ne = p; std::string t = s.substr(a, p - a); bool x = false; if (ns && t.find(':') != std::string::npos) throw Bad{INVALID, a + t.find(':')};
        if (t.size() == 3) { std::string l; for (char c : t) l += (char)std::tolower(c); if (l == "xml") { if (t != "xml") throw Bad{INVALID, p}; x = true; } }
        if (s[p] == '?') { ++p; if (look(s, p) != '>') throw Bad{INVALID, p}; ++p; return x; } if (!blank(s[p])) throw Bad{INVALID, p};
        for (;;) if (look(s, p) == '?') { ++p; if (look(s, p) == '>') { ++p; return x; } } else get(s, p);
    }
    void comment(const std::string& s, size_t p, size_t e) { if (h[H_COMMENT].set()) emit(H_COMMENT, str(lines(s.substr(p + 4, e - p - 7)))); else dflt(s, p, e); }
    void instruction(const std::string& s, size_t p, size_t e, size_t ne) {
        if (!h[H_PI].set()) { dflt(s, p, e); return; } size_t q = ne; while (q < e - 2 && blank(s[q])) ++q; emit(H_PI, name(s.substr(p + 2, ne - p - 2)), str(lines(s.substr(q, e - 2 - q))));
    }
    // ---------- content ----------
    // Handles whole tokens from p on. last: nothing follows. Leaves p at the start of the unfinished token.
    void content(const std::string& s, size_t& p, bool last, size_t floor) {
        while (p < s.size()) {
            size_t q = p; at(p);
            if (st == CDATA && !depth_cdata_done(s, p, last)) return; if (p != q) continue; char c = s[p];
            if (c == '<') {
                char d = look(s, p + 1);
                if (d == '!') {
                    char e = look(s, p + 2); if (e == '-') { scan_comment(s, q); comment(s, p, q); p = q; continue; }
                    if (e != '[') throw Bad{INVALID, p + 2}; static const char K[] = "<![CDATA["; for (int i = 3; i < 9; ++i) if (look(s, p + i) != K[i]) throw Bad{INVALID, p + i};
                    if (h[H_CDATA].set()) emit(H_CDATA); else dflt(s, p, p + 9); p += 9; if (depth) { State o = st; st = CDATA; while (st == CDATA && p < s.size()) if (!depth_cdata_done(s, p, true)) throw Bad{UNCLOSED_CDATA, p}; if (st == CDATA) { st = o; throw Bad{UNCLOSED_CDATA, p}; } } else st = CDATA; continue;
                }
                if (d == '?') { size_t ne; bool x = scan_pi(s, q, ne); if (x) throw Bad{MISPLACED_PI, p}; instruction(s, p, q, ne); p = q; continue; }
                if (d == '/') {
                    q = p + 2; scan_name(s, q, true); size_t ne = q; while (blank(look(s, q))) ++q; if (s[q] != '>') throw Bad{INVALID, q}; ++q;
                    if (tags.size() == floor) throw Bad{ASYNC, p}; if (s.compare(p + 2, ne - p - 2, tags.back().raw)) throw Bad{MISMATCH, p + 2};
                    if (h[H_END].set()) emit(H_END, name(tags.back().shown)); else dflt(s, p, q); unbind(); p = q; if (tags.empty() && !child && !depth) { st = EPILOG; return; } continue;
                }
                size_t ne; std::vector<Raw> ra; bool empty = scan_tag(s, q, ne, ra); open_tag(s, p, q, ne, ra, empty); p = q; if (tags.empty() && !child && !depth) { st = EPILOG; return; } continue;
            }
            if (c == '&') {
                scan_ref(s, q); std::string r = s.substr(p, q - p);
                if (r[1] == '#') { std::string x = char_ref(r, p); if (h[H_CHARS].set()) chars(x); else dflt(s, p, q); p = q; continue; }
                std::string n = r.substr(1, r.size() - 2); if (auto d = predefined(n)) { if (h[H_CHARS].set()) chars(d); else dflt(s, p, q); p = q; continue; }
                auto it = ents.find(n);
                if (it == ents.end()) { if (!pe_refs || standalone) throw Bad{UNDEFINED, p}; if (h[H_SKIPPED].set()) emit(H_SKIPPED, str(n), V::Int(0)); else dflt(s, p, q); p = q; continue; }
                Entity& x = it->second; if (x.open) throw Bad{RECURSIVE, p}; if (!x.note.empty()) throw Bad{BINARY_REF, p};
                if (x.internal) {
                    if (!expand) { if (h[H_SKIPPED].set()) emit(H_SKIPPED, str(n), V::Int(0)); else dflt(s, p, q); p = q; continue; }
                    x.open = true; ++depth; struct Out { Parser& p; Entity& x; ~Out() { x.open = false; --p.depth; } }; { Out o{*this, x}; std::string t = x.text; grow(t.size()); size_t i = 0, fl = tags.size();
                        try { content(t, i, true, fl); } catch (Bad& y) { throw Bad{y.code, p}; } catch (More&) { throw Bad{t.size() - i && (t[i] & 0x80) ? PARTIAL : UNCLOSED, p}; } if (tags.size() != fl) throw Bad{ASYNC, p}; }
                }
                else if (h[H_EXTERNAL].set()) { x.open = true; V r; try { r = emit(H_EXTERNAL, str(context(n)), opt(has_base, xbase), str(x.sys), opt(x.has_pub, x.pub)); } catch (...) { x.open = false; throw; } x.open = false; if (!truth(r)) throw Bad{EXTERNAL, p}; }
                else dflt(s, p, q);
                p = q; continue;
            }
            if (c == '\n' || c == '\r') { if (c == '\r') { if (p + 1 == s.size() && !last) return; if (p + 1 < s.size() && s[p + 1] == '\n') ++q; } text(s, p, ++q); p = q; continue; }
            if (c == ']') { if (p + 1 == s.size() || (s[p + 1] == ']' && p + 2 == s.size())) { if (!last) return; } else if (s[p + 1] == ']' && s[p + 2] == '>') throw Bad{INVALID, p + 2}; }
            int bad = 0; size_t at_ = 0;
            size_t cut = 0; try { do { if (s[q] == ']' && q > p && (q + 1 >= s.size() || s[q + 1] == ']')) { if (q + 2 >= s.size()) break; if (s[q + 2] == '>') { cut = q + 2; break; } } get(s, q); } while (q < s.size() && s[q] != '<' && s[q] != '&' && s[q] != '\n' && s[q] != '\r'); }
            catch (Bad& y) { if (q == p) throw; bad = y.code; at_ = y.at; } catch (More&) { if (q == p) throw; }
            (void)bad; (void)at_; if (cut) throw Bad{INVALID, cut}; text(s, p, q); p = q;
        }
    }
    bool depth_cdata_done(const std::string& s, size_t& p, bool last) {      // one token of a CDATA section; false: wait for more
        if (p >= s.size()) return false; at(p); size_t q = p; char c = s[p];
        if (c == ']') { if (p + 1 >= s.size() || (s[p + 1] == ']' && p + 2 >= s.size())) { throw More(); } if (s[p + 1] == ']' && s[p + 2] == '>') { if (h[H_ENDCDATA].set()) emit(H_ENDCDATA); else dflt(s, p, p + 3); p += 3; st = CONTENT; return true; } }
        if (c == '\n' || c == '\r') { if (c == '\r') { if (p + 1 == s.size()) throw More(); if (s[p + 1] == '\n') ++q; } text(s, p, ++q); p = q; return true; }
        try { do get(s, q); while (q < s.size() && s[q] != ']' && s[q] != '\n' && s[q] != '\r'); } catch (Bad&) { if (q == p) throw; } catch (More&) { if (q == p) throw; } text(s, p, q); p = q; return true;
    }
    std::string context(const std::string& n) { std::string c; for (auto& x : bound) if (x.second.second) c += (c.empty() ? "" : "\f") + x.first + "=" + x.second.first; return c + (c.empty() ? "" : "\f") + n; }
    // ---------- prolog: tokens ----------
    enum TT { T_S, T_DECL, T_PI, T_XML, T_COMMENT, T_NAME, T_NMTOKEN, T_HASH, T_LIT, T_PEREF, T_PERCENT, T_OPEN, T_CLOSE, T_COMMA, T_OR, T_LB, T_RB, T_GT, T_INSTANCE, T_CONDITION, T_CONDEND };
    struct Tok { TT t; size_t a, e; char q = 0; size_t ne = 0; };
    Tok token(const std::string& s, size_t p, bool last) const {
        Tok t{T_S, p, p}; char c = look(s, p); auto after = [&](size_t i, const char* ok) { if (i >= s.size()) { if (!last) throw More(); return; } if (!blank(s[i]) && !std::strchr(ok, s[i])) throw Bad{INVALID, i}; };
        if (blank(c)) { while (t.e < s.size() && blank(s[t.e])) ++t.e; if (!last && t.e == s.size() && s[t.e - 1] == '\r') { if (--t.e == p) throw More(); } return t; }
        switch (c) {
            case '<': {
                char d = look(s, p + 1); if (d == '?') { t.t = scan_pi(s, t.e, t.ne) ? T_XML : T_PI; return t; }
                if (d == '!') {
                    char e = look(s, p + 2); if (e == '-') { t.t = T_COMMENT; scan_comment(s, t.e); return t; } if (e == '[') { t.t = T_CONDITION; t.e = p + 3; return t; } if (!std::isalpha((unsigned char)e) && e != '_' && (ns || e != ':')) throw Bad{INVALID, p + 2};
                    t.t = T_DECL; t.e = p + 3; for (;; ++t.e) { char x = look(s, t.e); if (blank(x)) return t; if (x == '%') { char y = look(s, t.e + 1); if (blank(y) || y == '%') throw Bad{INVALID, t.e}; return t; } if (!std::isalpha((unsigned char)x) && x != '_' && (ns || x != ':')) throw Bad{INVALID, t.e}; }
                }
                size_t i = p + 1; uint32_t x = get(s, i); if (name_start(x)) { t.t = T_INSTANCE; return t; } throw Bad{INVALID, p + 1};
            }
            case '"': case '\'': t.t = T_LIT; ++t.e; while (look(s, t.e) != c) get(s, t.e); ++t.e; after(t.e, ">%["); return t;
            case '%': { char d = look(s, p + 1); if (blank(d) || d == '%') { t.t = T_PERCENT; t.e = p + 1; return t; } t.t = T_PEREF; t.e = p + 1; scan_name(s, t.e, false); if (s[t.e] != ';') throw Bad{INVALID, t.e}; ++t.e; return t; }
            case ',': t.t = T_COMMA; ++t.e; return t; case '|': t.t = T_OR; ++t.e; return t; case '(': t.t = T_OPEN; ++t.e; return t; case '>': t.t = T_GT; ++t.e; return t; case '[': t.t = T_LB; ++t.e; return t;
            case ']': t.t = T_RB; ++t.e; if (t.e >= s.size() && !last) throw More(); if (t.e < s.size() && s[t.e] == ']') { if (t.e + 1 >= s.size()) throw More(); else if (s[t.e + 1] == '>') { t.t = T_CONDEND; t.e += 2; } } return t;
            case ')': t.t = T_CLOSE; ++t.e; if (t.e >= s.size()) { if (!last) throw More(); return t; } if (std::strchr("*+?", s[t.e])) { t.q = s[t.e++]; return t; } if (!blank(s[t.e]) && !std::strchr(">,|)", s[t.e])) throw Bad{INVALID, t.e}; return t;
            case '#': t.t = T_HASH; ++t.e; scan_name_end(s, t.e, last, true); return t;
        }
        size_t i = p; uint32_t x = get(s, i); if (!name_char(x)) throw Bad{INVALID, p}; t.t = name_start(x) ? T_NAME : T_NMTOKEN; t.e = i; bool colon = false;
        for (;;) {
            if (t.e >= s.size()) { if (!last) throw More(); return t; } i = t.e; x = get(s, i); if (!name_char(x)) break;
            if (ns && x == ':') { if (t.t == T_NAME) { if (colon) t.t = T_NMTOKEN; colon = true; size_t j = i; if (j < s.size()) { uint32_t y = get(s, j); if (!name_start(y)) t.t = T_NMTOKEN; } } } t.e = i;
        }
        if (blank((char)x) || x == '>' || x == ')' || x == ',' || x == '|' || x == '[' || x == '%') return t; if (x < 0x80 && std::strchr("*+?", (int)x)) { if (t.t == T_NMTOKEN) throw Bad{INVALID, t.e}; t.q = (char)x; ++t.e; return t; } throw Bad{INVALID, t.e};
    }
    void scan_name_end(const std::string& s, size_t& p, bool last, bool) const {
        size_t i = p; uint32_t x = get(s, i); if (!name_start(x)) throw Bad{INVALID, p}; p = i;
        for (;;) { if (p >= s.size()) { if (!last) throw More(); return; } i = p; x = get(s, i); if (!name_char(x)) break; p = i; } if (!blank((char)x) && !(x < 0x80 && std::strchr(")>%|", (int)x))) throw Bad{INVALID, p};
    }
    // ---------- prolog: declarations ----------
    typedef std::vector<Tok> Toks;
    static Bad wrong(const Tok& x) { return {x.t == T_PEREF ? PARAM_REF : SYNTAX, x.a}; }
    struct Reader {                                                       // the tokens of one declaration, white space aside
        Parser& ps; const std::string& s; Toks& t; size_t i = 0; bool quiet;                                 // quiet: a handler takes this declaration
        const Tok* next() { while (i < t.size() && t[i].t == T_S) { pass(t[i]); ++i; } if (i >= t.size()) return nullptr; return &t[i]; }
        void pass(const Tok& x) { if (!quiet) { ps.at(x.a); ps.dflt(s, x.a, x.e); } }
        std::string text(const Tok& x) const { return s.substr(x.a, x.e - x.a - (x.q ? 1 : 0)); }
        std::string lit(const Tok& x) const { return s.substr(x.a + 1, x.e - x.a - 2); }
        void take() { pass(t[i]); ++i; }
        void take(bool q) { bool o = quiet; quiet = q; take(); quiet = o; }
        const Tok& want(bool ok) { auto x = next(); if (!x) throw More(); if (!ok) throw wrong(*x); return *x; }
        const Tok& need(TT k) { auto x = next(); if (!x) throw More(); if (x->t != k) throw wrong(*x); return *x; }
        const Tok& id() { auto& x = need(T_NAME); if (x.q || (ps.ns && text(x).find(':') != std::string::npos)) throw wrong(x); return x; }          // a name without prefix
        const Tok& qid() { auto& x = need(T_NAME); if (x.q) throw wrong(x); return x; }
        bool is(TT k) { auto x = next(); if (!x) throw More(); return x->t == k; }
        bool word(const char* w) { auto x = next(); if (!x) throw More(); return x->t == T_NAME && text(*x) == w; }
    };
    static std::string public_id(const std::string& s, size_t at) {
        std::string o; for (size_t i = 0; i < s.size(); ++i) { unsigned char c = s[i]; if (blank((char)c)) { if (!o.empty() && o.back() != ' ') o += ' '; } else if (std::isalnum(c) || std::strchr("-'()+,./:=?;!*#@$_%", c)) o += (char)c; else throw Bad{PUBLIC_ID, at + i + 1}; }
        if (!o.empty() && o.back() == ' ') o.pop_back(); return o;
    }
    Bad entity_value(const std::string& s, size_t p, size_t e, std::string& o) const {      // `o`: what comes before the mistake, if there is one
        while (p < e) {
            size_t a = p; try {
                if (s[p] == '&') { size_t q = p; scan_ref(s, q); if (q > e) return {INVALID, a}; std::string r = s.substr(p, q - p); o += r[1] == '#' ? char_ref(r, a) : r; p = q; }
                else if (s[p] == '%') { size_t q = p + 1; if (q >= e) return {INVALID, a}; scan_name(s, q, false); if (s[q] != ';') return {INVALID, q}; return {PARAM_REF, a}; }
                else if (s[p] == '\r') { o += '\n'; if (++p < e && s[p] == '\n') ++p; } else o += s[p++];
            } catch (Bad& y) { return y.at >= e ? Bad{INVALID, a} : y; } catch (More&) { return {INVALID, a}; }
        } return {0, 0};
    }
    static int quant(char q) { return q == '?' ? 1 : q == '*' ? 2 : q == '+' ? 3 : 0; }
    V group(Reader& r, int deep) {                                          // after '('
        std::vector<V> kids; char how = 0; if (deep == 0 && r.is(T_HASH)) {
            auto& x = *r.next(); if (r.text(x) != "#PCDATA") throw wrong(x); r.take(); bool any = false;
            for (;;) { auto& y = *(r.next() ? r.next() : throw More()); if (y.t == T_CLOSE) { if (any ? y.q != '*' : y.q && y.q != '*') throw wrong(y); at(y.a); V v = tuple({V::Int(3), V::Int(quant(y.q)), V::Nil(), tuple(std::move(kids))}); r.take(); return v; }
                if (y.t != T_OR) throw wrong(y); r.take(); auto& z = r.need(T_NAME); if (z.q) throw wrong(z); kids.push_back(tuple({V::Int(4), V::Int(0), name(r.text(z)), tuple({})})); r.take(); any = true; }
        }
        for (;;) {
            auto x = r.next(); if (!x) throw More(); if (x->t == T_OPEN) { r.take(); kids.push_back(group(r, deep + 1)); } else if (x->t == T_NAME) { kids.push_back(tuple({V::Int(4), V::Int(quant(x->q)), name(r.text(*x)), tuple({})})); r.take(); } else throw wrong(*x);
            x = r.next(); if (!x) throw More(); if (x->t == T_CLOSE) { at(x->a); V v = tuple({V::Int(how == '|' ? 5 : 6), V::Int(quant(x->q)), V::Nil(), tuple(std::move(kids))}); r.take(); return v; }
            char c = x->t == T_OR ? '|' : x->t == T_COMMA ? ',' : 0; if (!c || (how && how != c)) throw wrong(*x); r.take(r.quiet && (c == ',' || !how)); how = c;
        }
    }
    void external(Reader& r, std::string& sys, bool& hs, std::string& pub, bool& hp, bool pub_only, bool q) {
        if (r.word("SYSTEM")) { r.take(); auto& x = r.need(T_LIT); sys = r.lit(x); hs = true; at(x.a); r.take(q); }
        else if (r.word("PUBLIC")) { r.take(); auto& x = r.need(T_LIT); pub = public_id(r.lit(x), x.a); hp = true; r.take(q); if (pub_only && r.is(T_GT)) return; auto& y = r.need(T_LIT); sys = r.lit(y); hs = true; at(y.a); r.take(q); }
        else throw wrong(*r.next());
    }
    void declaration(const std::string& s, Toks& t) {
        std::string k = s.substr(t[0].a + 2, t[0].e - t[0].a - 2); Reader r{*this, s, t, 0, false}; V none;
        if (k == "ELEMENT") {
            r.quiet = h[H_ELEMENT].set(); r.take(); std::string n = r.text(r.qid()); r.take(); V m;
            if (r.word("EMPTY")) { m = tuple({V::Int(1), V::Int(0), V::Nil(), tuple({})}); at(r.next()->a); r.take(); } else if (r.word("ANY")) { m = tuple({V::Int(2), V::Int(0), V::Nil(), tuple({})}); at(r.next()->a); r.take(); } else { r.need(T_OPEN); r.take(); m = group(r, 0); }
            if (h[H_ELEMENT].set()) emit(H_ELEMENT, name(n), m); r.need(T_GT); at(r.next()->a); r.take();
        }
        else if (k == "ATTLIST") {
            r.quiet = h[H_ATTLIST].set() && keep; r.take(); std::string n = r.text(r.qid()); r.take();
            while (!r.is(T_GT)) {
                Att x; x.name = r.text(r.qid()); r.take(); std::string ty; auto y = r.next(); if (!y) throw More(); static const std::set<std::string> TY{"CDATA", "ID", "IDREF", "IDREFS", "ENTITY", "ENTITIES", "NMTOKEN", "NMTOKENS"};
                if (y->t == T_NAME && TY.count(r.text(*y))) { ty = r.text(*y); r.take(); }
                else {
                    if (r.word("NOTATION")) { ty = "NOTATION"; r.take(); } r.need(T_OPEN); r.take(); std::string g = "(";
                    for (;;) { auto& z = r.want(r.is(T_NAME) || (ty.compare(0, 8, "NOTATION") && r.is(T_NMTOKEN))); if (z.q) throw wrong(z); g += r.text(z); r.take(); if (r.is(T_CLOSE)) { if (r.next()->q) throw wrong(*r.next()); r.take(); break; } r.need(T_OR); r.take(); g += "|"; } ty += g + ")";
                }
                x.cdata = ty == "CDATA"; bool req = false; y = r.next(); if (!y) throw More();
                auto dv = [&](const Tok& z) { try { value(s, z.a + 1, z.e - 1, x.cdata, x.value, false); } catch (More&) { throw Bad{INVALID, z.a}; } for (size_t i = z.a + 1; i < z.e - 1; ++i) if (s[i] == '<') throw Bad{INVALID, i}; x.has = true; };
                if (y->t == T_HASH) { std::string w = r.text(*y); if (w == "#REQUIRED") req = true; else if (w == "#FIXED") { r.take(); y = &r.need(T_LIT); dv(*y); req = true; } else if (w != "#IMPLIED") throw wrong(*y); }
                else dv(r.need(T_LIT)); size_t ya = y->a;
                if (keep) { atts[n].add(x); at(ya); if (h[H_ATTLIST].set()) emit(H_ATTLIST, name(n), name(x.name), str(ty), opt(x.has, x.value), V::Int(req)); } r.take();
            }
            at(r.next()->a); r.take();
        }
        else if (k == "ENTITY") {
            bool hq = h[H_ENTITY].set() && keep; r.quiet = hq; r.take(); bool pe = r.is(T_PERCENT); if (pe) r.take(); std::string n = r.text(r.id()); Entity x; bool hs = false; auto& m = pe ? pents : ents; bool fresh = keep && !m.count(n) && !(!pe && predefined(n)); r.take(hq && fresh);
            auto tell = [&] { if (fresh && h[H_ENTITY].set()) { bool in = x.internal; emit(H_ENTITY, str(n), V::Int(pe), in ? str(x.text) : V::Nil(), opt(has_base, xbase), opt(!in, x.sys), opt(x.has_pub, x.pub), opt(!x.note.empty(), x.note)); } };
            if (r.is(T_LIT)) { auto& l = *r.next(); Bad y{0, 0}; if (keep) y = entity_value(s, l.a + 1, l.e - 1, x.text); x.internal = true; at(y.code ? y.at : l.a); if (fresh) m[n] = x; tell(); if (y.code) throw y; r.take(fresh && r.quiet); r.need(T_GT); at(r.next()->a); r.take(); }
            else {
                external(r, x.sys, hs, x.pub, x.has_pub, false, hq && fresh);
                if (!pe && r.word("NDATA")) { r.take(); auto& z = r.id(); x.note = r.text(z); at(z.a); if (fresh) m[n] = x; if (fresh && h[H_UNPARSED].set()) emit(H_UNPARSED, str(n), opt(has_base, xbase), str(x.sys), opt(x.has_pub, x.pub), str(x.note)); else tell(); r.take(fresh && (hq || h[H_UNPARSED].set())); r.need(T_GT); at(r.next()->a); r.take(); }
                else { auto& z = r.need(T_GT); at(z.a); if (fresh) m[n] = x; tell(); r.take(hq && fresh); }
            }
        }
        else if (k == "NOTATION") {
            r.quiet = h[H_NOTATION].set(); r.take(); std::string n = r.text(r.id()); r.take(); std::string sy, pu; bool hs = false, hp = false; external(r, sy, hs, pu, hp, true, r.quiet); if (!hs) at(r.need(T_GT).a);
            if (h[H_NOTATION].set()) emit(H_NOTATION, str(n), opt(has_base, xbase), opt(hs, sy), opt(hp, pu)); r.need(T_GT); at(r.next()->a); r.take();
        }
        else throw Bad{SYNTAX, t[0].a};
    }
    // Reads the tokens from p up to one of the kind `end` (or `end2`) and gives them to `use`, which throws More if it wants another one.
    // A declaration cut short is tried without handlers: if the grammar is already broken, or nothing follows, its tokens count.
    template <class F> void with_tokens(const std::string& s, size_t& p, bool last, TT end, TT end2, F use) {
        Toks t; size_t q = p; Bad bad{0, 0};
        try { do { t.push_back(token(s, q, last)); q = t.back().e; } while (t.back().t != end && t.back().t != end2 && t.back().t != T_INSTANCE); } catch (More&) { bad = {-1, q}; } catch (Bad& y) { bad = y; }
        if (!bad.code) { use(*this, t); p = q; return; }
        if (bad.code < 0 && !last) {
            Parser c = *this; for (auto& x : c.h) x = V(); try { use(c, t); } catch (More&) { throw; } catch (Bad&) {} catch (PyExc&) {}
        }
        if (t.empty() && bad.code < 0) throw More();
        try { use(*this, t); } catch (More&) { if (bad.code > 0) throw bad; if (q >= s.size()) throw Bad{NO_ELEMENTS, q}; throw Bad{(s[q] & 0x80) ? PARTIAL : UNCLOSED, q}; }
        throw bad.code > 0 ? bad : Bad{SYNTAX, q};
    }
    void start_doctype(bool subset) { if (h[H_DOCTYPE].set()) emit(H_DOCTYPE, name(doctype), opt(has_sys, dsys), opt(has_pub, dpub), V::Int(subset)); }
    void end_doctype() {
        if (has_sys && pe_mode && h[H_EXTERNAL].set() && !(pe_mode == 1 && standalone)) { V r = emit(H_EXTERNAL, V::Nil(), opt(has_base, xbase), str(dsys), opt(has_pub, dpub)); if (!truth(r)) throw Bad{EXTERNAL, ev}; }
        else if (has_sys && !standalone && h[H_STANDALONE].set() && !truth(emit(H_STANDALONE))) throw Bad{NOT_STANDALONE, ev};
        if (h[H_ENDDOCTYPE].set()) emit(H_ENDDOCTYPE);
    }
    void xml_decl(const std::string& s, const Tok& t) {
        size_t p = t.a + 5, e = t.e - 2; std::string v, en; bool hv = false, he = false; int sa = -1, stage = 0;
        for (;;) {
            size_t w = p; while (p < e && blank(s[p])) ++p; if (p == e) break; if (p == w) throw Bad{BAD_DECL, p}; size_t a = p; while (p < e && s[p] != '=' && !blank(s[p]) && !(s[p] & 0x80)) ++p; if (p == a) throw Bad{BAD_DECL, p}; std::string n = s.substr(a, p - a); while (p < e && blank(s[p])) ++p; if (p >= e || s[p] != '=') throw Bad{BAD_DECL, p}; ++p; while (p < e && blank(s[p])) ++p;
            char q = p < e ? s[p] : 0; if (q != '"' && q != '\'') throw Bad{BAD_DECL, p}; size_t b0 = ++p; while (p < e && s[p] != q) { unsigned char c = s[p]; if (!std::isalnum(c) && c != '.' && c != '-' && c != '_') throw Bad{BAD_DECL, p}; ++p; } if (p >= e) throw Bad{BAD_DECL, p}; std::string x = s.substr(b0, p - b0); ++p;
            if (n == "version" && stage == 0) { v = x; hv = true; stage = 1; } else if (n == "encoding" && stage == 1) { if (x.empty() || !std::isalpha((unsigned char)x[0])) throw Bad{BAD_DECL, b0}; en = x; he = true; stage = 2; } else if (n == "standalone" && (stage == 1 || stage == 2)) { if (x != "yes" && x != "no") throw Bad{BAD_DECL, b0}; sa = x == "yes"; stage = 3; } else throw Bad{BAD_DECL, a};
        }
        if (!hv) throw Bad{BAD_DECL, e}; if (sa == 1) { standalone = true; if (pe_mode == 1) pe_mode = 0; }
        if (h[H_DECL].set()) emit(H_DECL, str(v), opt(he, en), V::Int(sa)); else dflt(s, t.a, t.e);
        if (he && !enc_given) {
            std::string u; for (char c : en) u += (char)std::toupper(c); if (u == "UTF-8") { if (wide) throw Bad{WRONG_ENC, ev}; } else if (u.compare(0, 6, "UTF-16") == 0) { if (!wide) throw Bad{WRONG_ENC, ev}; }
            else if (wide) throw Bad{WRONG_ENC, ev}; else { set_table(en); std::string rest = b.substr(t.e); b.resize(t.e); add(rest); }
        }
    }
    void set_table(const std::string& n) {
        V r = callv(find_table, str(n)); if (r.none()) throw Bad{UNKNOWN_ENC, ev}; table.clear(); for (auto& c : to_vec(r)) { std::string s = data(c); table.push_back(s == "\xEF\xBF\xBD" ? "\xFF" : s); }
    }
    // The tokens before and after the element, and between [ and ].
    void prolog(bool last) {
        for (;;) {
            if (st == CONTENT || st == CDATA) return; if (pos >= b.size()) return; at(pos);
            if (st == START) { if (!wide && !b.compare(pos, 3, "\xEF\xBB\xBF")) { pos += 3; at(pos); st = START; if (pos >= b.size()) return; } else if (!last && b.size() - pos < 3 && !std::string("\xEF\xBB\xBF").compare(0, b.size() - pos, b, pos, 3)) return; }
            Tok t = token(b, pos, last);
            if (t.t == T_XML) { if (st != START) throw Bad{MISPLACED_PI, pos}; st = PROLOG; xml_decl(b, t); pos = t.e; continue; } if (st == START) st = PROLOG;
            if (t.t == T_S) { dflt(b, t.a, t.e); pos = t.e; continue; } if (t.t == T_COMMENT) { comment(b, t.a, t.e); pos = t.e; continue; } if (t.t == T_PI) { instruction(b, t.a, t.e, t.ne); pos = t.e; continue; }
            if (st == EPILOG) throw Bad{JUNK, pos};
            if (st == PROLOG) {
                if (t.t == T_INSTANCE) { st = CONTENT; return; } if (t.t != T_DECL || !doctype.empty() || b.compare(t.a, t.e - t.a, "<!DOCTYPE")) throw Bad{SYNTAX, pos};
                with_tokens(b, pos, last, T_GT, T_LB, [&](Parser& me, Toks& ts) {
                    Reader r{me, b, ts, 0, me.h[H_DOCTYPE].set()}; r.take(); auto& n = r.need(T_NAME); if (n.q) throw wrong(n); me.doctype = r.text(n); r.take(); if (!r.is(T_LB) && !r.is(T_GT)) { me.external(r, me.dsys, me.has_sys, me.dpub, me.has_pub, false, r.quiet); me.pe_refs = true; }
                    auto& e = r.want(r.is(T_LB) || r.is(T_GT)); me.at(e.a); bool sub = e.t == T_LB; me.start_doctype(sub); if (!sub) { r.quiet = r.quiet || me.h[H_ENDDOCTYPE].set(); me.end_doctype(); } r.take(); if (sub) me.st = SUBSET; });
                continue;
            }
            if (t.t == T_RB) {
                with_tokens(b, pos, last, T_GT, T_GT, [&](Parser& me, Toks& ts) { Reader r{me, b, ts, 0, false}; r.take(me.h[H_DOCTYPE].set()); r.quiet = me.h[H_DOCTYPE].set(); auto& g = r.need(T_GT); me.at(g.a); me.end_doctype(); r.take(me.h[H_ENDDOCTYPE].set()); me.st = PROLOG; });
                continue;
            }
            subset_token(b, pos, t, last);
        }
    }
    void subset_token(const std::string& s, size_t& p, const Tok& t, bool last) {
        if (t.t == T_PEREF) {
            std::string n = s.substr(t.a + 1, t.e - t.a - 2); pe_refs = true; auto it = pents.find(n);
            if (!pe_mode) { keep = standalone; dflt(s, t.a, t.e); }
            else if (it == pents.end()) { if (standalone) throw Bad{UNDEFINED, t.a}; keep = standalone; if (h[H_SKIPPED].set()) emit(H_SKIPPED, str(n), V::Int(1)); else dflt(s, t.a, t.e); }
            else if (it->second.open) throw Bad{RECURSIVE, t.a};
            else if (it->second.internal) {
                it->second.open = true; std::string x = " " + it->second.text + " "; grow(x.size()); ++depth;
                try { size_t q = 0; while (q < x.size()) { Tok u = token(x, q, true); if (u.t == T_S) q = u.e; else if (u.t == T_COMMENT) { comment(x, u.a, u.e); q = u.e; } else if (u.t == T_PI) { instruction(x, u.a, u.e, u.ne); q = u.e; } else subset_token(x, q, u, true); } }
                catch (Bad& y) { --depth; it->second.open = false; throw Bad{y.code, t.a}; } catch (More&) { --depth; it->second.open = false; throw Bad{UNCLOSED, t.a}; } catch (...) { --depth; it->second.open = false; throw; } --depth; it->second.open = false;
            }
            else if (h[H_EXTERNAL].set()) { V r = emit(H_EXTERNAL, V::Nil(), opt(has_base, xbase), str(it->second.sys), opt(it->second.has_pub, it->second.pub)); if (!truth(r)) throw Bad{EXTERNAL, t.a}; keep = standalone; } else { keep = standalone; dflt(s, t.a, t.e); }
            p = t.e; return;
        }
        if (t.t != T_DECL) throw wrong(t); with_tokens(s, p, last, T_GT, T_GT, [&](Parser& me, Toks& ts) { me.declaration(s, ts); });
    }
    // ---------- input ----------
    void add(const std::string& s) {
        if (wide) {
            rawrest += s; size_t i = 0; auto u = [&](size_t k) { unsigned char x = rawrest[k], y = rawrest[k + 1]; return (uint32_t)(wide == 1 ? x | y << 8 : x << 8 | y); };
            while (i + 1 < rawrest.size()) { uint32_t c = u(i); if (c >= 0xD800 && c < 0xDC00) { if (i + 3 >= rawrest.size()) break; uint32_t d = u(i + 2); c = 0x10000 + ((c - 0xD800) << 10) + (d - 0xDC00); i += 2; } i += 2; put(b, c); } rawrest.erase(0, i);
        }
        else if (!table.empty()) for (unsigned char c : s) b += table[c]; else b += s;
    }
    // A token that arrives in many pieces is not read again at each of them: as in expat, only once twice as much is there, or if expat's
    // buffer would have to grow. The size of that buffer, which this parser does not have, decides when events are reported.
    bool defer = true; int64_t before = 0, cap = 0, from = 0, to = 0;
    void room(int64_t n) {
        if (cap && n <= cap - to) return; int64_t keep = std::min<int64_t>(from, 1024), need = n + (to - from) + keep;
        if (need <= cap) { if (keep < from) { to -= from - keep; from = keep; } return; }
        int64_t size = cap ? cap : 1024; do size *= 2; while (size < need); cap = size; to = to - from + keep; from = keep;
    }
    bool wait(int64_t n) const { return defer && to - from < 2 * before && n <= cap - to + std::max<int64_t>(from - 1024, 0); }
    int parse(const std::string& s, bool text_, bool last) {
        if (st == DONE) { return FINISHED; } direct += s.size(); room((int64_t)s.size()); to += (int64_t)s.size();
        if (text_ && !enc_given) { enc_given = true; enc = "utf-8"; table.clear(); }
        if (st == START && !child && !base && b.empty() && !enc_given && !wide && table.empty()) {
            rawrest += s; if (rawrest.size() < 2 && !last) { before = to - from; return 0; } std::string r; r.swap(rawrest); unsigned char x = r.size() > 1 ? r[0] : 1, y = r.size() > 1 ? r[1] : 1;
            if (x == 0xFF && y == 0xFE) { wide = 1; r.erase(0, 2); } else if (x == 0xFE && y == 0xFF) { wide = 2; r.erase(0, 2); } else if (x == '<' && y == 0) wide = 1; else if (x == 0 && y == '<') wide = 2; if (x >= 0xFE && wide) { base = 2; col = 1; } add(r);
        }
        else add(s);
        if (!last && wait((int64_t)s.size())) return 0; size_t was = pos; int64_t had = to - from;
        int code = 0; size_t at_ = 0;
        try {
            try {
                if (st == START && enc_given && !enc.empty() && !text_ && table.empty() && !wide) { std::string u; for (char c : enc) u += (char)std::toupper(c); if (u != "UTF-8") { if (u.compare(0, 6, "UTF-16") == 0) { wide = u == "UTF-16BE" ? 2 : 1; std::string r; r.swap(b); if (r.size() > 1 && (unsigned char)r[0] == 0xFF && (unsigned char)r[1] == 0xFE) r.erase(0, 2); else if (r.size() > 1 && (unsigned char)r[0] == 0xFE && (unsigned char)r[1] == 0xFF) { r.erase(0, 2); wide = 2; } add(r); } else { set_table(enc); std::string r; r.swap(b); add(r); } } }
                for (;;) { State o = st; size_t p0 = pos; if (st == CONTENT || st == CDATA) content(b, pos, last, 0); else prolog(last); if (pos >= b.size() || (st == o && pos == p0)) break; }
                if (last && pos >= b.size()) { at(pos); if (st == CDATA) throw Bad{UNCLOSED_CDATA, pos}; if (st == CONTENT ? !child || !tags.empty() : st != EPILOG) throw Bad{child ? ASYNC : NO_ELEMENTS, pos}; }
            } catch (More&) { if (last) { unsigned char c = pos < b.size() ? b[pos] : 0; throw Bad{st == CDATA ? UNCLOSED_CDATA : (c & 0x80) ? PARTIAL : UNCLOSED, pos}; } }
        } catch (Bad& e) { code = e.code; at_ = e.at; }
        if (code) { ev = at_; place(ev); st = DONE; err = code; return code; }
        before = pos == was ? had : 0; from = to - units(pos, b.size());
        flush(); if (last) { place(b.size()); ev = b.size(); st = DONE; return 0; }
        if (pos > (1u << 16) || pos == b.size()) { place(pos); base += units(0, pos); b.erase(0, pos); lp = 0; ev = 0; pos = 0; } return 0;
    }
};
Parser* P(const V& v) { return get<Parser*>(v); }
}
V mod_xml() {
    V m = new_module("_xml", {});
    def(m, "new", FN {                              // (encoding or None, separator or None, encoding name -> table)
        auto p = new Parser; V r = handle<Parser*>(p, [](Parser* x) { delete x; }); if (!a[0].none()) { p->enc = data(a[0]); p->enc_given = true; } if (!a[1].none()) { p->ns = true; p->sep = data(a[1]); } p->find_table = a[2]; return r; });
    def(m, "set", FN { Parser* p = P(a[0]); int k = (int)integer(a[1]); p->flush(); V old = p->h[k]; p->h[k] = a[2].none() ? V() : a[2]; if (k == H_DEFAULT) p->expand = truth(a[3]); return V::Nil(); });
    def(m, "option", FN {
        Parser* p = P(a[0]); std::string n = data(a[1]); if (n == "ordered_attributes") p->ordered = truth(a[2]); else if (n == "specified_attributes") p->specified = truth(a[2]); else if (n == "namespace_prefixes") p->triplets = truth(a[2]);
        else if (n == "buffer_text") { p->flush(); p->buffered = truth(a[2]); } else if (n == "buffer_size") { p->flush(); p->buffer_size = (size_t)integer(a[2]); } else if (n == "base") { p->has_base = !a[2].none(); if (p->has_base) p->xbase = data(a[2]); } else if (n == "defer") p->defer = truth(a[2]); else if (n == "pe") p->pe_mode = (int)integer(a[2]); return V::Nil(); });
    def(m, "parse", FN {                            // (parser, data, last) -> error code
        Parser* p = P(a[0]); if (p->busy) raise(E_RuntimeError, "the parser cannot be used from its own handlers"); struct Busy { bool& b; Busy(bool& x) : b(x) { b = true; } ~Busy() { b = false; } } g(p->busy);
        try {
            std::string s = data(a[1]); bool t = a[1].is(K_STR), last = truth(a[2]); const size_t most = 1 << 20; if (s.size() <= most) return V::Int(p->parse(s, t, last));
            size_t i = 0; for (; s.size() - i > most; i += most) if (int e = p->parse(s.substr(i, most), t, false)) return V::Int(e); return V::Int(p->parse(s.substr(i), t, last)); } catch (...) { p->st = Parser::DONE; p->pending.clear(); for (auto& x : p->h) x = V(); throw; } });
    def(m, "where", FN { Parser* p = P(a[0]); p->place(p->ev); return tuple({V::Int(p->line), V::Int(p->col), V::Int((int64_t)p->base + p->units(0, p->ev))}); });
    def(m, "used", FN { return V::Int((int64_t)P(a[0])->pending.size()); }); def(m, "nspec", FN { return V::Int((int64_t)P(a[0])->nspec); });
    def(m, "context", FN { Parser* p = P(a[0]); size_t e = p->pos; return p->busy ? bytes(p->b.substr(0, e)) : V::Nil(); });
    def(m, "child", FN {                            // (parser, new parser, context): for an external entity
        Parser *p = P(a[0]), *c = P(a[1]); c->child = true; c->st = Parser::CONTENT; c->ns = p->ns; c->defer = p->defer; c->sep = p->sep; c->bound = p->bound; c->ents = p->ents; c->pents = p->pents; c->atts = p->atts; c->pe_refs = p->pe_refs; c->standalone = p->standalone; c->expand = p->expand; c->triplets = p->triplets; for (int i = 0; i < H_COUNT; ++i) c->h[i] = p->h[i]; return V::Nil(); });
    return m;
}
}
