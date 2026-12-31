"""faker: providers and languages that it looks for in its folders; for test_packages.py."""
from faker import Faker
from faker.providers import BaseProvider
f = Faker(); Faker.seed(4321)
for n in "name address company email phone_number text date_of_birth job credit_card_number ipv4 url user_agent isbn13 color_name currency file_name iban ssn license_plate sentence uuid4 password pyfloat simple_profile coordinate".split(): print(n, repr(getattr(f, n)()))
i = Faker("it_IT"); i.seed_instance(7); print(i.name(), i.address(), i.ssn(), i.company(), i.phone_number(), i.vat_id() if hasattr(i, "vat_id") else "")
m = Faker(["it_IT", "en-US"]); m.seed_instance(3); print([m.name() for _ in range(6)], m.locales)
class P(BaseProvider):
    def foo(self): return self.random_element(["a", "b", "c"])
f.add_provider(P); print(f.foo(), f.format("name"), f.parse("{{first_name}} x"), f.unique.random_int(1, 5), f.pydict(2, value_types=[int]))
print(f.date_time_between("-30y", "now").year > 1990, f.json(num_rows=2), f.bothify("??-##"), f.random_choices([1, 2, 3], length=2))
try: Faker("xx_XX")
except AttributeError as e: print(type(e).__name__, str(e)[:45])
print(len(f.items() if hasattr(f, "items") else []), sorted(x.__provider__ for x in f.providers if hasattr(x, "__provider__")))
