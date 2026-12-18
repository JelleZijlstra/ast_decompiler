import ast
import sys

import pytest

from ast_decompiler import decompile

from .tests import assert_decompiles, check, skip_after, skip_before


def _can_parse(code: str) -> bool:
    try:
        ast.parse(code)
    except SyntaxError:
        return False
    else:
        return True


def test_MatMult() -> None:
    check("a @ b")
    check("(a * b) @ c")
    check("a * (b @ c)")
    check("a + (b @ c)")


def test_AsyncFunctionDef() -> None:
    check(
        """
async def f(a, b):
    pass
"""
    )


def test_async_gen() -> None:
    check(
        """
async def f():
    yield
"""
    )


def test_async_comprehensions() -> None:
    check(
        """
async def f(lst):
    return [await x for x in lst]
"""
    )
    check(
        """
async def f(lst):
    a = [x async for x in lst]
    b = {x async for x in lst}
    c = {x: x async for x in lst}
    d = (x async for x in lst)
"""
    )


def test_function_annotations() -> None:
    check(
        """
def f(a: int, b: str) -> float:
    pass
"""
    )


def test_class_keywords() -> None:
    check(
        """
class Foo(a=3):
    pass
"""
    )
    check(
        """
class WithMeta(metaclass=type):
    pass
"""
    )


def test_annotations() -> None:
    check("def f(a: int, b: int = 0, *args: int, c: int, **kwargs: int): pass")


def test_AsyncFor() -> None:
    check(
        """
async def f(y):
    async for x in y:
        pass
"""
    )


def test_py3_with() -> None:
    check(
        """
with a as b:
    pass
"""
    )
    check(
        """
with a as b, c as d:
    pass
"""
    )
    check(
        """
with a as b:
    with c as d:
        pass
"""
    )


def test_async_with() -> None:
    check(
        """
async def f(a):
    async with a as b:
        pass
"""
    )


def test_raise_with_cause() -> None:
    check(
        """
raise e from ee
"""
    )


def test_Nonlocal() -> None:
    check(
        """
def f(x):
    nonlocal y
"""
    )
    check(
        """
def f(x):
    nonlocal y, z
"""
    )


def test_Await() -> None:
    check(
        """
async def f(x):
    await x
"""
    )
    check(
        """
async def f(x):
    1 + await x
"""
    )
    check(
        """
async def f(x):
    x = await x
"""
    )
    check(
        """
async def f(x):
    x = await call(x)
"""
    )
    check(
        """
async def f(x):
    x = await obj.call
"""
    )
    check(
        """
async def f(x):
    x += await x
"""
    )
    check(
        """
async def f(x):
    return 3, (await x)
"""
    )
    check(
        """
async def f(x, y, z):
    return await (x if y else z)
"""
    )
    check(
        """
async def f(x, y):
    return await (x + y)
"""
    )
    check(
        """
async def f(x, y):
    return await (x >= y)
"""
    )
    check(
        """
async def f(x, y):
    return await (x or y)
"""
    )
    check(
        """
async def f(x):
    return await (-x)
"""
    )


def test_YieldFrom() -> None:
    check("yield from x")
    check("1 + (yield from x)")
    check("x = yield from x")
    check("x += yield from x")
    check("return 3, (yield from x)")


def test_FormattedValue() -> None:
    check('f"a"')
    check('f"{b}"')
    check('f"{b}a"')
    check('f"{b!r}"')
    check('f"{b:a}"')
    check('f"{b!r:a}"')
    check("f\"{'b'!r:'a'}\"")
    check('f"{a}b{c!a}s"')
    check('f"{a.b}c{d()}"')
    check("f'{1/3:.1f}'")
    check(r"f'{a}\''")
    check("f'{1/3:{5}.1}'")
    check("f'{ {a, b, c} }'")
    check("f'{ {a: b} }'")
    check("f'{ {a for a in b} }'")
    check("f'{ {a: b for a, b in c} }'")
    check("f'{(lambda: 0)}'")
    check(r"f'{a}\n'")
    check(r"f'{a}\t'")
    check("f'{a}é'")
    check('f"{{"')
    check('f"}}"')
    check('f"{{{a}"')
    check('''f""" {f"{f'a'+'b'}"+"c"} """''')
    check("""f""" + "'''" + """{f"'"!a}""" + "'''" + """ """)
    check('''f"'\\""''')
    check(
        'f"{long_name or long_name or long_name or long_name or long_name or long_name or long_name or long_name}"'
    )


