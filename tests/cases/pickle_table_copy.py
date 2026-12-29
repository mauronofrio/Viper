import copyreg
import io
import pickle


class A:
    def __init__(self): self.x = 1


class P(pickle.Pickler):
    def __init__(self, *args):
        super().__init__(*args)
        self.dispatch_table = copyreg.dispatch_table.copy()
        self.dispatch_table.update({complex: lambda c: (complex, (c.imag, c.real))})


b = io.BytesIO()
P(b, None).dump([A(), 3 + 4j, {1}])
r = pickle.loads(b.getvalue())
print(r[0].x, r[1:])
