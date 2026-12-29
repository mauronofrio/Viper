"""Runs a test script and, on GitHub, shows the end of its output where it can be read without signing in: python tests/ci.py SCRIPT"""
import re
import subprocess
import sys

p = subprocess.Popen([sys.executable, *sys.argv[1:]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
lines = []
for line in p.stdout:
    sys.stdout.buffer.write(line.encode("utf-8"))
    sys.stdout.flush()
    lines.append(line)
if p.wait():
    text = "".join(x for x in lines if not re.match(r"[.FEs]*$|  PASS", x))[-30000:]
    for i in range(0, len(text), 3800):
        print(f"::error title={sys.argv[1]}::" + text[i:i + 3800].replace("%", "%25").replace("\r", "").replace("\n", "%0A"))
sys.exit(p.returncode)