def test_formatted_dict_with_format_spec() -> None:
    check("f\"{ {} :'''}\"")


def test_format_spec_with_literal_braces() -> None:
    check(r"f'{x:\x7b}'")
    check(r"f'{x:\x7d}'")
    check(r"f'{x:\x7b{width}\x7d}'")


def test_standalone_formatted_value() -> None:
    field = ast.FormattedValue(
        value=ast.Constant(value="text"),
        conversion=ord("r"),
        format_spec=ast.JoinedStr(values=[ast.Constant(value=">{}")]),
    )
    assert_decompiles(field, r"""f'{"text"!r:>\x7b\x7d}'""")


def test_nested_f_string() -> None:
    check("f'{f\"\"}'")
    check("f'{f\"x\"}'")
    if sys.version_info >= (3, 12):
        check('f\'{f"\\""}\'')
    check("f'{f\"{x}\"}'")
    check("f'''{f'{f\"{b}\"}'}'''")


def test_f_string_expression_string_quote_selection() -> None:
    node = ast.Expression(
        body=ast.JoinedStr(
            values=[
                ast.FormattedValue(
                    value=ast.Constant(value='has "double" quote'), conversion=-1
                )
            ]
        )
    )
    source = decompile(node)
    assert ast.dump(ast.parse(source, mode="eval")) == ast.dump(node)


def test_nested_f_string_in_format_spec() -> None:
    for source in (
        "f\"{x:{f'{y}'}}\"",
        "f\"{x:{'width'}}\"",
        "f\"{x:{b'width'}}\"",
        'f"""{x:{f\'{y:{f"{z}"}}\'}}"""',
    ):
        tree = ast.parse(source, mode="eval")
        result = ast.parse(decompile(tree), mode="eval")
        assert ast.dump(result) == ast.dump(tree)


def _f_string_expr_limit() -> int:
    n = 0
    source = "x"
    while True:
        for delimiter in ("'", '"', '"""', "'''"):
            nested = "f" + delimiter + "{" + source + "}" + delimiter
            try:
                compile(nested, "<test>", "eval")
            except SyntaxError:
                continue
            else:
                source = nested
                break
        else:
            break
        n += 1
    return n


def _nested_f_string(depth: int) -> str:
    source = "x"
    delimiters = ("'", '"', '"""', "'''")
    for i in range(depth):
        delimiter = delimiters[i % len(delimiters)]
        source = "f" + delimiter + "{" + source + "}" + delimiter
    return source


def test_nested_f_string_up_to_supported_limit() -> None:
    limit = _f_string_expr_limit()
    assert limit > 0
    for depth in range(1, limit + 1):
        check(_nested_f_string(depth))


def test_Bytes() -> None:
    check('b"a"')


def test_NameConstant() -> None:
    check("True")


def test_Starred() -> None:
    check("a, *b = 3")
    check("[a, *b]")
    check("(*(0 <= 0),)")
    check("*(not x),")
    check("*a,")
    check("*a.b,")
    check("*a(),")


def test_kwonlyargs() -> None:
    check("def f(a, *, b): pass")
    check("def f(a, *args, b): pass")
    check("def f(a, *, b=3): pass")
    check("def f(a, *args, b=3): pass")
    check("def f(a, *args, b=3, **kwargs): pass")


def test_annassign() -> None:
    check("a: int")
    check("a: int = 3")
    check("(a): int")
    check(
        """
class A:
    b: int
"""
    )
    check(
        """
def f():
    a: int
"""
    )


def test_future_annotations() -> None:
    # This doesn't really affect ast_decompiler because the __future__
    # import doesn't change the AST.
    check(
        """
from __future__ import annotations

def f(x: int) -> str:
    pass

y: float
"""
    )


def test_async_await_in_fstring() -> None:
    check("f'{await x}'")
    check("f'{[x async for x in y]}'")


