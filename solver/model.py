"""
The production-planning model behind the dashboard.

A small furniture workshop plans one week of production of four products.
All figures are illustrative (made up for the course project, not company data).

    profit per unit = selling price - sum(resource used x resource cost)

so the user can change prices, resource costs, resource availability and demand,
and the model is rebuilt and re-solved.
"""
from __future__ import annotations

import copy
from fractions import Fraction as F

from .lp import LP, LE, GE, solve, branch_and_bound, fr

PRODUCTS = ["Chair", "Table", "Bookshelf", "Desk"]
RESOURCES = ["Carpentry hours", "Finishing hours", "Wood (board-ft)", "Machine hours"]
UNITS = ["h", "h", "bd-ft", "h"]

BASE = {
    "price": {"Chair": 190, "Table": 470, "Bookshelf": 430, "Desk": 680},          # AED per unit
    "usage": {                                                                      # per unit made
        "Carpentry hours": {"Chair": "3/2", "Table": 4, "Bookshelf": 2, "Desk": 6},
        "Finishing hours": {"Chair": 1, "Table": 2, "Bookshelf": 3, "Desk": 3},
        "Wood (board-ft)": {"Chair": 6, "Table": 15, "Bookshelf": 22, "Desk": 20},
        "Machine hours":   {"Chair": "1/2", "Table": 1, "Bookshelf": "3/2", "Desk": 2},
    },
    "available": {"Carpentry hours": 280, "Finishing hours": 200,
                  "Wood (board-ft)": 1400, "Machine hours": 150},                    # per week
    "cost": {"Carpentry hours": 30, "Finishing hours": 25,
             "Wood (board-ft)": 6, "Machine hours": 20},                             # AED per unit of resource
    "max_demand": {"Chair": 100, "Table": 40, "Bookshelf": 40, "Desk": 40},          # market limit per week
    "min_demand": {"Chair": 0, "Table": 10, "Bookshelf": 0, "Desk": 5},              # signed contracts
}


def base():
    return copy.deepcopy(BASE)


def unit_cost(d, p):
    return sum(fr(d["usage"][r][p]) * fr(d["cost"][r]) for r in RESOURCES)


def unit_profit(d, p):
    return fr(d["price"][p]) - unit_cost(d, p)


def build_lp(d) -> LP:
    c = [unit_profit(d, p) for p in PRODUCTS]
    A, s, b, names = [], [], [], []
    for r in RESOURCES:
        A.append([fr(d["usage"][r][p]) for p in PRODUCTS])
        s.append(LE)
        b.append(fr(d["available"][r]))
        names.append(r)
    for j, p in enumerate(PRODUCTS):
        row = [F(int(j == k)) for k in range(len(PRODUCTS))]
        A.append(row)
        s.append(LE)
        b.append(fr(d["max_demand"][p]))
        names.append(f"Demand cap {p}")
    for j, p in enumerate(PRODUCTS):
        if fr(d["min_demand"][p]) > 0:
            A.append([F(int(j == k)) for k in range(len(PRODUCTS))])
            s.append(GE)
            b.append(fr(d["min_demand"][p]))
            names.append(f"Contract {p}")
    return LP(c, A, s, b, maximize=True, var_names=PRODUCTS[:], con_names=names)


def solve_model(d, log=False):
    lp = build_lp(d)
    return lp, solve(lp, log=log)


def resource_use(d, x):
    return {r: sum(fr(d["usage"][r][p]) * fr(x[j]) for j, p in enumerate(PRODUCTS))
            for r in RESOURCES}


# --------------------------------------------------------------------------- #
#  Non-optimal plans a planner might use without optimisation
# --------------------------------------------------------------------------- #
def _fill(d, order):
    """Start from the contract minimums, then make as many whole units as fit, product by product."""
    x = [fr(d["min_demand"][p]) for p in PRODUCTS]
    left = {r: fr(d["available"][r]) - u for r, u in resource_use(d, x).items()}
    for p in order:
        j = PRODUCTS.index(p)
        room = fr(d["max_demand"][p]) - x[j]
        for r in RESOURCES:
            u = fr(d["usage"][r][p])
            if u > 0:
                room = min(room, left[r] / u)
        add = max(0, room.numerator // room.denominator)
        x[j] += add
        for r in RESOURCES:
            left[r] -= fr(d["usage"][r][p]) * add
    return x


def heuristic_plans(d):
    profit = {p: unit_profit(d, p) for p in PRODUCTS}
    plans = {}
    plans["Greedy: highest profit per unit first"] = _fill(
        d, sorted(PRODUCTS, key=lambda p: -profit[p]))
    plans["Greedy: highest profit margin (%) first"] = _fill(
        d, sorted(PRODUCTS, key=lambda p: -(profit[p] / fr(d["price"][p]))))
    # proportional: the same share t of every demand cap, largest whole-unit t that fits
    best = None
    for k in range(0, 1001):
        t = F(k, 1000)
        x = [max(fr(d["min_demand"][p]), (t * fr(d["max_demand"][p])).__floor__()) for p in PRODUCTS]
        use = resource_use(d, x)
        if all(use[r] <= fr(d["available"][r]) for r in RESOURCES):
            best = x
    plans["Same share of every demand cap"] = best
    return plans


def evaluate(d, x):
    lp = build_lp(d)
    return {"plan": dict(zip(PRODUCTS, x)), "profit": lp.objective_value(x),
            "feasible": lp.is_feasible(x)}


# --------------------------------------------------------------------------- #
#  What-if helpers
# --------------------------------------------------------------------------- #
def scenario(d, changes):
    """changes: list of (section, key, value) or (section, key, subkey, value)."""
    d2 = copy.deepcopy(d)
    for ch in changes:
        if len(ch) == 3:
            d2[ch[0]][ch[1]] = ch[2]
        else:
            d2[ch[0]][ch[1]][ch[2]] = ch[3]
    return d2


def sweep(d, section, key, values, subkey=None):
    """Re-solve the model for each value of one parameter."""
    out = []
    for v in values:
        ch = (section, key, subkey, v) if subkey else (section, key, v)
        lp, r = solve_model(scenario(d, [ch]))
        out.append({"value": fr(v), "status": r.status, "z": r.z,
                    "x": r.x, "basis": r.basis})
    return out


def integer_plan(d):
    return branch_and_bound(build_lp(d))
