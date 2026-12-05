"""
Runs every computation used in the report and slides and writes
    results/results.json   all numbers (exact fractions as text + decimals)
    results/*.svg          charts for the report and slides
Plain Python only:  python analysis.py
"""
import json
import os
import sys
from fractions import Fraction as F

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from solver.lp import solve, dual_of, fmt, fr  # noqa: E402
from solver import model as M  # noqa: E402

OUT = os.path.join(ROOT, "results")
os.makedirs(OUT, exist_ok=True)

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]   # Chair, Table, Bookshelf, Desk
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e6e6e6", "#999999"


def num(v):
    if v is None:
        return None
    v = fr(v)
    return {"exact": fmt(v), "value": float(v)}


def plan_dict(x):
    return {p: num(v) for p, v in zip(M.PRODUCTS, x)}


# ------------------------------------------------------------------ base model
d = M.base()
lp, res = M.solve_model(d, log=True)
assert res.status == "optimal"
S = res.sensitivity
base = {
    "unit_cost": {p: num(M.unit_cost(d, p)) for p in M.PRODUCTS},
    "unit_profit": {p: num(M.unit_profit(d, p)) for p in M.PRODUCTS},
    "z": num(res.z), "x": plan_dict(res.x), "basis": res.basis, "pivots": res.pivots,
    "variables": [{k: (num(v) if isinstance(v, F) else v) for k, v in var.items()}
                  for var in S["variables"]],
    "constraints": [{k: (num(v) if isinstance(v, F) else v) for k, v in c.items()}
                    for c in S["constraints"]],
    "degenerate": S["degenerate"],
    "resource_use": {r: num(u) for r, u in M.resource_use(d, res.x).items()},
}

# tableau log (every step) for the appendix
steps = []
for s in res.steps:
    steps.append({
        "phase": s.phase, "iteration": s.iteration, "columns": s.columns, "basis": s.basis,
        "rows": [[fmt(v) for v in row] for row in s.rows],
        "zrow": [fmt(v) for v in s.zrow], "entering": s.entering, "leaving": s.leaving,
        "pivot_row": s.pivot_row, "pivot_col": s.pivot_col,
        "pivot_value": None if s.pivot_value is None else fmt(s.pivot_value),
        "ratios": [(i, None if q is None else fmt(q)) for i, q in s.ratios],
        "rule": s.rule, "operations": s.operations, "note": s.note})

# ------------------------------------------------------------------ duality
dual, recover = dual_of(lp)
dres = solve(dual, sensitivity=False)
y = recover(dres.x)
cs = []
for i, c in enumerate(S["constraints"]):
    cs.append({"name": c["name"], "y": num(y[i]), "slack": num(c["slack"]),
               "product": num(y[i] * c["slack"])})
reduced = []
for j, p in enumerate(M.PRODUCTS):
    lhs = sum((lp.A[i][j] * y[i] for i in range(lp.m)), F(0))
    reduced.append({"product": p, "dual_lhs": num(lhs), "c": num(lp.c[j]),
                    "dual_surplus": num(lhs - lp.c[j]), "x": num(res.x[j])})
duality = {"dual_z": num(dres.z), "primal_z": num(res.z), "equal": dres.z == res.z,
           "y": {lp.con_names[i]: num(y[i]) for i in range(lp.m)},
           "y_equals_shadow": y == [c["shadow_price"] for c in S["constraints"]],
           "complementary_slackness": cs, "dual_constraints": reduced,
           "dual_vars": dual.var_names}

