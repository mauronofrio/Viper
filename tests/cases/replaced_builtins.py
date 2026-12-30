import shutil, textwrap, tempfile, os, json.decoder
from unittest.mock import patch, mock_open, sentinel
import sys
def load(n):
    with open(n) as f: return f.read()
def size(x): return len(x)
with patch("%s.open" % __name__, mock_open(read_data="one"), create=True) as m: print(load("nofile"), m.call_count)
with patch(f"{__name__}.open", mock_open(read_data="two")): print(load("nofile"))
with patch("__main__.open", mock_open(read_data="three")): print(load("nofile"))
try: load("nofile")
except FileNotFoundError as e: print("back", e.errno)
me = sys.modules[__name__]
with patch.object(me, "len", lambda x: 99, create=True): print(size("abc"))
print(size("abc")); me.len = lambda x: -1; print(size("abc")); del me.len; print(size("abc"))
seen = []
def fake(name, mode="r", *a, **k): seen.append((os.path.basename(name), mode)); return open(name, mode, *a, **k)
d = tempfile.mkdtemp(); p = os.path.join(d, "a"); open(p, "w").close()
shutil.open = fake; shutil.copyfile(p, p + "2"); print(seen); del shutil.open; shutil.copyfile(p, p + "3"); print(len(seen)); setattr(shutil, "open", fake); shutil.copyfile(p, p + "4"); print(len(seen)); delattr(shutil, "open")
textwrap.len = lambda s: 0; print(textwrap.wrap("aa bb cc", 3)); del textwrap.len; print(textwrap.wrap("aa bb cc", 3)); shutil.rmtree(d)
