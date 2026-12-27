print("load core")
state = {"n": 0}
total = 0
class Base:
    def hello(self): return "hello from " + __name__
def helper(x):
    global total
    total += x
    return total
