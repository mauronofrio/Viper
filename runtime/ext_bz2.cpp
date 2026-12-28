// _bz2rt: bzip2 streams as opaque handles. pylib/_bz2.py builds the module.
#include "viper_ext.hpp"
#include <bzlib.h>
namespace vp {
using namespace ext;
struct Bz { bz_stream s{}; bool reads; std::mutex m; };
static void bz_free(Bz* b) { if (b->reads) BZ2_bzDecompressEnd(&b->s); else BZ2_bzCompressEnd(&b->s); delete b; }
#define FN [](const Args& a) -> V
V mod_bz2rt() {
    V m = new_module("_bz2rt", {});
    // open(level): level 0 reads. Failures are returned as codes.
    def(m, "open", FN { auto b = new Bz; int level = (int)integer(a[0]); b->reads = !level; int r = level ? BZ2_bzCompressInit(&b->s, level, 0, 0) : BZ2_bzDecompressInit(&b->s, 0, 0); if (r != BZ_OK) { delete b; return V::Int(r); } return handle<Bz*>(b, bz_free); });
    // run(handle, data, finish, max_length) -> (code, output, unread input, room left in the output); max_length < 0: no limit
    def(m, "run", FN {
        Bz* b = get<Bz*>(a[0]); V keep = a[0]; std::string in = data(a[1]), out; bool finish = truth(a[2]); int64_t max = integer(a[3]); size_t at = 0; int r = BZ_OK; bool room = true;
        std::string buf(1 << 16, 0); Exclusive only(b->m); b->s.next_in = &in[0]; b->s.avail_in = 0;
        { Unlocked u;
            for (;;) {
                if (!b->s.avail_in) { size_t n = std::min<size_t>(in.size() - at, 1u << 30); b->s.avail_in = (unsigned)n; at += n; }
                size_t n = max < 0 ? buf.size() : std::min<size_t>(buf.size(), (size_t)max - out.size()); if (!n) { room = false; break; }
                bool last = at == in.size(); unsigned had = b->s.avail_in; b->s.next_out = &buf[0]; b->s.avail_out = (unsigned)n;
                r = b->reads ? BZ2_bzDecompress(&b->s) : finish && last ? BZ2_bzCompress(&b->s, BZ_FINISH) : had ? BZ2_bzCompress(&b->s, BZ_RUN) : BZ_RUN_OK;
                size_t made = n - b->s.avail_out; out.append(buf, 0, made); if (r == BZ_RUN_OK || r == BZ_FINISH_OK) r = BZ_OK; if (r != BZ_OK) break;
                if (!b->s.avail_in && last && b->s.avail_out && !finish) break;
            } }
        std::string rest(b->s.next_in, in.size() - (size_t)(b->s.next_in - in.data())); b->s.next_in = nullptr; b->s.avail_in = 0;
        return tuple({V::Int(r), bytes(out), bytes(rest), V::Bool(room)}); });
    return m;
}
}
