# a program called main.py: its unit must not clash with the one that holds the C++ main()
from modpkg import token
print(token.where, __name__)
