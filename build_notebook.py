"""
Builds notebook/Production_Planning_Sensitivity.ipynb from the solver source files,
so the notebook always runs exactly the code that was tested.  python build_notebook.py
"""
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
cells = []


def md(text):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": text.strip("\n")})


def code(text):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": text.strip("\n")})


md(r"""
# Production Planning with a Sensitivity Analysis Dashboard
**MATH F212 Optimization, I Semester 2026-27, BITS Pilani Dubai Campus. Project 26 (built on Project 3).**

Group: Mohammad Uzair Khan (2023A7PS0125U) and Tanay Sinha (2023A7PS0308U)

This notebook follows the twelve points required for every project. The simplex method, the sensitivity
analysis, the dual and branch and bound are **written from scratch** (exact fractions, no optimisation
library). SciPy's HiGHS solver is used only at the end, as an independent check.

Run all cells top to bottom (Runtime → Run all). Nothing needs to be installed.
""")

md("## 0. Solver source code\nThe next three cells write the solver package used in the rest of the notebook.")
code("import os\nos.makedirs('solver', exist_ok=True)\nopen('solver/__init__.py', 'w').close()")
code("%%writefile solver/lp.py\n" + read("solver/lp.py"))
code("%%writefile solver/model.py\n" + read("solver/model.py"))
code(r"""
from fractions import Fraction as F
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, Markdown
from solver.lp import LP, solve, dual_of, branch_and_bound, fmt, fr, LE, GE
from solver import model as M

pd.set_option('display.width', 200)
COLORS = ['#257de0', '#f47230', '#00b894', '#f2a600']      # Chair, Table, Bookshelf, Desk
d = M.base()
""")

md(r"""
## 1. Problem statement
A small furniture workshop makes **chairs, tables, bookshelves and desks**. Each week it has a fixed amount of
carpentry time, finishing time, wood and machine time. Each product uses these resources in different amounts,
sells at a different price and has a market limit on how many can be sold. The workshop has also signed two
contracts: at least **10 tables** for a hotel and at least **5 desks** for a school.

**Question:** how many of each product should be made next week to **maximise profit**, which resource is the
bottleneck, and how does the answer change when prices, resource costs, resource availability or demand change?

All figures are illustrative (made up for this project), in AED.
""")
code(r"""
data = pd.DataFrame({p: {**{f'uses {r}': float(fr(d['usage'][r][p])) for r in M.RESOURCES},
                         'price (AED)': d['price'][p], 'market max': d['max_demand'][p],
                         'contract min': d['min_demand'][p]} for p in M.PRODUCTS})
display(data)
display(pd.DataFrame({'available per week': d['available'], 'cost per unit (AED)': d['cost']}))
""")

md(r"""
## 2. Decision variables
$x_1, x_2, x_3, x_4 \ge 0$ = number of **chairs, tables, bookshelves and desks** made in the week.
(They are treated as continuous in the LP; Section 12 adds the whole-number version.)

## 3. Objective function
Unit profit = selling price − cost of the resources the unit uses:
$$p_j = \text{price}_j - \sum_i a_{ij}\,\text{cost}_i$$
Maximise weekly profit $Z = \sum_j p_j x_j$.
""")
code(r"""
uc = pd.DataFrame({'price': {p: float(d['price'][p]) for p in M.PRODUCTS},
                   'resource cost per unit': {p: float(M.unit_cost(d, p)) for p in M.PRODUCTS},
                   'unit profit p_j': {p: float(M.unit_profit(d, p)) for p in M.PRODUCTS}})
display(uc)
""")

