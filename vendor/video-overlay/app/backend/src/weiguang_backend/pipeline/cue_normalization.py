"""Conservative source normalization before the existing static checks.

Never execute model code, invent a mathematical expression or remove nonempty
caption information. The original validator remains the final authority.
"""
from __future__ import annotations

import ast
import re


def _string(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def normalize_cue_source(source: str) -> tuple[str, int]:
    """Canonicalize unambiguous literal start_cue calls only.

    AST columns are UTF-8 byte offsets; patch only the call, not the whole file.
    Dynamic values, ambiguous arguments and unknown options are left for validation.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return source, 0
    data = source.encode("utf-8")
    offsets = [0]
    for line in data.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    edits = []
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef) or not any(
            getattr(base, "id", getattr(base, "attr", "")) == "AuthoredScene"
            for base in cls.bases
        ):
            continue
        for construct in cls.body:
            if not isinstance(construct, ast.FunctionDef) or construct.name != "construct":
                continue
            for stmt in construct.body:
                node = stmt.value if isinstance(stmt, ast.Expr) else None
                if not isinstance(node, ast.Call):
                    continue
                fn = node.func
                if not (isinstance(fn, ast.Attribute) and fn.attr == "start_cue"
                        and isinstance(fn.value, ast.Name) and fn.value.id == "self"):
                    continue
                if len(node.args) not in (2, 3) or not all(_string(a) for a in node.args):
                    continue
                keys = [k.arg for k in node.keywords]
                if (len(keys) != len(set(keys)) or
                        any(k not in {"caption_math", "caption_text", "tts_text", "pause_before_seconds"} for k in keys)):
                    continue
                options = {k.arg: k.value for k in node.keywords}
                math = options.get("caption_math")
                if math is not None and not _string(math):
                    continue
                args = list(node.args)
                if len(args) == 2:
                    args.append(math if math is not None else ast.Constant(""))
                elif math is not None and args[2].value != math.value:
                    # Only an empty duplicate is redundant. Never choose between
                    # different nonempty formulas.
                    if math.value == "":
                        pass
                    elif args[2].value == "":
                        args[2] = math
                    else:
                        continue
                keywords = [k for k in node.keywords if k.arg != "caption_math"
                            and not (k.arg in {"caption_text", "tts_text"}
                                     and _string(k.value) and not k.value.value.strip())]
                if args == node.args and keywords == node.keywords:
                    continue
                replacement = ast.unparse(ast.Call(func=fn, args=args, keywords=keywords))
                start = offsets[node.lineno - 1] + node.col_offset
                end = offsets[node.end_lineno - 1] + node.end_col_offset
                edits.append((start, end, replacement.encode("utf-8")))
    for start, end, replacement in sorted(edits, reverse=True):
        data = data[:start] + replacement + data[end:]
    result = data.decode("utf-8")
    if edits:
        try:
            ast.parse(result)
        except SyntaxError:
            return source, 0
    return result, len(edits)


def normalize_board_helper_source(source: str) -> tuple[str, int]:
    """Repair only verified helper aliases and a redundant single play wrapper.

    Explicit imports are required; do not guess user-defined or dynamically
    rebound helpers, dimensions, missing bounds or the intended animation.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return source, 0
    aliases = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "animation_engine.code.board_kit":
            for item in stmt.names:
                if item.name in {"highlight_clause", "math_axes_box"}:
                    aliases[item.asname or item.name] = item.name
    if not aliases:
        return source, 0
    # Reject shadowed aliases rather than rewriting a possibly different function.
    shadowed = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del))}
    shadowed.update(n.arg for n in ast.walk(tree) if isinstance(n, ast.arg))
    shadowed.update(n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))
    aliases = {k: v for k, v in aliases.items() if k not in shadowed}
    data = source.encode("utf-8")
    offsets = [0]
    for line in data.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    edits = []
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef) or not any(
            getattr(base, "id", getattr(base, "attr", "")) == "AuthoredScene"
            for base in cls.bases
        ):
            continue
        for construct in cls.body:
            if not isinstance(construct, ast.FunctionDef) or construct.name != "construct":
                continue
            for stmt in construct.body:
                call = stmt.value if isinstance(stmt, (ast.Expr, ast.Assign, ast.AnnAssign)) else None
                if not isinstance(call, ast.Call):
                    continue
                replacement = None
                if (isinstance(stmt, ast.Expr) and isinstance(call.func, ast.Attribute)
                        and isinstance(call.func.value, ast.Name) and call.func.value.id == "self"
                        and call.func.attr == "play" and len(call.args) == 1 and not call.keywords):
                    nested = call.args[0]
                    if (isinstance(nested, ast.Call) and isinstance(nested.func, ast.Name)
                            and aliases.get(nested.func.id) == "highlight_clause"
                            and nested.args and isinstance(nested.args[0], ast.Name)
                            and nested.args[0].id == "self"):
                        replacement = nested
                elif isinstance(call.func, ast.Name) and aliases.get(call.func.id) == "math_axes_box":
                    names = [k.arg for k in call.keywords]
                    mapping = {"width": "x_length", "height": "y_length"}
                    new_names = [mapping.get(k, k) for k in names]
                    if (None not in names and len(names) == len(set(new_names))
                            and names != new_names):
                        replacement = ast.Call(func=call.func, args=call.args,
                                               keywords=[ast.keyword(arg=key, value=kw.value)
                                                         for key, kw in zip(new_names, call.keywords)])
                if replacement is not None:
                    start = offsets[call.lineno - 1] + call.col_offset
                    end = offsets[call.end_lineno - 1] + call.end_col_offset
                    edits.append((start, end, ast.unparse(replacement).encode("utf-8")))
    for start, end, replacement in sorted(edits, reverse=True):
        data = data[:start] + replacement + data[end:]
    result = data.decode("utf-8")
    if edits:
        try:
            ast.parse(result)
        except SyntaxError:
            return source, 0
    return result, len(edits)



