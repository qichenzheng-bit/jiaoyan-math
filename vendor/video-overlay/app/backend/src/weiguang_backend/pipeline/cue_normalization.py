"""Conservative source normalization before the existing static checks.

Never execute model code, invent a mathematical expression or remove nonempty
caption information. The original validator remains the final authority.
"""
from __future__ import annotations

import ast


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


def normalize_cue_blocks(blocks, log=None):
    result = []
    total = 0
    for name, code in blocks:
        fixed, count = normalize_cue_source(code)
        result.append((name, fixed))
        total += count
    if total and log:
        log("校验", f"程序已规范化 {total} 处口播参数（未额外调用 AI）")
    return result
