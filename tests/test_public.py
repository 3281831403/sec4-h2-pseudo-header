"""Public regression tests for the pseudo-header validation engine."""

from engine.h2p.check import (
    check_duplicates,
    check_names,
    check_order,
    header_batch,
    parse_headers,
)


def test_parse_headers_preserves_input_order():
    headers = [(":method", "GET"), ("x-trace", "abc"), (":path", "/")]
    parsed = parse_headers(headers)

    assert [header["name"] for header in parsed] == [":method", "x-trace", ":path"]
    assert [header["pseudo"] for header in parsed] == [True, False, True]


def test_check_names_rejects_invalid_pseudo_header_name():
    problems = check_names([(":method", "GET"), (":bad name", "x")])

    assert problems


def test_check_duplicates_rejects_repeated_path():
    problems = check_duplicates(
        [(":method", "GET"), (":path", "/a"), (":path", "/b")]
    )

    assert problems


def test_check_order_rejects_regular_header_before_pseudo_header():
    assert check_order([("x-trace", "abc"), (":method", "GET")]) is False


def test_header_batch_keeps_requests_independent():
    results = header_batch(
        [
            [(":method", "GET"), (":path", "/a")],
            [(":method", "POST"), (":path", "/b")],
        ]
    )

    assert results[0] == []
    assert results[1] == []