"""What of a sqlite3 connection another thread may use."""
import sqlite3, threading

c = sqlite3.connect(":memory:"); cur = c.cursor()
cur.execute("create table t(a)"); cur.execute("insert into t values (1)")
blob = None


def ask(name, f):
    try: r = f(); print(name, r if isinstance(r, (int, str, type(None), tuple)) else type(r).__name__)
    except Exception as e: print(name, type(e).__name__, str(e).split(". The")[0])


def all_of_it():
    for n in ("total_changes", "in_transaction", "isolation_level", "autocommit", "row_factory", "text_factory"): ask(n, lambda: getattr(c, n))
    for n in ("description", "lastrowid", "rowcount", "arraysize", "connection", "row_factory"): ask("cursor." + n, lambda: getattr(cur, n))
    ask("set isolation_level", lambda: setattr(c, "isolation_level", "DEFERRED")); ask("set isolation_level None", lambda: setattr(c, "isolation_level", None)); ask("set row_factory", lambda: setattr(c, "row_factory", None)); ask("set autocommit", lambda: setattr(c, "autocommit", False)); ask("cursor.row_factory=", lambda: setattr(cur, "row_factory", None))
    ask("cursor", c.cursor); ask("execute", lambda: c.execute("select 1")); ask("commit", c.commit); ask("rollback", c.rollback); ask("interrupt", c.interrupt); ask("getlimit", lambda: c.getlimit(0)); ask("setlimit", lambda: c.setlimit(0, 10 ** 6)); ask("getconfig", lambda: c.getconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_FKEY)); ask("serialize", c.serialize)
    ask("create_function", lambda: c.create_function("f", 0, int)); ask("create_collation", lambda: c.create_collation("x", None)); ask("set_authorizer", lambda: c.set_authorizer(None)); ask("set_trace", lambda: c.set_trace_callback(None)); ask("set_progress", lambda: c.set_progress_handler(None, 1)); ask("iterdump", lambda: next(iter(c.iterdump()))); ask("backup", lambda: c.backup(c)); ask("blobopen", lambda: c.blobopen("t", "a", 1))
    ask("fetchone", cur.fetchone); ask("fetchall", cur.fetchall); ask("cursor.execute", lambda: cur.execute("select 1")); ask("cursor.close", cur.close); ask("exit", lambda: c.__exit__(None, None, None)); ask("close", c.close)


t = threading.Thread(target=all_of_it); t.start(); t.join()
print("closed")
c.close(); all_of_it()
