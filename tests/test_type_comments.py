import ast

import pytest

from ast_decompiler import decompile

from tests.tests import check


def test_assignment_type_comments() -> None:
    check("x = 0 # type: int")
    check("x = y = 0 # type: int")
    check("x, y = values # type: tuple[int, str]")
    check("x = 0 # type:")


def test_compound_statement_type_comments() -> None:
    check(
        """
for x in values: # type: int
    pass
else:
    pass
"""
    )
    check(
        """
with manager() as x: # type: Resource
    pass
"""
    )
    check(
        """
with first() as x, second() as y: # type: tuple[A, B]
    pass
"""
    )


def test_function_type_comments() -> None:
    check(
        """
def f(x): # type: (int) -> str
    pass
"""
    )
    check(
        """
def f(x):
    # type: (int) -> str
    pass
"""
    )
    check(
        """
async def f(x): # type: (int) -> str
    pass
"""
    )


def test_async_statement_type_comments() -> None:
    check(
        """
async def f():
    async for x in values: # type: int
        pass
"""
    )
    check(
        """
async def f():
    async with manager() as x: # type: Resource
        pass
"""
    )


def test_argument_type_comments() -> None:
    check(
        """
def f(
    x, # type: int
):
    pass
"""
    )
    check(
        """
def f(
    x=0, # type: int
    y=None, # type: str
):
    pass
"""
    )
    check(
        """
def f(
    x, # type: int
    /,
    y=0, # type: int
):
    pass
"""
    )
    check(
        """
def f(
    *,
    x=0, # type: int
):
    pass
"""
    )
    check(
        """
def f(
    *args, # type: int
    **kwargs, # type: str
):
    pass
"""
    )
    check(
        """
async def f(
    x, # type: int
):
    pass
"""
    )
    check(
        """
def outer():
    def inner(
        x, # type: int
    ): # type: (int) -> str
        return x
"""
    )


def test_reject_multiline_type_comments() -> None:
    tree = ast.parse("x = 0")
    assignment = tree.body[0]
    assert isinstance(assignment, ast.Assign)
    for newline in ("\n", "\r", "\r\n"):
        assignment.type_comment = f"int{newline}y = 1"
        with pytest.raises(ValueError, match="single-line"):
            decompile(tree)
