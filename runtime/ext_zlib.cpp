// _zlib: streams as opaque handles. pylib/zlib.py builds the module.
#include "viper_ext.hpp"
#include <zlib.h>
namespace vp {
using namespace ext;
struct Stream { z_stream z{}; bool inflating; std::string dict; };
static void zfree_(Stream* s) { if (s->inflating) inflateEnd(&s->z); else deflateEnd(&s->z); delete s; }
#define FN [](const Args& a) -> V
V mod_zlib() {
    V m = new_module("_zlib", {});
    // Every failure is returned as (code, message): zlib.error lives in pylib.
    def(m, "deflater", FN { auto s = new Stream; s->inflating = false; int r = deflateInit2(&s->z, (int)integer(a[0]), (int)integer(a[1]), (int)integer(a[2]), (int)integer(a[3]), (int)integer(a[4])); if (r == Z_OK && !a[5].none()) { std::string d = data(a[5]); r = deflateSetDictionary(&s->z, (const Bytef*)d.data(), (uInt)d.size()); } if (r != Z_OK) { delete s; return V::Int(r); } return handle<Stream*>(s, zfree_); });
    def(m, "inflater", FN { auto s = new Stream; s->inflating = true; if (!a[1].none()) s->dict = data(a[1]); int r = inflateInit2(&s->z, (int)integer(a[0])); if (r == Z_OK && integer(a[0]) < 0 && !s->dict.empty()) r = inflateSetDictionary(&s->z, (const Bytef*)s->dict.data(), (uInt)s->dict.size()); if (r != Z_OK) { delete s; return V::Int(r); } return handle<Stream*>(s, zfree_); });
    def(m, "copy", FN { auto s = get<Stream*>(a[0]); auto c = new Stream(*s); int r = s->inflating ? inflateCopy(&c->z, &s->z) : deflateCopy(&c->z, &s->z); if (r != Z_OK) { delete c; return V::Int(r); } return handle<Stream*>(c, zfree_); });
    // run(handle, data, flush, max_length) -> (code, message, output, unread input)
    def(m, "run", FN {
        auto s = get<Stream*>(a[0]); std::string in = data(a[1]), out; int flush = (int)integer(a[2]), r = Z_OK; size_t max = (size_t)integer(a[3]), at = 0; char buf[65536];
        if (in.size() > 0xffffffffu) raise(E_OverflowError, "data too large for one call");
        s->z.next_in = (Bytef*)in.data(); s->z.avail_in = (uInt)in.size();
        for (;;) {
            size_t room = max ? std::min(max - out.size(), sizeof buf) : sizeof buf; if (!room) { r = Z_OK; break; }
            s->z.next_out = (Bytef*)buf; s->z.avail_out = (uInt)room; r = s->inflating ? inflate(&s->z, flush) : deflate(&s->z, flush); out.append(buf, room - s->z.avail_out);
            if (r == Z_NEED_DICT && !s->dict.empty()) { r = inflateSetDictionary(&s->z, (const Bytef*)s->dict.data(), (uInt)s->dict.size()); if (r == Z_OK) continue; s->z.next_in = nullptr; s->z.avail_in = 0; return tuple({V::Int(r), V::Nil(), bytes(""), bytes("")}); }
            if (r != Z_OK || s->z.avail_out) break;
        }
        std::string rest((const char*)s->z.next_in, s->z.avail_in), msg = s->z.msg ? s->z.msg : ""; s->z.next_in = nullptr; s->z.avail_in = 0;
        return tuple({V::Int(r), str(msg), bytes(out), bytes(rest)}); });
    def(m, "crc32", FN { std::string d = data(a[0]); return V::Int((int64_t)crc32_z((uLong)integer(a[1]), (const Bytef*)d.data(), d.size())); });
    def(m, "adler32", FN { std::string d = data(a[0]); return V::Int((int64_t)adler32_z((uLong)integer(a[1]), (const Bytef*)d.data(), d.size())); });
    def(m, "version", str(zlibVersion())); return m;
}
}