md(r"""
## 4. Constraints
* **Resources** (4 rows): resource used by the plan ≤ resource available.
* **Market limits** (4 rows): $x_j \le$ market maximum.
* **Contracts** (2 rows): tables ≥ 10, desks ≥ 5. These are ≥ rows, so the simplex needs **Phase I** (artificial variables) to find a first feasible plan.
* Non-negativity: $x_j \ge 0$.

## 5. Mathematical formulation
""")
code(r"""
lp = M.build_lp(d)
REL = {'<=': '\\le', '>=': '\\ge', '=': '='}
def term(a, name):
    return fmt(a) + '\\,' + name if a != 1 else name
names = ['x_1', 'x_2', 'x_3', 'x_4']
rows = []
for row, s, b, cn in zip(lp.A, lp.senses, lp.b, lp.con_names):
    lhs = ' + '.join(term(a, v) for a, v in zip(row, names) if a != 0)
    rows.append(lhs + ' &' + REL[s] + ' ' + fmt(b) + ' && \\text{(' + cn + ')}')
obj = ' + '.join(term(c, v) for c, v in zip(lp.c, names))
display(Markdown('$$\\max Z = ' + obj + '$$\n\nsubject to\n$$\\begin{aligned}' + ' \\\\ '.join(rows) +
                 ' \\\\ x_j &\\ge 0\\end{aligned}$$'))
""")

md(r"""
## 6. Solution methodology and software
* **Two-phase simplex method** (`solver/lp.py`), written for this project in Python with `fractions.Fraction`,
  so every tableau entry is exact.
  * Standard form: slack $s_i$ for ≤ rows, surplus $e_i$ and artificial $a_i$ for ≥ rows.
  * Phase I maximises $-\sum a_i$; if the optimum is below 0, the model is infeasible.
  * Phase II starts from that basis with the real profits.
  * Entering variable: most negative $z_j - c_j$ (Dantzig). Leaving variable: minimum ratio test.
  * Anti-cycling: Bland's smallest-index rule is used right after any degenerate pivot.
* **Sensitivity analysis** from the optimal basis $B$: shadow prices $y = c_B B^{-1}$, reduced costs
  $c_j - yA_j$, objective-coefficient ranges and right-hand-side ranges.
* **Duality**: the dual LP is built automatically and solved separately (Section 9).
* **Branch and bound** for the whole-number plan (Section 12).
* **Checks**: tested on 600 random LPs against brute-force vertex enumeration, and at the end of this notebook against SciPy HiGHS.

## 7. Implementation: the simplex tableaus
Every pivot is shown: the tableau before the pivot, the ratio test, the pivot element and the row operations.
""")
code(r"""
lp, res = M.solve_model(d, log=True)

def show_step(s):
    df = pd.DataFrame([[fmt(v) for v in r] for r in s.rows] + [[fmt(v) for v in s.zrow]],
                      index=s.basis + ['z_j - c_j'], columns=s.columns)
    if s.entering and s.leaving:
        ratios = [('' if q is None else fmt(q)) for _, q in s.ratios] + ['']
        df['ratio'] = ratios
    title = f"Phase {s.phase}, tableau {s.iteration}"
    sty = df.style.set_caption(title)
    if s.pivot_row is not None and s.leaving:
        sty = sty.map(lambda v: 'background-color:#ffe08a; font-weight:bold', subset=pd.IndexSlice[[df.index[s.pivot_row]], [df.columns[s.pivot_col]]])
    display(sty)
    if s.entering and s.leaving:
        print(f"  {s.rule}\n  entering: {s.entering}   leaving: {s.leaving}   pivot element: {fmt(s.pivot_value)}")
        for op in s.operations:
            print('   ', op)
    if s.note:
        print('  note:', s.note)

for s in res.steps:
    if s.rows:
        show_step(s)
    else:
        print(f"Phase {s.phase}:", s.note, s.operations)
""")

md("## 8. Optimal solution")
code(r"""
plan = pd.DataFrame({'units (exact)': [fmt(v) for v in res.x], 'units': [float(v) for v in res.x],
                     'unit profit': [float(c) for c in lp.c],
                     'profit': [float(c * v) for c, v in zip(lp.c, res.x)]}, index=M.PRODUCTS)
display(plan)
print(f"Maximum weekly profit Z* = {fmt(res.z)} = AED {float(res.z):,.2f}   ({res.pivots} pivots)")
use = M.resource_use(d, res.x)
display(pd.DataFrame({'used': {r: float(u) for r, u in use.items()},
                      'available': {r: float(d['available'][r]) for r in M.RESOURCES}}))
""")

