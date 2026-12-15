import ast

from .tests import assert_decompiles, check, skip_before


@skip_before((3, 10))
def test_zero_imaginary_mapping_key() -> None:
    check("match x:\n    case {0j: _}:\n        pass\n")


@skip_before((3, 10))
def test_generated_negative_imaginary_mapping_key() -> None:
    for number, literal in ((-5j, "-5j"), (-0j, "-0j")):
        source = f"match x:\n    case {{{literal}: _}}:\n        pass\n"
        tree = ast.parse(source)
        match = tree.body[0]
        assert isinstance(match, ast.Match)
        pattern = match.cases[0].pattern
        assert isinstance(pattern, ast.MatchMapping)
        pattern.keys[0] = ast.Constant(value=number)
        assert_decompiles(tree, source)


@skip_before((3, 10))
def test_patma() -> None:
    check(
        """
match x:
    case y | z:
        pass
    case a(b, c, z=3) if whatever:
        pass
    case [1, 2, 3] if y if x else z:
        pass
    case [1, 2, 3, *_]:
        pass
    case [1, 2, 3, *rest]:
        pass
    case {"x": y, "z": 3}:
        pass
    case y:
        pass
    case 3:
        pass
    case -1:
        pass
    case _:
        pass
"""
    )


@skip_before((3, 10))
def test_precedence() -> None:
    check(
        """
match x:
    case (y | z) as a:
        pass
    case y | (z as a):
        pass
    case (y as z) as a:
        pass
    case y | z as a:
        pass
    case y | (z | a):
        pass
    case (y | z) | a:
        pass
"""
    )


@skip_before((3, 10))
def test_multiline_match_or() -> None:
    check(
        """
match x:
    case b"aaaaaaaaaaaaaaaaaaaaaaaa" | "bbbbbbbbbbbbbbbbbbbbbbbb":
        pass
    case a(y=(b"aaaaaaaaaaaaaaaaaaaaaaaa" | "bbbbbbbbbbbbbbbbbbbbbbbb")):
        pass
""",
        line_length=40,
    )


@skip_before((3, 10))
def test_multiline_match_mapping_with_rest() -> None:
    check(
        """
match x:
    case {
        b"aaaaaaaaaaaaaaaaaaaaaaaa": first,
        b"bbbbbbbbbbbbbbbbbbbbbbbb": second,
        **rest,
    }:
        pass
""",
        line_length=40,
    )
