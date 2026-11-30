#!/usr/bin/env python3
"""Generate a precise public-API manifest for the server-side Python bridge.

Parses the bridge source with AST and classifies every public operation with a
stable identifier so tests can reference an operation independently of source
line numbers.

Kinds: function, class, constructor, method, classmethod, staticmethod,
       property, extension_class, extension_function, extension_method.

Output: tests/integration/python_api_manifest.json  { operations: [ {id, module, owner, name, kind, args, has_setter} ], totals: {...} }
"""
import ast
import json
import os
import sys

BRIDGE = os.path.join("src", "main", "resources", "python", "bridge")
OUT = os.path.join("tests", "integration", "python_api_manifest.json")

CORE_MODULES = ["api", "decorators", "errors", "helpers", "types", "utils", "wrappers", "connection"]


def _sig(node):
    a = node.args
    parts = []
    posonly = getattr(a, "posonlyargs", [])
    allpos = list(posonly) + list(a.args)
    defaults = [None] * (len(allpos) - len(a.defaults)) + list(a.defaults)
    for arg, d in zip(allpos, defaults):
        nm = arg.arg
        if d is not None:
            nm += "=?"
        parts.append(nm)
    if a.vararg:
        parts.append("*" + a.vararg.arg)
    elif a.kwonlyargs:
        parts.append("*")
    for arg, d in zip(a.kwonlyargs, a.kw_defaults):
        nm = arg.arg + ("=?" if d is not None else "")
        parts.append(nm)
    if a.kwarg:
        parts.append("**" + a.kwarg.arg)
    return "(" + ", ".join(parts) + ")"


def _kind(m):
    decs = set()
    for d in m.decorator_list:
        if isinstance(d, ast.Name):
            decs.add(d.id)
        elif isinstance(d, ast.Attribute):
            decs.add(d.attr)
    if "property" in decs:
        return "property"
    if "classmethod" in decs:
        return "classmethod"
    if "staticmethod" in decs:
        return "staticmethod"
    return "method"


def _has_property_setter(cls, name):
    for m in cls.body:
        if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name == name:
            for d in m.decorator_list:
                # @name.setter
                if isinstance(d, ast.Attribute) and d.attr == "setter":
                    return True
    return False


def parse_file(path, module, prefix=""):
    ops = []
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("_"):
                continue
            ops.append({
                "id": f"{prefix}{module}.{node.name}",
                "module": module, "owner": None, "name": node.name,
                "kind": "function", "args": _sig(node),
            })
        elif isinstance(node, ast.ClassDef):
            if node.name.startswith("_"):
                continue
            ops.append({
                "id": f"{prefix}{module}.{node.name}",
                "module": module, "owner": None, "name": node.name,
                "kind": "class", "args": "",
            })
            for m in node.body:
                if not isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if m.name.startswith("_"):
                    if m.name == "__init__":
                        ops.append({
                            "id": f"{prefix}{module}.{node.name}.__init__",
                            "module": module, "owner": node.name, "name": "__init__",
                            "kind": "constructor", "args": _sig(m),
                        })
                    continue
                k = _kind(m)
                ent = {
                    "id": f"{prefix}{module}.{node.name}.{m.name}",
                    "module": module, "owner": node.name, "name": m.name,
                    "kind": k, "args": _sig(m),
                }
                if k == "property":
                    ent["has_setter"] = _has_property_setter(node, m.name)
                ops.append(ent)
    return ops


def main():
    ops = []
    for mod in CORE_MODULES:
        p = os.path.join(BRIDGE, mod + ".py")
        if os.path.exists(p):
            ops.extend(parse_file(p, mod))
    # Extensions
    extdir = os.path.join(BRIDGE, "extensions")
    if os.path.isdir(extdir):
        for fn in sorted(os.listdir(extdir)):
            if not fn.endswith(".py") or fn in ("__init__.py",):
                continue
            mod = "extensions." + fn[:-3]
            ops.extend(parse_file(os.path.join(extdir, fn), mod, prefix=""))

    # de-duplicate by id
    seen = {}
    for o in ops:
        seen[o["id"]] = o
    ops = sorted(seen.values(), key=lambda o: o["id"])

    from collections import Counter
    kinds = Counter(o["kind"] for o in ops)
    ext = sum(1 for o in ops if o["module"].startswith("extensions."))
    core = len(ops) - ext

    doc = {
        "total_operations": len(ops),
        "core_operations": core,
        "extension_operations": ext,
        "by_kind": dict(kinds),
        "operations": ops,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    print(json.dumps({"total": len(ops), "core": core, "extensions": ext,
                      "by_kind": dict(kinds)}, indent=1))


if __name__ == "__main__":
    sys.exit(main())