md(r"""
## 9. Interpretation: shadow prices, reduced costs, ranges and the dual
""")
code(r"""
S = res.sensitivity
nz = lambda v: None if v is None else round(float(v), 4)
display(pd.DataFrame([{'product': v['name'], 'units': nz(v['value']), 'unit profit': nz(v['objective_coef']),
                       'reduced cost': nz(v['reduced_cost']), 'profit range: low': nz(v['lower']),
                       'profit range: high': nz(v['upper'])} for v in S['variables']]).set_index('product'))
display(pd.DataFrame([{'constraint': c['name'], 'lhs': nz(c['lhs']), 'sense': c['sense'], 'rhs': nz(c['rhs']),
                       'slack': nz(c['slack']), 'binding': c['binding'], 'shadow price': nz(c['shadow_price']),
                       'rhs range: low': nz(c['lower']), 'rhs range: high': nz(c['upper'])}
                      for c in S['constraints']]).set_index('constraint'))
""")
code(r"""
dual, recover = dual_of(lp)
dres = solve(dual, sensitivity=False)
y = recover(dres.x)
print('Dual: minimise', ' + '.join(f"{fmt(c)}*{v}" for c, v in zip(dual.c, dual.var_names)))
print(f"Primal optimum {fmt(res.z)}   Dual optimum {fmt(dres.z)}   equal (strong duality): {res.z == dres.z}")
print('Dual solution equals the shadow prices:', y == [c['shadow_price'] for c in S['constraints']])
print('Complementary slackness, y_i * slack_i for every row:',
      [fmt(yi * c['slack']) for yi, c in zip(y, S['constraints'])])
""")
md(r"""
**Reading the numbers (base data)**
* Carpentry, finishing and wood are all used up (binding). **Carpentry is the main bottleneck**: one more hour
  is worth **AED 37.83** of extra profit on top of its 30 AED cost, valid from 217.5 to 303.75 hours.
  Paying up to 30 + 37.83 = 67.83 AED for an overtime hour still pays.
* Machine time has 47.5 idle hours, so its shadow price is 0: buying more machine time adds nothing.
* The **desk** has the highest unit profit (265 AED) but is made only at the contract minimum. It uses 6
  carpentry hours, the scarcest resource. Its profit would have to rise above 281.52 AED (price above 696.52)
  before making more desks pays.
* The 5-desk contract costs **16.52 AED per desk** in lost profit (shadow price −16.52).
""")