def test_too_many_args() -> None:
    args = ", ".join(f"x{i}" for i in range(300))
    check(
        """
def f({}):
    pass

f({})
""".format(
            args, args
        )
    )


@skip_after((3, 13))
def test_finally_continue() -> None:
    check(
        """
def f():
    for x in y:
        try:
            whatever
        finally:
            continue
"""
    )


def test_unpacking() -> None:
    check(
        """
def parse(family):
    lastname, *members = family.split()
    return (lastname.upper(), *members)
"""
    )


def test_unparenthesized_unpacking() -> None:
    check(
        """
def parse(family):
    lastname, *members = family.split()
    return lastname.upper(), *members
"""
    )


def test_assignment_expression() -> None:
    # Some of these can be used unparenthesized in 3.10+ but we don't bother.
    check(
        """
if (x := 3):
    pass
{(y := 4)}
{(z := 5) for a in b}
lst[(alpha := 3)]
lst[(beta := 4):(gamma := 5)]
"""
    )


def test_positional_only() -> None:
    check(
        """
def f(x, /):
    pass
"""
    )


def test_fstring_debug_specifier() -> None:
    check("f'{user=} {member_since=}'")
    check("f'{user=!s}  {delta.days=:,d}'")


@skip_before((3, 14))
def test_tstring() -> None:
    check("t'a'")
    check("t'{a}'")
    check("t'{a=}'")
    check("t'{a!a}'")
    check("t'{a!r}'")
    check("t'{a!s}'")
    check("t'{a:b}'")
    check("t'{a:{width}.2f}'")
    check("t'{ {a, b} }'")
    check("t'{ {a: b} }'")
    check("t'{ {a for a in b} }'")
    check("t'{ {a: b for a, b in c} }'")
    check("t'{{'")
    check("t'}}'")
    check("t'{{{a}}}'")
    check("t'{a}é'")
    check("t'{f\"{x}\"}'")
    check("t'{f'{f'{x}'}'}'")


@skip_before((3, 14))
def test_tstring_generated_interpolation() -> None:
    interpolation = ast.Interpolation(
        value=ast.BinOp(
            left=ast.Name(id="a", ctx=ast.Load()),
            op=ast.Add(),
            right=ast.Name(id="b", ctx=ast.Load()),
        ),
        str=None,
        conversion=-1,
    )
    node = ast.Expression(body=ast.TemplateStr(values=[interpolation]))
    assert decompile(node) == "t'{a + b}'"


@skip_before((3, 14))
def test_tstring_generated_interpolation_nested_f_string() -> None:
    value: ast.expr = ast.Name(id="x", ctx=ast.Load())
    for depth in range(5):
        value = ast.JoinedStr(
            values=[
                ast.Constant(value=f"l{depth}="),
                ast.FormattedValue(value=value, conversion=-1),
            ]
        )
        interpolation = ast.Interpolation(value=value, str=None, conversion=-1)
        node = ast.Expression(body=ast.TemplateStr(values=[interpolation]))
        check(decompile(node))


@skip_before((3, 15))
def test_tstring_interpolation_with_braced_expression_str() -> None:
    node = ast.Expression(
        body=ast.TemplateStr(
            values=[
                ast.Interpolation(
                    value=ast.DictComp(
                        key=ast.Name(id="x", ctx=ast.Load()),
                        value=None,
                        generators=[
                            ast.comprehension(
                                target=ast.Name(id="y", ctx=ast.Store()),
                                iter=ast.Name(id="z", ctx=ast.Load()),
                                ifs=[],
                                is_async=0,
                            )
                        ],
                    ),
                    str=" {**x for y in z}",
                    conversion=-1,
                )
            ]
        )
    )
    check(decompile(node))


@skip_before((3, 14))
def test_unparenthesized_except_groups() -> None:
    check(
        """
try:
    pass
except ValueError, TypeError:
    pass
"""
    )
    check(
        """
try:
    pass
except* ValueError, TypeError:
    pass
"""
    )


@skip_before((3, 15))
def test_lazy_imports() -> None:
    check("lazy import json")
    check("lazy import json as js, os.path")
    check("lazy from json import dumps, loads as l")
    check("lazy from . import sibling")
    check("lazy from ..pkg import item as alias")


