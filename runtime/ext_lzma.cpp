// _lzmart: liblzma streams as opaque handles. pylib/_lzma.py builds the module and checks the arguments.
#ifdef _WIN32
#define LZMA_API_STATIC
#endif
#include "viper_ext.hpp"
#include <lzma.h>
namespace vp {
using namespace ext;
struct Xz { lzma_stream s = LZMA_STREAM_INIT; int check = 16; std::mutex m; };
static void xz_free(Xz* x) { lzma_end(&x->s); delete x; }
// A filter arrives as (id, start_offset or dist or None) or (id, preset, dict_size, lc, lp, pb, mode, nice_len, mf, depth), None where nothing was said.
struct Chain {
    lzma_filter f[LZMA_FILTERS_MAX + 1]; lzma_options_lzma l[LZMA_FILTERS_MAX]; lzma_options_delta d[LZMA_FILTERS_MAX]; lzma_options_bcj b[LZMA_FILTERS_MAX]; int n = 0;
    explicit Chain(const V& v) {
        for (auto& t : to_vec(v)) {
            auto x = to_vec(t); auto& o = f[n]; o.id = (lzma_vli)integer(x[0]); o.options = nullptr;
            if (o.id == LZMA_FILTER_LZMA1 || o.id == LZMA_FILTER_LZMA2) {
                auto& p = l[n]; if (lzma_lzma_preset(&p, (uint32_t)integer(x[1]))) { bad = (uint32_t)integer(x[1]); failed = true; }
                auto set = [&](int i, uint32_t& to) { if (!x[i].none()) to = (uint32_t)integer(x[i]); };
                set(2, p.dict_size); set(3, p.lc); set(4, p.lp); set(5, p.pb); if (!x[6].none()) p.mode = (lzma_mode)integer(x[6]); set(7, p.nice_len); if (!x[8].none()) p.mf = (lzma_match_finder)integer(x[8]); set(9, p.depth); o.options = &p;
            } else if (o.id == LZMA_FILTER_DELTA) { d[n] = {}; d[n].type = LZMA_DELTA_TYPE_BYTE; d[n].dist = x[1].none() ? 1 : (uint32_t)integer(x[1]); o.options = &d[n]; }
            else { b[n] = {}; if (!x[1].none()) b[n].start_offset = (uint32_t)integer(x[1]); o.options = &b[n]; }
            ++n;
        }
        f[n].id = LZMA_VLI_UNKNOWN; f[n].options = nullptr;
    }
    bool failed = false; uint32_t bad = 0;
};
static V opened(Xz* x, lzma_ret r) { if (r != LZMA_OK) { xz_free(x); return V::Int(r); } return handle<Xz*>(x, xz_free); }
#define FN [](const Args& a) -> V
V mod_lzmart() {
    V m = new_module("_lzmart", {});
    // Failures are returned as codes, -1 for a wrong preset. encoder(format, check, preset, filters or None), decoder(format, memlimit or None, filters)
    def(m, "encoder", FN {
        int kind = (int)integer(a[0]); auto check = (lzma_check)integer(a[1]); auto preset = (uint32_t)integer(a[2]); auto x = new Xz;
        if (a[3].none()) { if (kind == 1) return opened(x, lzma_easy_encoder(&x->s, preset, check)); lzma_options_lzma o; if (lzma_lzma_preset(&o, preset)) { delete x; return V::Int(-1); } return opened(x, lzma_alone_encoder(&x->s, &o)); }
        Chain c(a[3]); if (c.failed) { delete x; return V::Int(-1); }
        return opened(x, kind == 1 ? lzma_stream_encoder(&x->s, c.f, check) : kind == 2 ? lzma_alone_encoder(&x->s, &c.l[0]) : lzma_raw_encoder(&x->s, c.f)); });
    def(m, "decoder", FN {
        int kind = (int)integer(a[0]); uint64_t limit = a[1].none() ? UINT64_MAX : (uint64_t)integer(a[1]); uint32_t tell = LZMA_TELL_ANY_CHECK | LZMA_TELL_NO_CHECK; auto x = new Xz;
        if (kind == 0) return opened(x, lzma_auto_decoder(&x->s, limit, tell)); if (kind == 1) return opened(x, lzma_stream_decoder(&x->s, limit, tell)); x->check = LZMA_CHECK_NONE;
        if (kind == 2) return opened(x, lzma_alone_decoder(&x->s, limit)); Chain c(a[2]); if (c.failed) { delete x; return V::Int(-1); } return opened(x, lzma_raw_decoder(&x->s, c.f)); });
    // run(handle, data, finish, max_length) -> (code, output, unread input, room left in the output, check); max_length < 0: no limit
    def(m, "run", FN {
        Xz* x = get<Xz*>(a[0]); V keep = a[0]; std::string in = data(a[1]), out, buf(1 << 16, 0); auto action = truth(a[2]) ? LZMA_FINISH : LZMA_RUN; int64_t max = integer(a[3]); bool room = true; lzma_ret r = LZMA_OK;
        Exclusive only(x->m); x->s.next_in = (const uint8_t*)in.data(); x->s.avail_in = in.size();
        { Unlocked u;
            for (;;) {
                size_t n = max < 0 ? buf.size() : std::min<size_t>(buf.size(), (size_t)max - out.size()); if (!n) { room = false; break; }
                x->s.next_out = (uint8_t*)&buf[0]; x->s.avail_out = n; r = lzma_code(&x->s, action); out.append(buf, 0, n - x->s.avail_out);
                if (r == LZMA_GET_CHECK || r == LZMA_NO_CHECK) { x->check = lzma_get_check(&x->s); r = LZMA_OK; continue; }
                if (r == LZMA_BUF_ERROR) { r = LZMA_OK; break; } if (r != LZMA_OK) break;
                if (x->s.avail_out && !x->s.avail_in && action == LZMA_RUN) break;
            } }
        std::string rest((const char*)x->s.next_in, x->s.avail_in); x->s.next_in = nullptr; x->s.avail_in = 0;
        return tuple({V::Int(r), bytes(out), bytes(rest), V::Bool(room), V::Int(x->check)}); });
    def(m, "check_supported", FN { return V::Bool(lzma_check_is_supported((lzma_check)integer(a[0]))); });
    def(m, "encode_properties", FN { Chain c(a[0]); if (c.failed) return V::Int(-1); uint32_t n; lzma_ret r = lzma_properties_size(&n, &c.f[0]); if (r != LZMA_OK) return V::Int(r); std::string s(n, 0); r = lzma_properties_encode(&c.f[0], (uint8_t*)&s[0]); if (r != LZMA_OK) return V::Int(r); return bytes(s); });
    // -> the numbers of the filter, None if it has no options
    def(m, "decode_properties", FN {
        lzma_filter f; f.id = (lzma_vli)integer(a[0]); f.options = nullptr; std::string s = data(a[1]); lzma_ret r = lzma_properties_decode(&f, nullptr, (const uint8_t*)s.data(), s.size()); if (r != LZMA_OK) return V::Int(r); if (!f.options) return V::Nil(); V t;
        if (f.id == LZMA_FILTER_LZMA1 || f.id == LZMA_FILTER_LZMA2) { auto o = (lzma_options_lzma*)f.options; t = tuple({V::Int(o->dict_size), V::Int(o->lc), V::Int(o->lp), V::Int(o->pb)}); }
        else t = tuple({V::Int(f.id == LZMA_FILTER_DELTA ? ((lzma_options_delta*)f.options)->dist : ((lzma_options_bcj*)f.options)->start_offset)});
        std::free(f.options); return t; });
    return m;
}
}
