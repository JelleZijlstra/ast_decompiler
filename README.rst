**************
ast_decompiler
**************

ast_decompiler is a module for generating Python code given an AST.

A usage example::

    >> import ast
    >> from ast_decompiler import decompile

    >> decompile(ast.parse('(a + b) * c'))
    (a + b) * c

This module supports Python 3.9 through 3.15.

Installation
============

You can install ``ast_decompiler`` directly from PyPI using ``uv``::

    uv pip install ast_decompiler

====================
Tests and formatting
====================

To run the tests, install the test dependencies in a virtual environment with
``pip install -r test_requirements.txt``. Then, either use ``tox``, or simply run
``pytest tests/``.

The code is formatted with Black.
