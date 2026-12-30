from unittest.mock import patch, mock_open
def load(n):
    with open(n) as f: return f.read()
with patch("%s.open" % __name__, mock_open(read_data="one"), create=True) as m: print(load("nofile"), m.call_count)
