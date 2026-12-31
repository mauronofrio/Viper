"""Threads that import the same module: the others wait until the first has it whole."""
import threading

out = []


def slow():
    from modpkg.slow import done
    out.append(done)


def wrong():
    try:
        import modpkg.slow_wrong
    except ValueError as e:
        out.append(str(e))


def ring_a():
    import modpkg.ring_a
    out.append("ring")


def ring_b():
    import modpkg.ring_b
    out.append("ring")


def run(*fs):
    ts = [threading.Thread(target=f) for f in fs]
    for t in ts:
        t.start()
    for t in ts:
        t.join(20)
        print(t.is_alive(), end=" ")
    print(out)
    out.clear()


run(slow, slow, slow)
run(wrong)
run(wrong)
run(ring_a, ring_b)
import modpkg.ring_a
import modpkg.ring_b
print(modpkg.ring_a.here, modpkg.ring_b.here)
