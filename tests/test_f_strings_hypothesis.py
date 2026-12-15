"""Generate source independently of the decompiler and compare parsed ASTs."""

import ast
import sys
from typing import Iterable

from hypothesis import assume, example, given, settings, strategies as st

from ast_decompiler import decompile

DELIMITERS = ("'", '"', '"""', "'''")
TEXT = st.text(
    alphabet=st.one_of(
        st.sampled_from("'\"\\{}\n\r\t\0é中😀"),
        st.characters(exclude_categories=("Cs",)),
    ),
    max_size=24,
)
# Before 3.12, backslashes are forbidden anywhere inside an f-string field.
LEGACY_TEXT = st.text(
    alphabet=st.one_of(
        st.sampled_from("'\"{}\n\té"),
        st.characters(exclude_categories=("Cs",), exclude_characters="\\\0\r"),
    ),
    max_size=12,
)
ASCII_TEXT = st.text(
    alphabet=st.one_of(
        st.sampled_from("'\"{}\n\t"),
        st.characters(min_codepoint=1, max_codepoint=127, exclude_characters="\\\r"),
    ),
    max_size=12,
)


def _parseable(candidates: Iterable[str]) -> list[str]:
    sources = []
    for source in candidates:
        try:
            ast.parse(source, mode="eval")
        except SyntaxError:
            continue
        sources.append(source)
    return sources


def _literal_text(text: str) -> str:
    return text.replace("{", "{{").replace("}", "}}")


def _assert_round_trip(source: str, line_length: int = 100) -> str:
    original = ast.parse(source, mode="eval")
    result = decompile(original, line_length=line_length)
    compile(result, "<decompiled f-string>", "eval")
    assert ast.dump(ast.parse(result, mode="eval")) == ast.dump(original), (
        source,
        result,
    )
    return result


@st.composite
def literal_expressions(draw: st.DrawFn) -> str:
    is_bytes = draw(st.booleans())
    if sys.version_info >= (3, 12):
        values = st.binary(max_size=12) if is_bytes else TEXT
        return " ".join(
            repr(value) for value in draw(st.lists(values, min_size=1, max_size=3))
        )
    values = ASCII_TEXT if is_bytes else LEGACY_TEXT
    prefix = "b" if is_bytes else draw(st.sampled_from(("", "r")))
    parts = []
    for text in draw(st.lists(values, min_size=1, max_size=3)):
        candidates = _parseable(prefix + quote + text + quote for quote in DELIMITERS)
        assume(candidates)
        parts.append(draw(st.sampled_from(candidates)))
    return " ".join(parts)


@st.composite
def f_string_sources(draw: st.DrawFn, nested: bool = True) -> str:
    expressions = literal_expressions()
    if nested:
        expressions = st.one_of(st.just("value"), expressions)
    expression = draw(expressions)
    depth = draw(st.integers(min_value=1, max_value=3)) if nested else 1
    for _ in range(depth):
        prefix, suffix = draw(st.tuples(LEGACY_TEXT, LEGACY_TEXT))
        conversion = draw(st.sampled_from(("", "!s", "!r", "!a")))
        field = expression + conversion
        if draw(st.booleans()):
            field = "value" + conversion + ":{" + expression + "}"
        candidates = _parseable(
            "f"
            + quote
            + _literal_text(prefix)
            + "{"
            + field
            + "}"
            + _literal_text(suffix)
            + quote
            for quote in DELIMITERS
        )
        assume(candidates)
        expression = draw(st.sampled_from(candidates))
    return expression


@settings(max_examples=200, deadline=None)
@given(text=TEXT, delimiter=st.sampled_from(DELIMITERS))
def test_f_string_literal_text(text: str, delimiter: str) -> None:
    escaped = text.encode("unicode-escape").decode("ascii")
    escaped = _literal_text(escaped.replace(delimiter[0], "\\" + delimiter[0]))
    source = "f" + delimiter + escaped + "{value}" + delimiter
    result = _assert_round_trip(source)
    # static analysis: ignore[incompatible_call]
    assert eval(result, {"value": 7}) == text + "7"


@settings(max_examples=200, deadline=None)
@given(source=f_string_sources(nested=False))
def test_f_string_literal_expressions(source: str) -> None:
    _assert_round_trip(source)


@settings(max_examples=200, deadline=None)
@given(source=f_string_sources(), line_length=st.integers(min_value=1, max_value=100))
@example(source="f\"{f'''{'a'}'''}\"", line_length=10)
@example(source='f"""{f\'\'\'a\'{value}""\'\'\'}"""', line_length=10)
def test_nested_f_strings(source: str, line_length: int) -> None:
    _assert_round_trip(source, line_length=line_length)


@settings(max_examples=200, deadline=None)
@given(text=TEXT, prefix=st.sampled_from(("fr", "rf")))
def test_raw_f_string_literal_text(text: str, prefix: str) -> None:
    assume("\0" not in text)
    candidates = _parseable(
        prefix + quote + _literal_text(text) + "{value}" + quote for quote in DELIMITERS
    )
    assume(candidates)
    for source in candidates:
        result = _assert_round_trip(source)
        # static analysis: ignore[incompatible_call]
        expected = eval(source, {"value": 7})
        # static analysis: ignore[incompatible_call]
        assert eval(result, {"value": 7}) == expected
