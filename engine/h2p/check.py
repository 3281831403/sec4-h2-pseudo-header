"""HTTP/2 pseudo-header validation primitives.

Headers are represented as sequences of name/value pairs.  Names beginning
with a colon are pseudo-headers; all other names are regular headers.  The
public helpers in this module inspect one aspect at a time and return plain
Python values so callers can combine them freely.
"""

from __future__ import annotations

import re

PSEUDO_PREFIX = ":"

DEFAULT_ALLOWED = (":method", ":path", ":scheme", ":authority")

_PSEUDO_TOKEN = re.compile(r":[a-z0-9-]+")


def parse_headers(headers):
    """Parse headers into a list of mappings with name, value and pseudo.

    The input may contain two-element sequences or mappings with name and
    value keys.  Surrounding whitespace is stripped from names.  The result
    preserves the input order so callers can verify that pseudo-headers
    precede regular headers on the wire.
    """
    parsed_headers = []
    for item in headers:
        if isinstance(item, dict):
            name = item.get("name", "")
            value = item.get("value", "")
        else:
            name, value = item
        name = str(name).strip()
        parsed_headers.append(
            {
                "name": name,
                "value": value,
                "pseudo": name.startswith(PSEUDO_PREFIX),
            }
        )
    return parsed_headers


def check_names(headers):
    """Return problems with the spelling of header names.

    Pseudo-header names must be strictly lower-case tokens introduced by a
    colon.  Regular header names are expected to be lower-case as well.
    """
    problems = []
    for header in parse_headers(headers):
        name = header["name"]
        if not header["pseudo"]:
            if name != name.lower():
                problems.append(f"header name is not lower-case: {name}")
            continue
        if name == PSEUDO_PREFIX:
            problems.append(f"pseudo-header name is empty: {name}")
        elif _PSEUDO_TOKEN.fullmatch(name) is None:
            problems.append(f"pseudo-header name is not a lower-case token: {name}")
    return problems


def check_duplicates(headers):
    """Return one problem for each repeated pseudo-header name."""
    problems = []
    seen = set()
    for header in parse_headers(headers):
        if not header["pseudo"]:
            continue
        name = header["name"]
        if name in seen:
            problems.append(f"duplicate pseudo-header: {name}")
        else:
            seen.add(name)
    return problems


def check_order(headers):
    """Return True when all pseudo-headers precede all regular headers."""
    seen_regular = False
    for header in parse_headers(headers):
        if header["pseudo"]:
            if seen_regular:
                return False
        else:
            seen_regular = True
    return True


def check_allowed(headers, allowed):
    """Return True when every pseudo-header appears in the allowlist."""
    allowed_set = set(allowed)
    for header in parse_headers(headers):
        if header["pseudo"] and header["name"] not in allowed_set:
            return False
    return True


def validate_request(headers):
    """Return every policy problem found in a single request."""
    problems = []
    problems.extend(check_names(headers))
    problems.extend(check_duplicates(headers))
    if not check_order(headers):
        problems.append("pseudo-headers must precede all regular headers")
    if not check_allowed(headers, DEFAULT_ALLOWED):
        problems.append("undefined pseudo-header present")
    return problems


def validate_policy(policy):
    """Return problems with a policy mapping used to configure validation."""
    problems = []
    if policy.get("require_order") is not True:
        problems.append("policy must require pseudo-headers before regular headers")
    if policy.get("require_lowercase") is not True:
        problems.append("policy must require lower-case pseudo-header names")
    return problems


def header_batch(requests):
    """Validate a batch of requests and return problems keyed by index.

    Each request is validated independently; state never leaks from one
    request into the validation of another.
    """
    results = {}
    for index, request in enumerate(requests):
        results[index] = validate_request(request)
    return results
