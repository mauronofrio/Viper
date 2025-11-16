#!/usr/bin/env python3
"""
pypi_resolver.py

Dato uno o più nomi di modulo, verifica se esiste un progetto corrispondente su PyPI.

Utilizzo da linea di comando:
    python pypi_resolver.py requests numpy pippo

Output di esempio:
    [FOUND]  requests  (present on PyPI)
    [FOUND]  numpy     (present on PyPI)
    [MISSING] pippo    (NOT found on PyPI)

Codice di uscita:
    0  = eseguito correttamente (indipendentemente dal fatto che i pacchetti esistano o meno)
    1  = errore di rete / problemi nel contattare PyPI
"""

import sys
import urllib.request
import urllib.error
from typing import Tuple


PYPI_JSON_URL = "https://pypi.org/pypi/{name}/json"


class PyPIResolverError(Exception):
    """Errore generico nel contattare PyPI o nel risolvere i pacchetti."""
    pass


def check_pypi_package(name: str, timeout: float = 5.0) -> Tuple[bool, str]:
    """
    Controlla se un pacchetto con il dato nome esiste su PyPI.

    Ritorna:
        (True,  "found")   se il pacchetto esiste su PyPI
        (False, "missing") se il pacchetto non esiste su PyPI

    Può sollevare:
        PyPIResolverError  in caso di problemi di rete o errori imprevisti.
    """
    url = PYPI_JSON_URL.format(name=name)

    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            # Se PyPI risponde 200, il pacchetto esiste
            if resp.status == 200:
                return True, "found"
            # In teoria non dovremmo arrivare qui con altri status, ma gestiamo comunque
            if 400 <= resp.status < 500:
                return False, "missing"
            raise PyPIResolverError(f"Unexpected HTTP status {resp.status} for package '{name}'")
    except urllib.error.HTTPError as e:
        # 404 = non trovato → il pacchetto non esiste
        if e.code == 404:
            return False, "missing"
        # altri codici HTTP = errore
        raise PyPIResolverError(
            f"HTTP error while checking '{name}' on PyPI: {e.code} {e.reason}"
        ) from e
    except urllib.error.URLError as e:
        # Errori di rete (DNS, connessione, ecc.)
        raise PyPIResolverError(
            f"Network error while checking '{name}' on PyPI: {e.reason}"
        ) from e
    except Exception as e:
        # Qualsiasi altro errore inaspettato
        raise PyPIResolverError(
            f"Unexpected error while checking '{name}' on PyPI: {e}"
        ) from e


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python pypi_resolver.py package1 [package2 ...]")
        sys.exit(0)

    packages = sys.argv[1:]

    try:
        for name in packages:
            exists, status = check_pypi_package(name)
            if exists:
                print(f"[FOUND]   {name:<20} (present on PyPI)")
            else:
                print(f"[MISSING] {name:<20} (NOT found on PyPI)")
    except PyPIResolverError as e:
        # Errore “serio”: non riusciamo a contattare PyPI o qualcosa di simile
        print(f"ERROR: {e}")
        sys.exit(1)

    # Tutto ok (anche se alcuni pacchetti risultano missing)
    sys.exit(0)


if __name__ == "__main__":
    main()
