# connections that only a cycle keeps alive are given back before they pile up
import sqlite3, weakref
class Owner: pass
alive = weakref.WeakSet(); most = 0
for i in range(400):
    o = Owner(); o.me = o; o.con = sqlite3.connect(":memory:", check_same_thread=False); o.con.execute("create table t(x)")
    o.rows = [[j] for j in range(60)]; alive.add(o); most = max(most, len(alive))
    o.con.close()
print(most < 150)
