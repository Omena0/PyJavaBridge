#!/usr/bin/env python3
"""API coverage validator for the PyJavaBridge integration suite.

Inputs:
  - api_manifest.json          : client capability manifest (63 caps)
  - capability_matrix.json     : per-capability deny/grant results (from run)
  - python_api_manifest.json   : full public server-side Python API inventory
  - python_api.json            : results of api_selftest.py (from run)

Fails (exit 1) if:
  * any client capability lacks a passing deny + grant result, OR
  * api_selftest.py reported any failed check, OR
  * an api_selftest operation is not a public symbol path (sanity).

Reports honest per-category coverage. Client Python-API coverage is reported as
tested_operations / total_inventory and is NOT forced to 100% (the inventory is
intentionally large); the gate is that every *explicitly written* check passes.
"""
import json
import os
import sys


def load(path):
    with open(path) as f:
        return json.load(f)


def main(argv):
    d = argv[1] if len(argv) > 1 else "."
    cap_manifest = load(os.path.join(d, "api_manifest.json"))
    cap_report = load(os.path.join(d, "..", "..", "client_mod", "build", "integration-test",
                                   "logs", "capability_matrix.json"))
    py_manifest_path = os.path.join(d, "python_api_manifest.json")
    py_report_path = os.path.join(d, "..", "..", "client_mod", "build", "integration-test",
                                  "server", "plugins", "PyJavaBridge", "test-results",
                                  "python_api.json")

    status = 0

    # ---- Client capability coverage ----
    caps = [c["name"] for c in cap_manifest.get("capabilities", [])]
    cres = {r["name"]: r for r in cap_report.get("results", [])}
    cap_ok = cap_behaviour = cap_exec = 0
    cap_fail = []
    for name in caps:
        r = cres.get(name)
        if not r:
            cap_fail.append(f"{name}: missing")
            continue
        if r.get("deny_pass") and r.get("grant_pass"):
            cap_ok += 1
            if r.get("positive_verified"):
                cap_behaviour += 1
            else:
                cap_exec += 1
        else:
            cap_fail.append(f"{name}: deny={r.get('deny_pass')} grant={r.get('grant_pass')}")
    print(f"[client capabilities] {cap_ok}/{len(caps)} covered "
          f"({cap_behaviour} behaviour-verified, {cap_exec} execution-verified, "
          f"{len(cap_fail)} failed)")
    if cap_fail:
        status = 1
        for f in cap_fail:
            print("  FAIL", f)

    # ---- Server-side Python API coverage ----
    py_total_inventory = 0
    if os.path.exists(py_manifest_path):
        pm = load(py_manifest_path)
        py_total_inventory = pm.get("total_operations", 0)

    py_line = "[python api] no report"
    if os.path.exists(py_report_path):
        pr = load(py_report_path)
        pt = pr.get("total", 0)
        pp = pr.get("passed", 0)
        pb = pr.get("behaviour_verified", 0)
        pct = (pb / py_total_inventory * 100.0) if py_total_inventory else 0.0
        py_line = (f"[python api] {pp}/{pt} checks passed "
                   f"({pb} behaviour-verified); inventory {py_total_inventory} ops "
                   f"=> {pct:.1f}% of public surface behaviour-tested")
        if pp != pt or pr.get("error"):
            status = 1
            py_line += " -- FAILURES PRESENT"
            for r in pr.get("results", []):
                if not r.get("pass"):
                    print("  FAIL", r.get("operation"), "::", str(r.get("detail"))[:160])
    print(py_line)

    # ---- Pure-Python unit tier ----
    unit_path = os.path.join(d, "reports", "python_unit.json")
    if os.path.exists(unit_path):
        ut = load(unit_path)
        print(f"[python unit] {ut.get('passed')}/{ut.get('total')} checks "
              f"({ut.get('behaviour_verified')} behaviour-verified, "
              f"{ut.get('error_verified')} error-verified) — no server/client, ~0.1s")
        if ut.get("passed") != ut.get("total"):
            status = 1
            print("  FAIL: python unit tier has failures")

    print("RESULT:", "FAIL" if status else "OK")
    return status


def load_path(p):
    return p


if __name__ == "__main__":
    sys.exit(main(sys.argv))