md("## 10. What-if / sensitivity analysis\nEach scenario changes one input and re-solves the model.")
code(r"""
def run(changes):
    d2 = M.scenario(d, changes)
    lp2, r2 = M.solve_model(d2)
    bb2 = M.integer_plan(d2)
    return r2, bb2
scenarios = [
    ('Carpentry +10% (280 -> 308 h)', [('available', 'Carpentry hours', 308)]),
    ('Finishing +10% (200 -> 220 h)', [('available', 'Finishing hours', 220)]),
    ('All labour +10% (both pools)', [('available', 'Carpentry hours', 308), ('available', 'Finishing hours', 220)]),
    ('Chair price 190 -> 180', [('price', 'Chair', 180)]),
    ('Wood cost 6 -> 7.5 AED (+25%)', [('cost', 'Wood (board-ft)', F(15, 2))]),
    ('Table demand cap 40 -> 25', [('max_demand', 'Table', 25)]),
    ('Desk contract removed', [('min_demand', 'Desk', 0)]),
    ('Desk contract raised to 15', [('min_demand', 'Desk', 15)]),
    ('Machine hours 150 -> 120', [('available', 'Machine hours', 120)]),
]
rows = []
for name, ch in scenarios:
    r2, bb2 = run(ch)
    rows.append({'scenario': name, **{p: round(float(v), 2) for p, v in zip(M.PRODUCTS, r2.x)},
                 'profit': round(float(r2.z), 2), 'change': round(float(r2.z - res.z), 2),
                 'whole-unit profit': float(bb2['z']),
                 'binding': ', '.join(c['name'] for c in r2.sensitivity['constraints'] if c['binding'])})
display(pd.DataFrame(rows).set_index('scenario'))
pred = S['constraints'][0]['shadow_price'] * 28
print(f"Shadow price predicts +{float(pred):.2f} for +28 carpentry hours; the real gain is smaller because 308 h "
      f"is past the top of the range ({float(S['constraints'][0]['upper'])} h), where the basis changes.")
""")
code(r"""
fig, ax = plt.subplots(1, 3, figsize=(17, 4.4))
sw = M.sweep(d, 'available', 'Carpentry hours', list(range(150, 451, 5)))
ax[0].plot([float(s['value']) for s in sw], [float(s['z']) for s in sw], color=COLORS[0], lw=2)
ax[0].axvspan(float(S['constraints'][0]['lower']), float(S['constraints'][0]['upper']), color='#eeeeee')
ax[0].axvline(280, ls='--', color='#555'); ax[0].set_title('Profit vs carpentry hours')
ax[0].set_xlabel('carpentry hours available'); ax[0].set_ylabel('optimal profit (AED)')
sw = M.sweep(d, 'price', 'Chair', list(range(150, 231)))
for j, p in enumerate(M.PRODUCTS):
    ax[1].plot([float(s['value']) for s in sw], [float(s['x'][j]) for s in sw], color=COLORS[j], lw=2, label=p)
ax[1].axvline(190, ls='--', color='#555'); ax[1].legend(); ax[1].set_title('Optimal mix vs chair price')
ax[1].set_xlabel('chair price (AED)'); ax[1].set_ylabel('units')
sw = M.sweep(d, 'min_demand', 'Desk', list(range(0, 41)))
ax[2].plot([float(s['value']) for s in sw], [float(s['z']) for s in sw], color=COLORS[0], lw=2)
ax[2].axvline(5, ls='--', color='#555'); ax[2].set_title('Profit vs desks required by contract')
ax[2].set_xlabel('contract minimum for desks'); ax[2].set_ylabel('optimal profit (AED)')
for a in ax:
    a.spines[['top', 'right']].set_visible(False); a.grid(axis='y', color='#e6e6e6')
plt.tight_layout(); plt.show()
""")

md(r"""
## 11. Limitations
* **Linearity**: profit per unit and resource use per unit are taken as constant. Real workshops get bulk
  discounts on wood and pay overtime at a higher rate, which would make the model non-linear or piecewise.
* **Continuous plan**: the LP allows 50.43 chairs. Branch and bound (Section 12) fixes this, but whole-number
  models have no shadow prices in the usual sense, so the sensitivity results are for the LP.
* **Certainty**: demand, prices and times are fixed numbers; in reality they are uncertain. The sweeps show how
  far the plan holds, but they do not give probabilities.
* **One week, one period**: no inventory, set-up times, or carry-over between weeks.
* **Ranges are one-at-a-time**: each range assumes every other input stays fixed. Changing two inputs together
  needs a re-solve (the dashboard does this).
* **Illustrative data**: the numbers are made up to show the method; a real plan needs measured times and costs.
""")