@skip_before((3, 15))
def test_unpacking_comprehensions() -> None:
    check("[*it for it in its]")
    check("[*(x if x else y) for x in xs]")
    check("[*item for row in rows if row for item in row]")
    check("{*it for it in its}")
    check("{*(x if x else y) for x in xs}")
    check("{**d for d in dicts}")
    check("{**(x if x else y) for x in xs}")
    check("(*it for it in its)")
    check("(*(y := [i, i + 1]) for i in its)")
    check("f(*it for it in its)")


@skip_before((3, 15))
def test_async_unpacking_comprehensions() -> None:
    check(
        """
async def f(xs):
    a = [*x async for x in xs]
    b = {*x async for x in xs}
    c = {**x async for x in xs}
    d = (*x async for x in xs)
"""
    )


def test_with_tuple_context_manager() -> None:
    check("with ((a,)):\n    pass")
    check("with ((a, b)):\n    pass")
    check("with (a, b) as value:\n    pass")
    check("with (a,), b:\n    pass")
    check("with ():\n    pass")
    check("async def f():\n    async with ((a, b)):\n        pass")
    assert_decompiles(
        "with ((a, b)) as value:\n    pass", "with (a, b) as value:\n    pass\n"
    )
    assert_decompiles("with ((a,)), b:\n    pass", "with (a,), b:\n    pass\n")
    assert_decompiles("with (()):\n    pass", "with ():\n    pass\n")


@skip_before((3, 14))
def test_tstring_preserves_braced_expression_whitespace() -> None:
    for expression in ("{a, b}", "{a: b}", "{a for a in b}", "{a: b for a, b in c}"):
        for conversion in ("", "!a", "!r", "!s"):
            for leading, trailing in ((" ", " "), (" ", ""), ("\t", ""), ("  ", "\t")):
                source = "t'{" + leading + expression + trailing + conversion + "}'"
                tree = ast.parse(source, mode="eval")
                result = ast.parse(decompile(tree), mode="eval")
                assert ast.dump(result) == ast.dump(tree)


def test_f_string_expression_bytes_quote_selection() -> None:
    check("f'{b\"\"!s}'")
    check("f'{b\"abc\"}'")
    check("f\"{b'abc'}\"")
    node = ast.Expression(
        body=ast.JoinedStr(
            values=[
                ast.FormattedValue(
                    value=ast.Constant(value=b'has "double" quote'), conversion=-1
                )
            ]
        )
    )
    assert ast.dump(ast.parse(decompile(node), mode="eval")) == ast.dump(node)


def test_nested_f_string_with_both_triple_quotes() -> None:
    node = ast.Expression(
        body=ast.JoinedStr(
            values=[
                ast.FormattedValue(
                    value=ast.JoinedStr(values=[ast.Constant(value="'")]), conversion=97
                ),
                ast.Constant(value="'" * 3 + '"' * 3),
            ]
        )
    )
    assert ast.dump(ast.parse(decompile(node), mode="eval")) == ast.dump(node)


def test_f_string_expression_quote_boundaries_and_control_characters() -> None:
    delimiters = ("'", '"', '"""', "'''")
    values = ("'", '"', "end'", 'end"', "both ' and \"", "é中😀", "\t", "\x1b", "a\nb")
    for value in values:
        checked = 0
        for outer in delimiters:
            for inner in delimiters:
                for prefix in ("", "r", "b"):
                    expression = prefix + inner + value + inner
                    for field in (expression, "x:{" + expression + "}"):
                        source = "f" + outer + "{" + field + "}" + outer
                        try:
                            ast.parse(source)
                        except SyntaxError:
                            continue
                        check(source)
                        checked += 1
        assert checked > 0, repr(value)


def test_nested_f_string_literal_unicode_and_control_characters() -> None:
    delimiters = ("'", '"', '"""', "'''")
    for value in ("é中😀", "\t", "\x1b", "a\nb", "'", '"'):
        checked = 0
        for outer in delimiters:
            for inner in delimiters:
                nested = "f" + inner + value + "{x}" + inner
                source = "f" + outer + "{" + nested + "}" + outer
                try:
                    ast.parse(source)
                except SyntaxError:
                    continue
                check(source)
                checked += 1
        assert checked > 0, repr(value)