def normalize_simple_fraction_source(source: str) -> tuple[str, int]:
    """Only normalize literal, isolated one-variable/integer divisions.

    Never guess products, chained division, powers, function scope, subscripts
    or LaTeX commands. Only an entire math literal or an entire parenthesized
    atom of the form (x/2026) is eligible. Static validation remains authoritative.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return source, 0
    # MathTex is a verified engine symbol; do not rewrite shadowed aliases.
    names = {"MathTex", "SingleStringMathTex"}
    shadowed = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del))}
    shadowed.update(n.arg for n in ast.walk(tree) if isinstance(n, ast.arg))
    shadowed.update(n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)))
    names -= shadowed
    atom = r"(?:[A-Za-z]|\d+)"
    fraction = re.compile(r"(" + atom + r")\s*/\s*(" + atom + r")")
    # Parenthesized atom is safe even inside a function or a larger formula.
    # No backslash directly before '('; do not rewrite LaTeX delimiters.
    parenthesized = re.compile(r"(?<!\\)\(\s*(" + atom + r")\s*/\s*(" + atom + r")\s*\)")
    data = source.encode("utf-8")
    offsets = [0]
    for line in data.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    edits = {}
    def transform(node):
        if not _string(node):
            return
        value = node.value
        if not value.isascii() or r"\text" in value or r"\operatorname" in value:
            return
        match = fraction.fullmatch(value.strip())
        def tex(m):
            return r"\frac{" + m.group(1) + "}{" + m.group(2) + "}"
        fixed = tex(match) if match else parenthesized.sub(lambda m: "(" + tex(m) + ")", value)
        if fixed == value:
            return
        start = offsets[node.lineno - 1] + node.col_offset
        end = offsets[node.end_lineno - 1] + node.end_col_offset
        edits[(start, end)] = repr(fixed).encode("utf-8")
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef) or not any(
            getattr(base, "id", getattr(base, "attr", "")) == "AuthoredScene" for base in cls.bases
        ):
            continue
        for construct in cls.body:
            if not isinstance(construct, ast.FunctionDef) or construct.name != "construct":
                continue
            for node in ast.walk(construct):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in names:
                    for arg in node.args:
                        transform(arg)
                elif isinstance(node, ast.Tuple) and len(node.elts) == 2 and _string(node.elts[0]) and node.elts[0].value in ("m", "math"):
                    transform(node.elts[1])
    for (start, end), replacement in sorted(edits.items(), reverse=True):
        data = data[:start] + replacement + data[end:]
    result = data.decode("utf-8")
    if edits:
        try:
            ast.parse(result)
        except SyntaxError:
            return source, 0
    return result, len(edits)


def normalize_cue_blocks(blocks, log=None):
    result = []
    total = 0
    helper_total = 0
    fraction_total = 0
    for name, code in blocks:
        fixed, count = normalize_cue_source(code)
        fixed, helpers = normalize_board_helper_source(fixed)
        fixed, fractions = normalize_simple_fraction_source(fixed)
        fraction_total += fractions
        result.append((name, fixed))
        total += count
        helper_total += helpers
    if total and log:
        log("校验", f"程序已规范化 {total} 处口播参数（未额外调用 AI）")
    if helper_total and log:
        log("校验", f"程序已规范化 {helper_total} 处确定性辅助接口错误（未额外调用 AI）")
    if fraction_total and log:
        log("校验", f"程序已规范化 {fraction_total} 处无歧义的斜杠分式（未额外调用 AI）")
    return result
