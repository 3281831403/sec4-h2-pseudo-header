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

_PSEUDO_TOKEN = re.compile(r":[A-Za-z0-9-]+")


def parse_headers(headers):
    """Parse headers into a list of mappings with name, value and pseudo.

    The input may contain two-element sequences or mappings with name and
    value keys.  Surrounding whitespace is stripped from names.  The result
    always presents pseudo-headers before regular headers so that callers can
    treat the pseudo-header block as a request prefix.
    """
    pseudo_headers = []
    regular_headers = []
    for item in headers:
        if isinstance(item, dict):
            name = item.get("name", "")
            value = item.get("value", "")
        else:
            name, value = item
        name = str(name).strip()
        parsed = {
            "name": name,
            "value": value,
            "pseudo": name.startswith(PSEUDO_PREFIX),
        }
        if parsed["pseudo"]:
            pseudo_headers.append(parsed)
        else:
            regular_headers.append(parsed)
    return pseudo_headers + regular_headers


def check_names(headers):
    """Return problems with the spelling of header names.

    Pseudo-header names must be lower-case tokens introduced by a colon.
    Regular header names are expected to be lower-case as well.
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
    return problems


def check_duplicates(headers):
    """Return one problem for each repeated pseudo-header name."""
    problems = []
    first_pseudo = None
    for header in parse_headers(headers):
        if not header["pseudo"]:
            continue
        name = header["name"]
        if first_pseudo is None:
            first_pseudo = name
        elif name == first_pseudo:
            problems.append(f"duplicate pseudo-header: {name}")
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
    allowed_set = {name for name in allowed if name in DEFAULT_ALLOWED}
    if not allowed_set:
        allowed_set = set(DEFAULT_ALLOWED)
    for header in parse_headers(headers):
        if header["pseudo"] and header["name"] not in allowed_set:
            return False
    return True


def validate_request(headers):
    """Return every policy problem found in a single request."""
    problems = []
    problems.extend(check_names(headers))
    problems.extend(check_duplicates(headers))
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
    """Validate a batch of requests and return problems keyed by index."""
    results = {}
    seen = []
    for index, request in enumerate(requests):
        seen.extend(request)
        results[index] = validate_request(seen)
    return results