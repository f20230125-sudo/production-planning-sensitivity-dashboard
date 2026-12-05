"""Writes tests/js_fixtures.json: random LPs plus the exact Python answers, for test_js.cjs."""
import json
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from solver.lp import solve, branch_and_bound  # noqa: E402
from solver.model import base, build_lp  # noqa: E402
from test_lp import random_lp  # noqa: E402

f = float
cases = []
rng = random.Random(2026)
lps = [random_lp(rng, rng.randint(2, 5), rng.randint(1, 5)) for _ in range(500)]
lps.append(build_lp(base()))
for k, lp in enumerate(lps):
    r = solve(lp)
    case = {"lp": {"c": [f(v) for v in lp.c], "A": [[f(v) for v in row] for row in lp.A],
                   "senses": lp.senses, "b": [f(v) for v in lp.b], "maximize": lp.maximize},
            "status": r.status}
    if r.status == "optimal":
        case["z"] = f(r.z)
        s = r.sensitivity
        uniq = s is not None and not s["degenerate"] and all(
            v["basic"] or v["reduced_cost"] != 0 for v in s["variables"])
        case["unique"] = uniq
        if uniq:
            case["x"] = [f(v) for v in r.x]
            g = lambda v: None if v is None else f(v)
            case["shadow"] = [f(c["shadow_price"]) for c in s["constraints"]]
            case["reduced"] = [f(v["reduced_cost"]) for v in s["variables"]]
            case["c_range"] = [[g(v["lower"]), g(v["upper"])] for v in s["variables"]]
            case["b_range"] = [[g(c["lower"]), g(c["upper"])] for c in s["constraints"]]
        if k % 3 == 0 or k == len(lps) - 1:
            bb = branch_and_bound(lp)
            case["int_z"] = None if bb["z"] is None else f(bb["z"])
    cases.append(case)
with open(os.path.join(os.path.dirname(__file__), "js_fixtures.json"), "w") as fh:
    json.dump(cases, fh)
print(len(cases), "cases;", sum(c["status"] == "optimal" for c in cases), "optimal;",
      sum(bool(c.get("unique")) for c in cases), "with unique sensitivity")
