from typing import Optional
class Node:
    val: int
    nxt: Optional["Node"]
    def __init__(self, val: int) -> None:
        self.val = val
        self.nxt = None
if __name__ == "__main__":
    a: Node = Node(1)
    b: Node = Node(2)
    a.nxt = b
    cur: Optional[Node] = a
    while cur is not None:
        print(cur.val)
        cur = cur.nxt