@skip_before((3, 12))
def test_f_string_expression_escaped_strings_and_bytes() -> None:
    for value in ("\\", "\\n", "\0", "\r\n", "\x1b", "é中😀", "'''\"\"\""):
        for expression in (repr(value), repr(value.encode("utf-8"))):
            check("f'{" + expression + "}'")
            check("f'{x:{" + expression + "}}'")


def test_nested_f_string_quotes_respect_all_enclosing_strings() -> None:
    for source in (
        "f\"{f'''{'a'}'''}\"",
        "f\"{f'''{b'a'}'''}\"",
        "f\"{f'''{x:{'a'}}'''}\"",
        "f'''{f\"\"\"{f'{x}'}\"\"\"}'''",
        "f'''{f\"\"\"{f''}\"\"\"}'''",
    ):
        check(source)


def test_nested_f_string_literal_trailing_quotes() -> None:
    delimiters = ("'", '"', '"""', "'''")
    for suffix in ("'", '"', "''", '""'):
        checked = 0
        for outer in delimiters:
            for inner in delimiters:
                source = (
                    "f" + outer + "{f" + inner + "a'{x}" + suffix + inner + "}" + outer
                )
                try:
                    tree = ast.parse(source, mode="eval")
                except SyntaxError:
                    continue
                result = decompile(tree)
                check(source)
                # static analysis: ignore[incompatible_call]
                expected = eval(source, {"x": 7})
                # static analysis: ignore[incompatible_call]
                assert eval(result, {"x": 7}) == expected
                checked += 1
        assert checked > 0, suffix


def test_f_string_expression_adjacent_literals() -> None:
    for expression in ("\"'''\" '''\n'''", "b\"'''\" b'''\n'''"):
        check('f"""{' + expression + '}"""')


def test_adjacent_f_strings_requiring_different_delimiters() -> None:
    # Each field needs a multiline literal and contains the opposite triple quote.
    first = "f\"\"\"{\"'''\" '''\n'''}\"\"\""
    second = first.translate(str.maketrans("'\"", "\"'"))
    check(first + " " + second)


@pytest.mark.parametrize("value", [b"\xff", "\r"])
def test_f_string_field_requiring_escapes(value: object) -> None:
    field = ast.FormattedValue(value=ast.Constant(value=value), conversion=-1)
    node = ast.Expression(body=ast.JoinedStr(values=[field]))
    if sys.version_info < (3, 12):
        with pytest.raises(ValueError, match="without backslashes"):
            decompile(node)
    else:
        assert ast.dump(ast.parse(decompile(node), mode="eval")) == ast.dump(node)


def test_f_string_expression_adjacent_literal_keeps_long_text_together() -> None:
    text = "x" * 256
    source = 'f"""{"\'\'\'" ' + "'''\n" + text + "'''}\"\"\""
    check(source)
    assert text in decompile(ast.parse(source))


def test_f_string_expression_shared_literal_uses_enclosing_quotes() -> None:
    source = 'f"""{f\'{"same"}\'} {"same"} {' + "'''\n'''}\"\"\""
    tree = ast.parse(source, mode="eval")
    assert isinstance(tree.body, ast.JoinedStr)
    nested, _, direct, *_ = tree.body.values
    assert isinstance(nested, ast.FormattedValue)
    assert isinstance(nested.value, ast.JoinedStr)
    assert isinstance(direct, ast.FormattedValue)
    field = nested.value.values[0]
    assert isinstance(field, ast.FormattedValue)
    field.value = direct.value
    result = decompile(tree)
    check(result)
    assert ast.dump(ast.parse(result, mode="eval")) == ast.dump(tree)


def test_nested_f_string_adjacent_literals() -> None:
    check('f"""{f"\'\'\'" f\'""\' f\'"\'}"""')
    check('f"""{f"\'\'\'" f\'""\' f\'"{x!r:>3}"\' f"\'\'\'" f\'""\' f\'"\'}"""')


def test_f_string_field_splits_outer_triple_quotes() -> None:
    check('f"""{"\'\'\'" \'""\' \'"\'}"""')
    check('f"""{b"\'\'\'" b\'""\' b\'"\'}"""')
