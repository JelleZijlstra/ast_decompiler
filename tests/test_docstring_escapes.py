from tests.tests import check


def test_docstring_preserves_literal_backslash_n() -> None:
    check(r'def f(): r"\n"')


def test_docstring_preserves_trailing_quotes() -> None:
    check("""def f(): 'ends in "'""")
    check("""def f(): 'ends in ""'""")
