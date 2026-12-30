"""Pillow, whose C code Viper compiles against its own version of Python's C API. A line that starts with [name] needs that library."""
import hashlib
import io
import sys

from PIL import ExifTags, Image, ImageChops, ImageColor, ImageDraw, ImageEnhance, ImageFile, ImageFilter, ImageFont, ImageMath, ImageMorph, ImageOps, ImagePalette, ImageSequence, ImageStat, TiffImagePlugin, __version__, features


def code(im): return f"{im.mode} {im.size[0]}x{im.size[1]} {hashlib.sha1(im.tobytes()).hexdigest()[:12]}"


def show(f, *a, **k):
    try:
        r = f(*a, **k)
        print(code(r) if isinstance(r, Image.Image) else r)
    except Exception as e:
        print(type(e).__name__, e)


LIBRARIES = ["jpg", "jpg_2000", "zlib", "libtiff", "webp", "avif", "freetype2", "littlecms2"]
print("libraries:", *[x for x in LIBRARIES if features.check(x)])
print(__version__, features.version("pil"), sorted(x for x in Image.registered_extensions() if "avif" not in x)[:5], len(Image.OPEN.keys() - {"AVIF"}), len(Image.SAVE.keys() - {"AVIF", "WEBP"}))

im = Image.new("RGB", (64, 48), (10, 200, 30))
d = ImageDraw.Draw(im)
d.rectangle((5, 5, 30, 20), fill="navy", outline=(255, 0, 0), width=2)
d.ellipse((20, 10, 60, 40), fill=ImageColor.getrgb("hsl(40, 80%, 50%)"))
d.line([(0, 0), (63, 47), (10, 40)], fill="white", width=3, joint="curve")
d.polygon([(40, 5), (60, 9), (50, 25)], fill=(1, 2, 3, 4), outline="#abc")
d.arc((2, 25, 30, 45), 20, 270, fill="yellow", width=2); d.pieslice((30, 25, 50, 45), 0, 100, "pink"); d.rounded_rectangle((33, 2, 45, 12), 4, "teal"); d.point([(1, 40), (2, 41)], "red")
print(code(im), im.getpixel((25, 15)), im.getbbox(), im.getextrema(), len(im.getcolors(5000)))
for mode in ("L", "1", "P", "RGBA", "CMYK", "YCbCr", "HSV", "I", "F", "LA"):
    show(im.convert, mode)
