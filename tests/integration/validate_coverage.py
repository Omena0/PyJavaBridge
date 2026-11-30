#!/usr/bin/env python3
"""Validate client-capability permission coverage from the real capability matrix.

Input: tests/integration/api_manifest.json (63 client capabilities) and the
machine-readable result produced by CapabilityMatrixIntegrationTest against the
real Fabric client + Paper server.

Fails (exit 1) if any registered client capability lacks a passing
deny + grant result. This is a real behavioural check (a live client actually
rejects ungranted capabilities and executes granted ones), not a synthetic
coverage metric.
"""
import json
import os
import sys


def load(p):
    with open(p) as f:
        return json.load(f)


def main(argv):
    base = argv[1] if len(argv) > 1 else "tests/integration"
    root = os.path.abspath(os.path.join(base, "..", ".."))
    manifest = load(os.path.join(base, "api_manifest.json"))
    report = load(os.path.join(root, "client_mod", "build", "integration-test",
                               "logs", "capability_matrix.json"))

    caps = [c["name"] for c in manifest.get("capabilities", [])]
    res = {r["name"]: r for r in report.get("results", [])}

    ok = 0
    fails = []
    for name in caps:
        r = res.get(name)
        if not r:
            fails.append(f"{name}: missing from matrix report")
        elif r.get("deny_pass") and r.get("grant_pass"):
            ok += 1
        else:
            fails.append(f"{name}: deny={r.get('deny_pass')} grant={r.get('grant_pass')}")

    total = len(caps)
    print(f"[client capabilities] {ok}/{total} have passing deny+grant coverage")
    if fails:
        for f in fails:
            print("  FAIL", f)
        print("RESULT: FAIL")
        return 1
    print("RESULT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
