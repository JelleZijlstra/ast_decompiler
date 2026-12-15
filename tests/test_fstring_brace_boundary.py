import ast
import warnings

import pytest

from ast_decompiler import decompile


@pytest.mark.parametrize(
    "expression",
    [
        "{} == x",
        "{x} <= y",
        "{x for x in xs} <= y",
        "{x: x for x in xs} == y",
        "{} or x",
        "{} if condition else x",
        "{} | x",
        "{}.keys",
        "{}[x]",
        "{}()",
    ],
)
def test_compound_expression_starting_with_brace(expression: str) -> None:
    source = "f'prefix{ " + expression + " }suffix'"
    tree = ast.parse(source, mode="eval")
    result = decompile(tree)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        compile(result, "<decompiled>", "eval")
    assert ast.dump(ast.parse(result, mode="eval")) == ast.dump(tree)
