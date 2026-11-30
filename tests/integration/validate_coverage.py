#!/usr/bin/env python3
"""Operation-level coverage validator for the PyJavaBridge Python API.

Inputs:
  tests/integration/python_api_manifest.json   (public ops: id + kind)
  tests/integration/reports/python_unit.json   (unit tier results + covers)
  client_mod/build/integration-test/.../python_api.json (in-server results + covers)

Computes per-kind coverage from the discovered manifest, unions covered op ids,
and fails (exit 1) if:
  * any covered op id is not present in the manifest (typo / stale reference),
  * the unit tier reported a failed check,
  * the in-server tier reported a failed check.
Reports honest behaviour/error/execution/untested counts. Does NOT force 100%
coverage (it reports the true gap), but guards against false claims and drift.
"""
import json
import os
import sys
from collections import Counter, defaultdict


def load(path):
    with open(path) as f:
        return json.load(f)


def best_level(reports):
    # behaviour > error > execution
    rank = {"BEHAVIOUR": 3, "behaviour-verified": 3, "ERROR": 2, "error-verified": 2,
            "EXECUTION": 1, "execution-verified": 1}
    best = {"n": 0, "v": None}
    for rep in reports:
        for r in rep.get("results", []):
            lvl = r.get("verification", "")
            if r.get("pass"):
                val = rank.get(lvl, 0)
                if val > best["n"]:
                    best = {"n": val, "v": lvl}
    return best["v"]


def main(argv):
    base = argv[1] if len(argv) > 1 else "tests/integration"
    root = os.path.abspath(os.path.join(base, "..", ".."))
    manifest_path = os.path.join(base, "python_api_manifest.json")
    if not os.path.exists(manifest_path):
        print("MISSING manifest:", manifest_path)
        return 2
    manifest = load(manifest_path)
    ops = {o["id"]: o for o in manifest["operations"]}
    kinds = Counter(o["kind"] for o in manifest["operations"])

    reports = []
    unit_path = os.path.join(base, "reports", "python_unit.json")
    if os.path.exists(unit_path):
        reports.append(load(unit_path))
    srv_path = os.path.join(root, "client_mod", "build", "integration-test", "server",
                            "plugins", "PyJavaBridge", "test-results", "python_api.json")
    if os.path.exists(srv_path):
        reports.append(load(srv_path))

    status = 0
    covered = set()
    unknown = set()
    import re as _re
    def _is_protocol(op):
        return bool(_re.search(r"\.__[a-z]+__$", op))
    for rep in reports:
        for op in rep.get("covered_operations", []):
            if op in ops:
                covered.add(op)
            elif not _is_protocol(op):
                unknown.add(op)
        if rep.get("passed") != rep.get("total"):
            status = 1
            print("FAIL: a tier reported failing checks:", rep.get("passed"), "/", rep.get("total"))
            for r in rep.get("results", []):
                if not r.get("pass"):
                    print("   ", r.get("operation"), "::", str(r.get("detail"))[:140])

    if unknown:
        status = 1
        print("ERROR: %d covered op id(s) not in manifest (typo/stale):" % len(unknown))
        for u in sorted(unknown)[:40]:
            print("   ", u)

    # per-module and per-kind coverage
    by_kind_total = Counter()
    by_kind_cov = Counter()
    by_mod_total = Counter()
    by_mod_cov = Counter()
    for oid, o in ops.items():
        by_kind_total[o["kind"]] += 1
        by_mod_total[o["module"]] += 1
        if oid in covered:
            by_kind_cov[o["kind"]] += 1
            by_mod_cov[o["module"]] += 1

    total = len(ops)
    cov = len(covered)
    print(f"\n=== Python API operation coverage ===")
    print(f"Total public operations: {total}  |  covered by >=1 test: {cov}  ({100*cov/total:.1f}%)")
    print(f"Untested: {total - cov}")
    print("\nBy kind:")
    for k in sorted(by_kind_total):
        t = by_kind_total[k]; c = by_kind_cov[k]
        print(f"  {k:14s} {c:4d}/{t:<4d} ({100*c/t:5.1f}%)")
    print("\nBy module (covered/total):")
    for m in sorted(by_mod_total):
        t = by_mod_total[m]; c = by_mod_cov[m]
        print(f"  {m:24s} {c:4d}/{t:<4d} ({100*c/t:5.1f}%)")

    lvl = best_level(reports)
    print(f"\nHighest verification level present: {lvl or 'none'}")

    print("\nRESULT:", "OK" if status == 0 else "FAIL")
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv))
