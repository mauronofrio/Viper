"""  Module text

    indented
  less
	tab
   """
print(repr(__doc__))
def f():
    """One.

        two
      three
    """
def g():
    """
    lead
      more

    """
class C:
    """  Klass
    a
    """
    def m(self): "  one  "
    def n(self):
        """a
        """
print([x.__doc__ for x in (f, g, C, C.m, C.n)])
ns = {}
exec('''"""  Module

    a
  b
\tc
   """
def f():
    """One.

        two
      three
    """
def g():
    """
    lead

    """
class C:
    """  Klass
    a
    """
    def m(self): "  one  "
    def n(self): """a
        """
''', ns); print([ns["__doc__"]] + [x.__doc__ for x in (ns["f"], ns["g"], ns["C"], ns["C"].m, ns["C"].n)])
