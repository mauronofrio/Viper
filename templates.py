"""Jinja templates known when the program is built, as Python functions for the compiler.

Jinja turns a template into Python source at run time, and `compile` would hand it to the interpreter of pylib/_pyexec.py. The same
Jinja, run here on the same template, gives the same source: that source is compiled to C++ like any other, and at run time it is found
by its fingerprint. The key is the text Jinja really made, not the template: with other options, filters or versions the text is
different, nothing is found, and the interpreter does the work as before.
"""
import ast
import json
import subprocess
import sys

OPTIONS = {"block_start_string", "block_end_string", "variable_start_string", "variable_end_string", "comment_start_string", "comment_end_string", "line_statement_prefix",
           "line_comment_prefix", "trim_blocks", "lstrip_blocks", "newline_sequence", "keep_trailing_newline", "optimized", "autoescape", "enable_async", "extensions"}
SUFFIXES = (".html", ".htm", ".xhtml", ".txt", ".xml", ".jinja", ".jinja2", ".j2", ".tmpl", ".svg", ".js", ".css", ".md", ".cfg", ".ini", ".conf", ".yml", ".yaml", ".json")

# Runs apart, with the Jinja of the program. A template it refuses, or whose filters are not Jinja's own, is left to the interpreter.
MAKE = r"""
import json, sys
folder, options, templates = json.load(sys.stdin)
sys.path.insert(0, folder)
import jinja2
class Unknown(dict):
    def get(self, k, d=None): return self[k] if k in self else unknown
def unknown(*a, **k): raise ValueError                 # so that it is never evaluated here
found = []
for opts in options:
    try:
        env = jinja2.Environment(**opts)
    except Exception:
        continue
    env.filters, env.tests = Unknown(env.filters), Unknown(env.tests)
    for name, text in templates:
        try:
            made = env.compile(text, name, name, raw=True)
            code = compile(made, "<template>", "exec")
        except Exception:
            continue
        if made not in [x[0] for x in found]: found.append((made, code.co_names))
json.dump(found, sys.stdout)
"""


def constant(node):
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None


def options_in(tree):
    """What the program sets of Jinja's options, one dict for every place: Environment(trim_blocks=True), app.jinja_env.trim_blocks = True, jinja_options = {...}."""
    out = []
    for n in ast.walk(tree):
        pairs = []
        if isinstance(n, ast.Call):
            pairs = [(k.arg, k.value) for k in n.keywords]
        elif isinstance(n, ast.Dict):
            pairs = [(k.value, v) for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant)]
        elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Attribute):
            pairs = [(n.targets[0].attr, n.value)]
        found = {k: value for k, v in pairs if k in OPTIONS and (value := constant(v)) is not None}
        if found and found not in out:
            out.append(found)
    return out


def strings_in(tree):
    """Texts in the program that look like templates, as (name, text). Those in a dict have the name of their key too: DictLoader({"a.html": "..."})."""
    is_text = lambda n: isinstance(n, ast.Constant) and isinstance(n.value, str)
    keys = [(k.value, v) for n in ast.walk(tree) if isinstance(n, ast.Dict) for k, v in zip(n.keys, n.values) if is_text(k)]
    return [(name, n.value) for name, n in [*((None, n) for n in ast.walk(tree)), *keys] if is_text(n) and ("{{" in n.value or "{%" in n.value)]


def fingerprint(text):
    """As text_key in the runtime: FNV-1a, 128 bits."""
    h = 0x6C62272E07BB014262B821756295C58D
    for b in text.encode("utf-8", "surrogatepass"):
        h = (h ^ b) * 0x0000000001000000000000000000013B & (1 << 128) - 1
    return f"{len(text)}:{h:032x}"


def module(folder, options, templates):
    """Source of the module `_jinja_ready`, or None. `options`: as options_in gives them; `templates`: pairs of name (None: from a string) and text."""
    ways = []
    for more in ({}, *options[:8], {k: v for o in options for k, v in o.items()}):       # each alone, and all together
        for escape in (True, False):
            if {**more, "autoescape": escape} not in ways:
                ways.append({**more, "autoescape": escape})
    try:
        r = subprocess.run([sys.executable, "-I", "-c", MAKE], input=json.dumps([str(folder), ways, templates]), capture_output=True, text=True, encoding="utf-8", timeout=120)
    except subprocess.TimeoutExpired:
        return None
    if r.returncode:
        return None
    parts, table = ["import _pyexec\n"], []
    for i, (text, names) in enumerate(json.loads(r.stdout)):
        body = ast.parse(text).body
        bound = [x for s in body for x in ([s.name] if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) else [a.asname or a.name for a in s.names] if isinstance(s, ast.ImportFrom)
                                           else [t.id for t in s.targets] if isinstance(s, ast.Assign) and all(isinstance(t, ast.Name) for t in s.targets) else [None])]
        if None in bound:                                    # not a shape Jinja makes
            continue
        f = ast.parse(f"def t{i}(_ns_):\n    environment = _ns_['environment']\n    _ns_.update({', '.join(f'{x}={x}' for x in dict.fromkeys(bound))})").body[0]
        f.body[1:1] = body
        parts.append(ast.unparse(f) + "\n")
        table.append(f"{fingerprint(text)!r}: (t{i}, {tuple(names)!r})")
    return "\n".join(parts) + "\n_pyexec._ready.update({" + ", ".join(table) + "})\n" if table else None