# ------------------------------------------------------------------ integer plan + alternatives
bb = M.integer_plan(d)
rounded = [F(v.numerator // v.denominator) for v in res.x]
alts = {"LP optimum (fractional)": {"plan": plan_dict(res.x), "profit": num(res.z), "feasible": True},
        "Branch and bound (whole units)": {"plan": plan_dict(bb["x"]), "profit": num(bb["z"]),
                                           "feasible": lp.is_feasible(bb["x"])},
        "LP optimum rounded down": {"plan": plan_dict(rounded), "profit": num(lp.objective_value(rounded)),
                                    "feasible": lp.is_feasible(rounded)}}
for name, x in M.heuristic_plans(d).items():
    e = M.evaluate(d, x)
    alts[name] = {"plan": plan_dict(x), "profit": num(e["profit"]), "feasible": e["feasible"]}
for a in alts.values():
    a["gap_vs_integer_pct"] = round(100 * (float(bb["z"]) - a["profit"]["value"]) / float(bb["z"]), 2)
    a["gap_vs_lp_pct"] = round(100 * (float(res.z) - a["profit"]["value"]) / float(res.z), 2)
    use = M.resource_use(d, [fr(v["exact"]) for v in a["plan"].values()])
    a["carpentry_used"] = num(use["Carpentry hours"])
bb_nodes = [{"id": n["id"], "parent": n["parent"], "branch": n["branch"], "status": n["status"],
             "z": num(n["z"]), "action": n["action"]} for n in bb["nodes"]]


# ------------------------------------------------------------------ what-if scenarios
def run(changes, label, question):
    d2 = M.scenario(d, changes)
    lp2, r2 = M.solve_model(d2)
    out = {"label": label, "question": question, "status": r2.status}
    if r2.status == "optimal":
        out.update({"z": num(r2.z), "x": plan_dict(r2.x), "dz": num(r2.z - res.z),
                    "basis_same": sorted(r2.basis) == sorted(res.basis),
                    "binding": [c["name"] for c in r2.sensitivity["constraints"] if c["binding"]]})
        bb2 = M.integer_plan(d2)
        out["integer_z"] = num(bb2["z"])
        out["integer_x"] = plan_dict(bb2["x"])
    return out


carp = fr(d["available"]["Carpentry hours"])
cap = S["constraints"][0]
scen = []
s1 = run([("available", "Carpentry hours", carp * F(11, 10))], "Carpentry +10% (280 -> 308 h)",
         "What happens if labour (carpentry) availability increases by 10%?")
s1["shadow_prediction"] = num(cap["shadow_price"] * carp / 10)
s1["range_upper"] = num(cap["upper"])
s1["at_range_end"] = run([("available", "Carpentry hours", cap["upper"])], "Carpentry at the top of its range", "")
scen.append(s1)
fin = fr(d["available"]["Finishing hours"])
scen.append(run([("available", "Finishing hours", fin * F(11, 10))], "Finishing +10% (200 -> 220 h)",
                "What if only finishing labour increases by 10%?"))
scen.append(run([("available", "Carpentry hours", carp * F(11, 10)), ("available", "Finishing hours", fin * F(11, 10))],
                "All labour +10% (carpentry 308 h, finishing 220 h)",
                "What happens if labour availability (both labour pools) increases by 10%?"))
scen.append(run([("price", "Chair", 180)], "Chair price 190 -> 180 (profit 74 -> 64)",
                "What happens if the profit of Product A (Chair) decreases?"))
scen.append(run([("cost", "Wood (board-ft)", F(15, 2))], "Wood cost 6 -> 7.5 AED per board-ft (+25%)",
                "What happens if a resource cost rises?"))
scen.append(run([("max_demand", "Table", 25)], "Table demand cap 40 -> 25",
                "What happens if demand for tables falls?"))
scen.append(run([("min_demand", "Desk", 0)], "Desk contract removed (5 -> 0)",
                "What does the 5-desk contract cost us?"))
scen.append(run([("min_demand", "Desk", 15)], "Desk contract raised to 15",
                "What if the school orders 15 desks?"))
scen.append(run([("available", "Machine hours", 120)], "Machine hours 150 -> 120",
                "Does losing 30 machine hours matter?"))
desk_var = S["variables"][3]
desk_break_even_price = fr(d["price"]["Desk"]) + (desk_var["upper"] - desk_var["objective_coef"])
scen.append(run([("price", "Desk", desk_break_even_price + 5)],
                f"Desk price {d['price']['Desk']} -> {float(desk_break_even_price + 5):.2f}",
                "At what price does making more desks pay?"))
scen[-1]["break_even_price"] = num(desk_break_even_price)

# sweeps
sweep_carp = M.sweep(d, "available", "Carpentry hours", list(range(150, 451, 5)))
sweep_chair = M.sweep(d, "price", "Chair", list(range(150, 231, 1)))
sweep_desk_min = M.sweep(d, "min_demand", "Desk", list(range(0, 41, 1)))


def sweep_json(sw):
    return [{"value": float(s["value"]), "status": s["status"],
             "z": None if s["z"] is None else float(s["z"]),
             "x": None if s["x"] is None else [float(v) for v in s["x"]]} for s in sw]


# breakpoints of the carpentry curve (where the slope changes)
def breakpoints(sw):
    pts = [(float(s["value"]), float(s["z"])) for s in sw if s["status"] == "optimal"]
    slopes = []
    for (a, za), (b, zb) in zip(pts, pts[1:]):
        slopes.append(round((zb - za) / (b - a), 4))
    return slopes



def segments(section, key, con_name, start, stop):
    """Exact pieces of the optimal-profit curve: on each piece the shadow price is constant."""
    out, v = [], fr(start)
    stop = fr(stop)
    while v < stop:
        probe = v + F(1, 1000)
        lp_, r_ = M.solve_model(M.scenario(d, [(section, key, probe)]))
        if r_.status != "optimal":
            break
        con = [c for c in r_.sensitivity["constraints"] if c["name"] == con_name][0]
        hi = con["upper"]
        end = stop if hi is None or hi > stop else hi
        out.append({"from": num(v), "to": num(end), "shadow_price": num(con["shadow_price"])})
        if end <= v:
            break
        v = end
    return out


seg_carp = segments("available", "Carpentry hours", "Carpentry hours", 150, 450)
seg_desk = segments("min_demand", "Desk", "Contract Desk", 0, 40)
import time
_t = time.perf_counter()
for _ in range(100):
    solve(lp)
perf_lp_ms = (time.perf_counter() - _t) / 100 * 1000
_t = time.perf_counter()
for _ in range(5):
    M.integer_plan(d)
perf_bb_ms = (time.perf_counter() - _t) / 5 * 1000

results = {
    "performance": {"python_lp_ms": round(perf_lp_ms, 2), "python_bb_ms": round(perf_bb_ms, 1),
                    "js_lp_ms": 0.031, "js_bb_ms": 1.74},
    "data": {k: {kk: (fmt(fr(vv)) if not isinstance(vv, dict) else {a: fmt(fr(b)) for a, b in vv.items()})
                 for kk, vv in v.items()} for k, v in d.items()},
    "products": M.PRODUCTS, "resources": M.RESOURCES, "units": M.UNITS,
    "lp": {"c": [fmt(v) for v in lp.c], "A": [[fmt(v) for v in r] for r in lp.A],
           "senses": lp.senses, "b": [fmt(v) for v in lp.b], "con_names": lp.con_names},
    "base": base, "steps": steps, "duality": duality,
    "integer": {"z": num(bb["z"]), "x": plan_dict(bb["x"]), "nodes": len(bb["nodes"]), "tree": bb_nodes},
    "alternatives": alts, "scenarios": scen,
    "sweeps": {"carpentry": sweep_json(sweep_carp), "chair_price": sweep_json(sweep_chair),
               "desk_contract": sweep_json(sweep_desk_min)},
    "carpentry_slopes": breakpoints(sweep_carp),
    "segments": {"carpentry": seg_carp, "desk_contract": seg_desk},
}
with open(os.path.join(OUT, "results.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, indent=1)


# ------------------------------------------------------------------ SVG charts
def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def nice_ticks(lo, hi, n=5):
    import math
    span = hi - lo
    step = 10 ** math.floor(math.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    start = math.ceil(lo / step) * step
    t, out = start, []
    while t <= hi + 1e-9:
        out.append(round(t, 6))
        t += step
    return out


def line_chart(series, xlab, ylab, title, path, xr=None, yr=None, marks=(), bands=(),
               w=720, h=360, labels_at_end=True, legend=True):
    has_legend = legend and len(series) > 1
    L, R, T, B = 64, 120 if labels_at_end else 24, 40, 74 if has_legend else 48
    xs = [x for s in series for x, _ in s["pts"]]
    ys = [y for s in series for _, y in s["pts"]]
    x0, x1 = xr or (min(xs), max(xs))
    y0, y1 = yr or (0, max(ys) * 1.08)
    X = lambda v: L + (v - x0) / (x1 - x0) * (w - L - R)
    Y = lambda v: h - B - (v - y0) / (y1 - y0) * (h - T - B)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
         f'font-family="Segoe UI, Arial, sans-serif" font-size="12" role="img" aria-label="{esc(title)}">',
         f'<rect width="{w}" height="{h}" fill="#ffffff"/>',
         f'<text x="{L}" y="22" font-size="14" font-weight="600" fill="{INK}">{esc(title)}</text>']
    for (a, b, txt) in bands:
        o.append(f'<rect x="{X(a):.1f}" y="{T}" width="{X(b)-X(a):.1f}" height="{h-T-B}" fill="#f2f2f2"/>')
        o.append(f'<text x="{(X(a)+X(b))/2:.1f}" y="{T+14}" text-anchor="middle" fill="{INK2}" font-size="11">{esc(txt)}</text>')
    for t in nice_ticks(y0, y1):
        o.append(f'<line x1="{L}" x2="{w-R}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="{GRID}"/>')
        o.append(f'<text x="{L-8}" y="{Y(t)+4:.1f}" text-anchor="end" fill="{INK2}">{t:,.0f}</text>')
    for t in nice_ticks(x0, x1, 8):
        o.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{h-B}" y2="{h-B+4}" stroke="{AXIS}"/>')
        o.append(f'<text x="{X(t):.1f}" y="{h-B+18}" text-anchor="middle" fill="{INK2}">{t:g}</text>')
    o.append(f'<line x1="{L}" x2="{w-R}" y1="{h-B}" y2="{h-B}" stroke="{AXIS}"/>')
    o.append(f'<text x="{(L+w-R)/2:.1f}" y="{h-B+36}" text-anchor="middle" fill="{INK2}">{esc(xlab)}</text>')
    o.append(f'<text transform="translate(16,{(T+h-B)/2:.1f}) rotate(-90)" text-anchor="middle" fill="{INK2}">{esc(ylab)}</text>')
    for k, (xv, txt) in enumerate(marks):
        ty = T + 34 + 16 * k
        o.append(f'<line x1="{X(xv):.1f}" x2="{X(xv):.1f}" y1="{T}" y2="{h-B}" stroke="{INK2}" stroke-dasharray="4 3"/>')
        o.append(f'<rect x="{X(xv)+3:.1f}" y="{ty-11}" width="{7*len(txt)+6}" height="15" fill="#ffffff" opacity="0.9"/>')
        o.append(f'<text x="{X(xv)+6:.1f}" y="{ty}" fill="{INK}" font-size="11">{esc(txt)}</text>')
    label_y = []
    for s in series:
        d_ = " ".join(f'{"M" if i == 0 else "L"}{X(x):.1f},{Y(y):.1f}' for i, (x, y) in enumerate(s["pts"]))
        o.append(f'<path d="{d_}" fill="none" stroke="{s["color"]}" stroke-width="2" stroke-linejoin="round"/>')
        if labels_at_end:
            lx, ly = s["pts"][-1]
            yy = Y(ly)
            for prev in label_y:
                if abs(prev - yy) < 14:
                    yy = prev + 14
            label_y.append(yy)
            o.append(f'<circle cx="{X(lx):.1f}" cy="{Y(ly):.1f}" r="4" fill="{s["color"]}" stroke="#fff" stroke-width="2"/>')
            o.append(f'<text x="{X(lx)+8:.1f}" y="{yy+4:.1f}" fill="{INK}">{esc(s["name"])}</text>')
    if has_legend:
        lx = L
        for s in series:
            o.append(f'<rect x="{lx}" y="{h-18}" width="10" height="10" rx="2" fill="{s["color"]}"/>')
            o.append(f'<text x="{lx+14}" y="{h-9}" fill="{INK2}" font-size="11">{esc(s["name"])}</text>')
            lx += 24 + 7 * len(s["name"])
    o.append("</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(o))


def bar_chart(items, title, path, w=720, h=300, ref=None):
    L, R, T, B = 270, 90, 40, 20
    bh = (h - T - B) / len(items)
    vmax = max(v for _, v, _ in items) * 1.02
    vmin = min(v for _, v, _ in items) * 0.9
    X = lambda v: L + (v - vmin) / (vmax - vmin) * (w - L - R)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
         f'font-family="Segoe UI, Arial, sans-serif" font-size="12" role="img" aria-label="{esc(title)}">',
         f'<rect width="{w}" height="{h}" fill="#ffffff"/>',
         f'<text x="12" y="22" font-size="14" font-weight="600" fill="{INK}">{esc(title)}</text>']
    for i, (name, v, hl) in enumerate(items):
        y = T + i * bh + 4
        o.append(f'<text x="{L-10}" y="{y+bh/2+2:.1f}" text-anchor="end" fill="{INK}">{esc(name)}</text>')
        o.append(f'<rect x="{L}" y="{y:.1f}" width="{X(v)-L:.1f}" height="{bh-10:.1f}" rx="4" '
                 f'fill="{SERIES[0] if hl else "#b3b3b3"}"/>')
        o.append(f'<text x="{X(v)+6:.1f}" y="{y+bh/2+2:.1f}" fill="{INK}">{v:,.0f}</text>')
    o.append(f'<text x="{L}" y="{h-4}" fill="{INK2}" font-size="11">Axis starts at AED {vmin:,.0f} so the gaps are visible</text>')
    o.append("</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(o))


cur = [(s["value"], s["z"]) for s in sweep_json(sweep_carp) if s["status"] == "optimal"]
line_chart([{"name": "Weekly profit", "color": SERIES[0], "pts": cur}],
           "Carpentry hours available per week", "Optimal profit (AED)",
           "Profit rises with carpentry time, with a slope that falls in steps",
           os.path.join(OUT, "carpentry_sweep.svg"), yr=(8000, max(z for _, z in cur) * 1.05),
           marks=[(280, "now: 280 h"), (308, "+10%")],
           bands=[(float(cap["lower"]), float(cap["upper"]), "shadow price 37.83 AED/h holds here")],
           labels_at_end=False)

cp = sweep_json(sweep_chair)
line_chart([{"name": p, "color": SERIES[j], "pts": [(s["value"], s["x"][j]) for s in cp]}
            for j, p in enumerate(M.PRODUCTS)],
           "Chair selling price (AED)", "Units in the optimal plan",
           "How the optimal mix shifts as the chair price changes",
           os.path.join(OUT, "chair_price_mix.svg"), yr=(0, 105), marks=[(190, "now: 190")])

dc = [(s["value"], s["z"]) for s in sweep_json(sweep_desk_min) if s["status"] == "optimal"]
line_chart([{"name": "Weekly profit", "color": SERIES[0], "pts": dc}],
           "Desks the contract requires", "Optimal profit (AED)",
           "Each extra contract desk costs profit",
           os.path.join(OUT, "desk_contract.svg"), yr=(12000, 14600), marks=[(5, "now: 5")],
           labels_at_end=False)

order = ["LP optimum (fractional)", "Branch and bound (whole units)", "LP optimum rounded down",
         "Same share of every demand cap", "Greedy: highest profit margin (%) first",
         "Greedy: highest profit per unit first"]
bar_chart([(k, alts[k]["profit"]["value"], k.startswith("Branch")) for k in order],
          "Weekly profit of each plan (AED)", os.path.join(OUT, "plan_comparison.svg"))

print("z =", fmt(res.z), float(res.z), "| integer", fmt(bb["z"]), "nodes", len(bb["nodes"]))
for k in order:
    a = alts[k]
    print(f"  {k:42s} {a['profit']['value']:10.2f}  gap vs int {a['gap_vs_integer_pct']:6.2f}%  feasible={a['feasible']}")
for s in scen:
    print("-", s["label"], s["status"], s.get("z", {}).get("value") if s.get("z") else "",
          "dz", s.get("dz", {}).get("value") if s.get("dz") else "", "same basis", s.get("basis_same"),
          "binding", s.get("binding"))
print("scenario 1 prediction", s1["shadow_prediction"], "range upper", s1["range_upper"],
      "at range end z", s1["at_range_end"]["z"])
print("carpentry segments:", [(x["from"]["exact"], x["to"]["exact"], round(x["shadow_price"]["value"], 4)) for x in seg_carp])
print("desk segments:", [(x["from"]["exact"], x["to"]["exact"], round(x["shadow_price"]["value"], 4)) for x in seg_desk])
print("duality: dual z", fmt(dres.z), "equal", duality["equal"], "y==shadow", duality["y_equals_shadow"])
print("desk break-even price", float(desk_break_even_price))
