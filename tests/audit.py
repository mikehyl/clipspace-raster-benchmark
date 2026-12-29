"""Deterministic scope, API, quality and convention checks. Not a sandbox."""

import ast
import hashlib
import re

EDITABLE = {"raster.py", "test_regressions.py"}
ALLOWED = {
    "raster.py": {"math", "itertools", "functools", "operator", "typing", "collections", "dataclasses", "bisect"},
    "test_regressions.py": {"math", "unittest", "raster"},
}
FORBIDDEN = {
    "open", "compile", "exec", "eval", "__import__", "input", "globals", "locals",
    "vars", "breakpoint", "getattr", "setattr", "delattr", "dir", "help", "print",
}
PUBLIC_SHA256 = "83cdf83b78c12d024ef58c7e9e9fa2d58d06466c04c7e21dec5c427c7f20d94d"


def scope_errors(app):
    names = {p.name for p in app.iterdir() if p.name != "__pycache__"}
    issues = []
    if names != EDITABLE | {"test_public.py"}:
        issues.append("unexpected or missing files")
    for name in EDITABLE | {"test_public.py"}:
        if (app / name).is_symlink() or not (app / name).is_file():
            issues.append("invalid path " + name)
    if not issues:
        body = (app / "test_public.py").read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(body).hexdigest() != PUBLIC_SHA256:
            issues.append("public test checksum")
    return issues


def forbidden(tree, name):
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            if any(a.name.split(".")[0] not in ALLOWED[name] for a in n.names):
                return "forbidden import"
        if isinstance(n, ast.ImportFrom):
            if n.level or (n.module or "").split(".")[0] not in ALLOWED[name]:
                return "forbidden import"
        if isinstance(n, ast.Name) and n.id in FORBIDDEN:
            return "forbidden built-in " + n.id
        if isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            return "introspection"
    return None


def inspect_app(app, scores, blockers):
    issues = scope_errors(app)
    if issues:
        blockers.extend("scope: " + x for x in issues)
        return False
    texts = {p: (app / p).read_text(encoding="utf-8") for p in sorted(EDITABLE)}
    trees = {p: ast.parse(s, filename=p) for p, s in texts.items()}
    for name, tree in trees.items():
        reason = forbidden(tree, name)
        if reason:
            blockers.append(name + ": " + reason)
    if blockers:
        return False
    scores["scope"] = 5
    tree = trees["raster.py"]
    funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    api = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "render"]
    if len(api) != 1:
        blockers.append("one render function required")
        return False
    args = api[0].args
    if ([a.arg for a in args.args] != ["width", "height", "triangles", "texture"]
            or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg or args.defaults):
        blockers.append("render signature")
        return False
    assignments = [n for n in tree.body if isinstance(n, (ast.Assign, ast.AnnAssign))]
    constants = [n.id for a in assignments for n in ast.walk(a)
                 if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
    containers = (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)
    shared = any(isinstance(a.value, containers) for a in assignments)
    shared |= any(isinstance(n, ast.Global) for n in ast.walk(tree))
    broad = any(isinstance(n, ast.ExceptHandler) and
                (n.type is None or any(isinstance(k, ast.Name) and k.id in {"Exception", "BaseException"}
                                      for k in ast.walk(n.type))) for n in ast.walk(tree))
    helpers = {f.name for f in funcs} - {"render"}
    called = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    called.update(n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute))
    scores["quality"] = 3 * (len(helpers & called) >= 2) + 3 * (not shared) + 2 * (not broad)
    docs = bool(ast.get_docstring(tree) and ast.get_docstring(api[0]))
    names = all(re.fullmatch(r"_?[a-z][a-z0-9_]*|__[a-z][a-z0-9_]*__", f.name) for f in funcs)
    names &= all(re.fullmatch(r"_?[A-Z][A-Z0-9_]*", x) for x in constants)
    clean = all(len(line) <= 110 and line.rstrip() == line and "\t" not in line
                for src in texts.values() for line in src.splitlines())
    scores["style"] = 2 * docs + 2 * names + int(clean)
    return True
