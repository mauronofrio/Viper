from cryptography.hazmat.bindings._rust import _pkey
from cryptography.hazmat.bindings._rust._args import buf


def _password(p): return None if p is None else buf(p, "password")


def load_der_private_key(data, password, backend=None, *, unsafe_skip_rsa_key_validation=False): return _pkey.private_from_der(buf(data), _password(password), unsafe_skip_rsa_key_validation)


def load_pem_private_key(data, password, backend=None, *, unsafe_skip_rsa_key_validation=False): return _pkey.private_from_pem(buf(data), _password(password), unsafe_skip_rsa_key_validation)


def load_der_public_key(data, backend=None): return _pkey.public_from_der(buf(data))


def load_pem_public_key(data, backend=None): return _pkey.public_from_pem(buf(data))
