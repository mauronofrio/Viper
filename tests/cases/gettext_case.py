import gettext
t = gettext.NullTranslations()
print(t.gettext("a"), t.ngettext("one", "many", 2), t.pgettext("ctx", "b"), t.npgettext("c", "x", "y", 1), t.info(), t.charset())
print(gettext.translation("nothing_xyz", "nowhere", ["it"], fallback=True).gettext("hi"), gettext.find("nothing_xyz", "nowhere", ["it"]))
try: gettext.translation("nothing_xyz", "nowhere", ["it"])
except OSError as e: print(type(e).__name__, e)
class T(gettext.NullTranslations):
    def gettext(self, m): return "<" + m + ">"
f = gettext.NullTranslations(); f.add_fallback(T()); print(f.gettext("z"), gettext.gettext("q"), gettext.ngettext("a", "b", 1), gettext.pgettext("c", "m"))
