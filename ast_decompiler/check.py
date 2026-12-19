import ast
from ast_decompiler import decompile
import difflib


def check(code: str, line_length=100) -> None:
    """Checks that the code remains the same when decompiled and re-parsed."""
    tree = ast.parse(code, type_comments=True)

    # we support type_comments but not type_ignores because our generated source has different line numbers
    tree.type_ignores = []

    new_code = decompile(tree, line_length=line_length)

    try:
        new_tree = ast.parse(new_code, type_comments=True)
    except SyntaxError as e:
        if e.lineno is None:
            raise
        print(">>> syntax error:")
        lineno = e.lineno - 1
        min_lineno = max(0, lineno - 3)
        max_lineno = lineno + 3
        for line in new_code.splitlines()[min_lineno:max_lineno]:
            print(line)
        raise

    dumped = ast.dump(tree)
    new_dumped = ast.dump(new_tree)

    if dumped != new_dumped:
        print(code)
        print(new_code)
        for line in difflib.unified_diff(dumped.split(), new_dumped.split()):
            print(line)
        assert False, f"{dumped} != {new_dumped}"
