"""Quote selection for f-strings and string literals in replacement fields."""

import ast
import re
from typing import Dict, Optional, Sequence, Tuple

# Delimiters are ordered from outermost to innermost.
_Delimiters = Tuple[str, ...]
_Groups = Sequence[Tuple[str, Sequence[ast.expr]]]
_LiteralParts = Sequence[Tuple[str, str]]


def _escape_quoted_text(text: str, quote: str) -> str:
    return text.encode("unicode-escape").decode("ascii").replace(quote, "\\" + quote)


class _FStringQuotes:
    """Python 3.12+ allows fields to reuse the enclosing delimiter."""

    delimiter = "'"
    disable_field_wrapping: bool = False

    def groups_for(self, node: ast.JoinedStr, outer: _Delimiters) -> _Groups:
        return [(self.delimiter, node.values)]

    def literal_parts(
        self, node: ast.Constant, text: str, active: _Delimiters
    ) -> _LiteralParts:
        return [('"', _escape_quoted_text(text, '"'))]

    def escape_text(self, text: str, active: Sequence[str]) -> str:
        delimiter = active[-1] if active else self.delimiter
        return _escape_quoted_text(text, delimiter[0])


class _LegacyFStringQuotes(_FStringQuotes):
    """Choose quotes together: before Python 3.12, every outer quote matters."""

    disable_field_wrapping = True
    _delimiters = ("'", '"', '"""', "'''")

    def __init__(self) -> None:
        # A caller-built AST can reuse a node in different replacement fields.
        self.groups: Dict[Tuple[ast.JoinedStr, _Delimiters], _Groups] = {}
        self.literals: Dict[Tuple[ast.Constant, _Delimiters], _LiteralParts] = {}

    def groups_for(self, node: ast.JoinedStr, outer: _Delimiters) -> _Groups:
        if not outer:
            self.groups.clear()
            self.literals.clear()
            if not self._build(node, outer):
                raise ValueError("cannot quote f-string expression without backslashes")
        return self.groups[node, outer]

    def literal_parts(
        self, node: ast.Constant, text: str, active: _Delimiters
    ) -> _LiteralParts:
        return self.literals[node, active]

    def escape_text(self, text: str, active: Sequence[str]) -> str:
        if len(active) > 1:
            return text  # Nested literal text is also inside the outer expression.
        return super().escape_text(text, active)

    def _build(self, node: ast.JoinedStr, outer: _Delimiters) -> bool:
        delimiter = self._find_delimiter(node.values, outer)
        if delimiter is not None:
            self.groups[node, outer] = [(delimiter, node.values)]
            return True
        groups = self._split_groups(node.values, outer)
        if groups is None:
            return False
        self.groups[node, outer] = groups
        return True

    def _split_groups(
        self, values: Sequence[ast.expr], outer: _Delimiters
    ) -> Optional[_Groups]:
        # The parser merges adjacent f-strings into one JoinedStr. The merged
        # text and fields may require different delimiters even at the top level.
        parts: list[ast.expr] = []
        for value in values:
            if (
                isinstance(value, ast.Constant)
                and isinstance(value.value, str)
                and self._find_delimiter([value], outer) is None
            ):
                parts.extend(
                    ast.Constant(value=text)
                    for text in re.findall(r"['\"\n]|[^'\"\n]+", value.value)
                )
            else:
                parts.append(value)

        groups: list[Tuple[str, Sequence[ast.expr]]] = []
        group: list[ast.expr] = []
        for part in parts:
            if (
                group
                and isinstance(group[-1], ast.Constant)
                and isinstance(part, ast.Constant)
            ):
                group[-1] = ast.Constant(value=group[-1].value + part.value)
            else:
                group.append(part)
            delimiter = self._find_delimiter(group, outer)
            if delimiter is not None:
                groups.append((delimiter, group))
                group = []
            elif self._find_delimiter(group, outer, closing=False) is None:
                return None
            # A trailing quote may require more text or a field before closing.
        # An empty f-string still needs a delimiter. If none fit, make
        # the enclosing string try a different quote instead of emitting nothing.
        if group or not groups:
            return None
        return groups

    def _find_delimiter(
        self, values: Sequence[ast.expr], outer: _Delimiters, closing: bool = True
    ) -> Optional[str]:
        for delimiter in self._delimiters:
            if any(quote in delimiter for quote in outer):
                continue
            active = outer + (delimiter,)
            if self._contents_fit(values, active, closing=closing):
                return delimiter
        return None

    def _contents_fit(
        self,
        values: Sequence[ast.expr],
        active: _Delimiters,
        closing: bool = False,
        is_format_spec: bool = False,
    ) -> bool:
        for index, value in enumerate(values):
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                if len(active) == 1:
                    continue  # Outermost literal text can escape any quotes.
                text = value.value
                if "\\" in text or "\0" in text or "\r" in text:
                    return False
                if is_format_spec and ("{" in text or "}" in text):
                    return False  # Literal braces in format specs need escapes.
                if any(quote in text for quote in active):
                    return False
                if "\n" in text and any(len(quote) == 1 for quote in active):
                    return False
                if closing and index == len(values) - 1:
                    if text.endswith(active[-1][0]):
                        return False
            elif isinstance(value, ast.FormattedValue):
                if not self._expression_fits(value.value, active):
                    return False
                spec = value.format_spec
                if isinstance(spec, ast.JoinedStr):
                    if not self._contents_fit(spec.values, active, is_format_spec=True):
                        return False
                elif isinstance(spec, ast.Constant):
                    if not self._contents_fit([spec], active, is_format_spec=True):
                        return False
        return True

    def _expression_fits(self, node: ast.AST, active: _Delimiters) -> bool:
        pending = [node]
        while pending:
            child = pending.pop()
            if isinstance(child, ast.JoinedStr):
                if not self._build(child, active):
                    return False
            elif isinstance(child, ast.Constant) and isinstance(
                child.value, (str, bytes)
            ):
                text = child.value
                if isinstance(text, bytes):
                    if not text.isascii():
                        return False
                    text = text.decode("ascii")
                if not self._plan_literal(child, text, active):
                    return False
            else:
                pending.extend(ast.iter_child_nodes(child))
        return True

    def _plan_literal(self, node: ast.Constant, text: str, active: _Delimiters) -> bool:
        if "\\" in text or "\0" in text or "\r" in text:
            return False

        single_quote_active = any(len(quote) == 1 for quote in active)
        candidates = []
        for delimiter in self._delimiters:
            if any(quote in delimiter for quote in active):
                continue
            # The inner delimiter takes precedence if it is a prefix of
            # an outer triple quote.
            forbidden = (delimiter,) + active
            if single_quote_active or len(delimiter) == 1:
                forbidden += ("\n",)
            candidates.append(
                (delimiter, re.compile("|".join(map(re.escape, forbidden))))
            )
        if not candidates:
            return False

        if not text:
            self.literals[node, active] = [(candidates[0][0], "")]
            return True

        # Emit the longest prefix that fits under any delimiter. Trimming a
        # valid token from the left also leaves a valid suffix, so each cut can
        # be chosen independently.
        parts = []
        start = 0
        while start < len(text):
            best_end = start
            best_delimiter = ""
            for delimiter, forbidden_pattern in candidates:
                match = forbidden_pattern.search(text, start)
                # A token may contain the first two characters of an outer
                # triple quote. Split before the third to break the sequence.
                end = match.end() - 1 if match else len(text)
                if len(delimiter) == 3:
                    while end > start and text[end - 1] == delimiter[0]:
                        end -= 1
                if end > best_end:
                    best_end = end
                    best_delimiter = delimiter
                    if end == len(text):
                        break
            if best_end == start:
                return False
            parts.append((best_delimiter, text[start:best_end]))
            start = best_end
        self.literals[node, active] = parts
        return True
