import re
s = "٣.٥"
print(re.match(r"\d", s), re.match(r"(?=\d|\.\d)", s), re.match(r"(?=\d|\.\d)(?P<i>\d*)(\.(?P<f>\d*))?", s))
print(re.compile(r"(?P<i>\d*)", re.I | re.X).match(s), re.match(r"[-+]?\d\Z", "٣"), re.fullmatch(r"\w+", "è٣"), re.match(r"[\d]", s), re.match(r"\d", s, re.A))
print(int("٣٥"), float("٣.٥"), "٣".isdigit())