for f in (lambda: im.resize((31, 17), Image.Resampling.LANCZOS), lambda: im.resize((90, 70), Image.Resampling.BICUBIC, box=(3, 3, 40, 40)), lambda: im.reduce(3), lambda: im.rotate(33, expand=True), lambda: im.rotate(20, Image.Resampling.BILINEAR, fillcolor="red"),
          lambda: im.transpose(Image.Transpose.ROTATE_90), lambda: im.crop((-5, 3, 20, 60)), lambda: im.transform((40, 40), Image.Transform.PERSPECTIVE, (1, .1, 0, .05, 1, 0, .001, .002), Image.Resampling.BICUBIC),
          lambda: im.quantize(8), lambda: im.quantize(16, Image.Quantize.FASTOCTREE).convert("RGB"), lambda: im.point(lambda x: 255 - x), lambda: im.convert("L").point([x // 2 for x in range(256)]), lambda: im.getchannel("G"), lambda: im.effect_spread(0),
          lambda: Image.merge("RGB", im.split()[::-1]), lambda: Image.blend(im, im.transpose(0), .3), lambda: Image.composite(im, im.transpose(1), im.convert("L")), lambda: Image.linear_gradient("L"), lambda: Image.radial_gradient("L"),
          lambda: Image.alpha_composite(im.convert("RGBA"), Image.new("RGBA", im.size, (9, 9, 9, 120))), lambda: im.convert("RGB", (.5, .2, .1, 0, .3, .3, .3, 5, 0, 0, 1, 0))):
    show(f)
for f in (ImageFilter.BLUR, ImageFilter.CONTOUR, ImageFilter.GaussianBlur(2.5), ImageFilter.BoxBlur((1, 3)), ImageFilter.UnsharpMask(), ImageFilter.MedianFilter(3), ImageFilter.ModeFilter(3), ImageFilter.Kernel((3, 3), range(9)), ImageFilter.Color3DLUT.generate(5, lambda r, g, b: (b, r, g))):
    show(im.filter, f)
other = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
for f in (ImageChops.add, ImageChops.difference, ImageChops.multiply, ImageChops.screen, ImageChops.overlay, ImageChops.lighter, ImageChops.subtract_modulo, ImageOps.autocontrast, ImageOps.equalize, ImageOps.posterize, ImageOps.pad, ImageOps.fit, ImageOps.grayscale, ImageOps.solarize):
    show(f, im, *((other,) if f.__module__ == "PIL.ImageChops" else (3,) if f is ImageOps.posterize else ((30, 40),) if f in (ImageOps.pad, ImageOps.fit) else ()))
print(code(ImageEnhance.Color(im).enhance(.4)), code(ImageEnhance.Contrast(im).enhance(1.7)), code(ImageEnhance.Sharpness(im).enhance(2)))
s = ImageStat.Stat(im); print(s.count, s.sum, [round(x, 6) for x in s.stddev], s.median, len(im.histogram()), round(im.entropy(), 9))
a, b = im.convert("L"), other.convert("L"); print(code(ImageMath.lambda_eval(lambda e: e["convert"](e["min"](e["a"] * 2, e["b"] ^ 3), "L"), a=a, b=b)))
n, m = ImageMorph.MorphOp(op_name="edge").apply(a.point(lambda x: 255 * (x > 90)));  print(n, code(m))

px = im.load(); px[0, 0] = (7, 8, 9); print(px[0, 0], px[-1, -1]); show(lambda: px[64, 0]); show(px.__setitem__, (0, 0), "x")
show(Image.new, "XYZ", (1, 1)); show(Image.new, "L", (-1, 1)); show(im.resize, (0, 5)); show(im.convert, "nope"); show(im.putpixel, (0, 0), (1, 2)); show(Image.frombytes, "RGB", (2, 2), b"short"); show(im.getpixel, "ab"); show(im.paste, other, (1, 1, 5, 5))
c = im.copy(); c.paste(other.crop((0, 0, 20, 20)), (5, 5), other.convert("L").crop((0, 0, 20, 20))); c.putalpha(77); print(code(c), c.getpixel((6, 6)), c == im, im == im.copy())
print(code(Image.frombytes("L", (4, 4), bytes(range(16)))), Image.frombuffer("L", (2, 2), b"abcd", "raw", "L", 0, 1).tobytes(), list(im.resize((2, 2)).get_flattened_data()), bytes(im.tobytes("raw", "BGR")[:6]))


def again(im, kind, **k):
    f = io.BytesIO(); im.save(f, kind, **k); f.seek(0); r = Image.open(f); r.load(); return r


for kind, mode in (("PPM", "RGB"), ("BMP", "RGB"), ("GIF", "P"), ("TIFF", "RGB"), ("TGA", "RGBA"), ("PCX", "L"), ("ICO", "RGBA"), ("SGI", "RGB"), ("DDS", "RGBA"), ("IM", "F"), ("SPIDER", "F"), ("MSP", "1"), ("XBM", "1"), ("QOI", "RGB")):
    try:
        r = again(im.convert(mode), kind); print(kind, r.format, code(r), sorted(r.info))
    except Exception as e:
        print(kind, type(e).__name__, e)
f = io.BytesIO(); im.save(f, "GIF", save_all=True, append_images=[other, im.rotate(9)], duration=[10, 20, 30], loop=2); f.seek(0); g = Image.open(f)
print(g.n_frames, g.info["loop"], [(x.info["duration"], code(x.convert("RGB"))) for x in ImageSequence.Iterator(g)]); show(g.seek, 9)
p = ImageFile.Parser(); f = io.BytesIO(); im.save(f, "PPM"); [p.feed(f.getvalue()[i:i + 700]) for i in range(0, len(f.getvalue()), 700)]; print(code(p.close()))

if features.check("zlib"):
    e = Image.Exif(); e[ExifTags.Base.Artist] = "me"; e[ExifTags.Base.Orientation] = 6
    r = again(im, "PNG", dpi=(72, 72), exif=e, optimize=True); print("[zlib]", r.format, code(r), dict(r.getexif()), code(ImageOps.exif_transpose(r)), [round(x) for x in r.info["dpi"]])
    print("[zlib]", code(again(im.convert("I;16"), "PNG")), code(again(im.quantize(5), "PNG", bits=4)), code(again(im.convert("1"), "PNG")), code(again(im.convert("RGBA"), "PNG", interlace=1)))
if features.check("jpg"):
    r = again(im, "JPEG", quality=95, subsampling=0, progressive=True); d = ImageStat.Stat(ImageChops.difference(im, r)).mean
    print("[jpg]", r.format, r.mode, r.size, max(d) < 6, r.info["progressive"], len(r.quantization)); r.close()
    print("[jpg]", [again(im.convert(m), "JPEG").mode for m in ("L", "CMYK")]); f = io.BytesIO(); im.resize((640, 480)).save(f, "JPEG"); r = Image.open(f); r.draft("L", (100, 100)); print("[jpg]", r.mode, r.size)
    f = io.BytesIO(); im.save(f, "PDF"); print("[jpg]", f.getvalue()[:8], len(f.getvalue()) > 500)
if features.check("jpg_2000"):
    r = again(im, "JPEG2000", irreversible=False); print("[jpg_2000]", r.format, r.mode, r.size, r.tobytes() == im.tobytes())
if features.check("libtiff"):
    for c in ("tiff_lzw", "tiff_adobe_deflate", "packbits", "group4", "lzma"):
        r = again(im.convert("1") if c == "group4" else im, "TIFF", compression=c, tiffinfo={TiffImagePlugin.ARTIST: "me"}); print("[libtiff]", c, code(r), r.info["compression"], r.tag_v2[TiffImagePlugin.ARTIST])
if features.check("webp"):
    r = again(im, "WEBP", lossless=True); print("[webp]", r.format, code(r)); r = again(im.convert("RGBA"), "WEBP", save_all=True, append_images=[other.convert("RGBA")], duration=50); print("[webp]", r.n_frames, r.mode, r.info["duration"])
if features.check("avif"):
    r = again(im, "AVIF", quality=95); print("[avif]", r.format, r.mode, r.size)
if features.check("littlecms2"):
    from PIL import ImageCms
    print("[littlecms2]", code(im.convert("LAB")))
    s = ImageCms.createProfile("sRGB"); t = ImageCms.buildTransform(s, ImageCms.createProfile("LAB"), "RGB", "LAB"); r = ImageCms.applyTransform(im, t)
    print("[littlecms2]", r.mode, r.size, abs(r.getpixel((3, 3))[0] - 178) < 12, ImageCms.ImageCmsProfile(s).profile.connection_space, ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(s)).strip())
if features.check("freetype2"):
    print("[freetype2]", end=" "); show(ImageFont.truetype, io.BytesIO(b"no font"))
    f = ImageFont.load_default(20); box = f.getbbox("Hello, World"); t = Image.new("L", (160, 40)); ImageDraw.Draw(t).text((5, 5), "Hello, World\nxyz", 255, f)
    print("[freetype2]", f.getname(), [round(x / 5) for x in box], round(f.getlength("Hello")), t.getextrema(), 5 < ImageStat.Stat(t).mean[0] < 60)
try:
    import numpy as np
except ImportError:
    np = None
if np is not None:
    a = np.asarray(im); print("[numpy]", a.shape, a.dtype, int(a.sum()), a.flags.writeable, code(Image.fromarray(a[::2, ::-1])), code(Image.fromarray(np.arange(12, dtype="f4").reshape(3, 4))), bool((np.array(im.convert("1")) == np.array(im.convert("L").convert("1"))).all()))
print(code(im), sys.getrefcount(im) < 10)
