t = UnicodeTranslateError("aèéb", 1, 3, "why")
print(t.object, t.start, t.end, t.reason, t.args, repr(t), t)
print(UnicodeTranslateError("a☃", 1, 2, "no"), getattr(t, "encoding", "none"))
try:
    UnicodeTranslateError("a", 1)
except TypeError as e:
    print(e)