md("## 12. Comparison with non-optimal and alternative plans")
code(r"""
bb = M.integer_plan(d)
rounded = [F(v.numerator // v.denominator) for v in res.x]
plans = {'LP optimum (fractional)': res.x, 'Branch and bound (whole units)': bb['x'],
         'LP optimum rounded down': rounded, **M.heuristic_plans(d)}
rows = []
for name, x in plans.items():
    rows.append({'plan': name, **{p: float(v) for p, v in zip(M.PRODUCTS, x)},
                 'feasible': lp.is_feasible(x), 'profit': round(float(lp.objective_value(x)), 2),
                 'gap vs best whole-unit plan %': round(100 * float((bb['z'] - lp.objective_value(x)) / bb['z']), 2)})
display(pd.DataFrame(rows).set_index('plan'))
print(f"Branch and bound solved {len(bb['nodes'])} LP relaxations.")
""")
md(r"""
* Making the **highest-profit product first** (desks) is the worst rule: **12.15 %** below the best plan, because
  desks use the most carpentry time per unit.
* Simply **rounding the LP answer down** loses 1.79 %; branch and bound recovers almost all of the LP profit
  (14,228 vs 14,239.13).
""")

md(r"""
## Independent check with SciPy (HiGHS)
SciPy is used **only here**, to confirm the hand-written solver. `linprog` minimises, so the profits are negated,
≥ rows are multiplied by −1, and the shadow prices are the negated `marginals`.
""")
code(r"""
import numpy as np
from scipy.optimize import linprog, milp, LinearConstraint, Bounds

def to_scipy(lp):
    A_ub, b_ub, sg = [], [], []
    for row, s, b in zip(lp.A, lp.senses, lp.b):
        k = 1 if s == '<=' else -1
        A_ub.append([k * float(a) for a in row]); b_ub.append(k * float(b)); sg.append(k)
    return np.array(A_ub), np.array(b_ub), np.array(sg)

A_ub, b_ub, sg = to_scipy(lp)
c = -np.array([float(v) for v in lp.c])
h = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=[(0, None)] * lp.n, method='highs')
print('HiGHS profit', -h.fun, '| ours', float(res.z))
print('HiGHS plan', np.round(h.x, 6), '| ours', [round(float(v), 6) for v in res.x])
print('HiGHS shadow prices', np.round(-h.ineqlin.marginals * sg, 6))
print('our shadow prices   ', [round(float(c_['shadow_price']), 6) for c_ in S['constraints']])
m_ = milp(c, constraints=LinearConstraint(A_ub, -np.inf, b_ub), integrality=np.ones(lp.n), bounds=Bounds(0, np.inf))
print('HiGHS whole-unit profit', -m_.fun, '| our branch and bound', float(bb['z']))
""")
code(r"""
# 300 random LPs: our solver against HiGHS
import random, math
rng = random.Random(1)
agree = total = 0
for t in range(300):
    n, m = rng.randint(2, 5), rng.randint(1, 5)
    A = [[rng.randint(-3, 8) for _ in range(n)] for _ in range(m)] + [[int(j == k) for k in range(n)] for j in range(n)]
    s = [rng.choice(['<=', '<=', '>=']) for _ in range(m)] + ['<='] * n
    b = [rng.randint(-4, 30) for _ in range(m)] + [12] * n
    cc = [rng.randint(-5, 9) for _ in range(n)]
    ours = solve(LP(cc, A, s, b), sensitivity=False)
    Au, bu, _ = to_scipy(LP(cc, A, s, b))
    hh = linprog(-np.array(cc, float), A_ub=Au, b_ub=bu, bounds=[(0, None)] * n, method='highs')
    total += 1
    if hh.status == 2:
        agree += ours.status == 'infeasible'
    else:
        agree += ours.status == 'optimal' and math.isclose(float(ours.z), -hh.fun, rel_tol=1e-7, abs_tol=1e-7)
print(f'{agree}/{total} random LPs agree with HiGHS')
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}, "colab": {"provenance": []}},
      "nbformat": 4, "nbformat_minor": 5}
for i, c in enumerate(nb["cells"]):
    c["id"] = f"cell{i:02d}"
out = os.path.join(ROOT, "notebook", "Production_Planning_Sensitivity.ipynb")
with open(out, "w", encoding="utf-8") as f:
    json.dump(nb, f, indent=1, ensure_ascii=False)
print("wrote", out, len(cells), "cells")
