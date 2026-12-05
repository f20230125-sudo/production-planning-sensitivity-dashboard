"""
Builds report/Report.html from results/results.json and the charts, then prints it
to report/Production-Planning-Sensitivity-Report.pdf with headless Microsoft Edge.
    python analysis.py && python build_report.py
"""
import base64
import json
import os
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(ROOT, "results", "results.json"), encoding="utf-8"))
B = R["base"]
P, RES = R["products"], R["resources"]
# Group members. Add Tanay's ID number in the second entry when known.
TEAM = [("Mohammad Uzair Khan", "2023A7PS0125U"), ("Tanay Sinha", "2023A7PS0308U")]
TEAM_TEXT = " and ".join(f"{n} ({i})" if i else n for n, i in TEAM)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def m2(v):
    return f"{v:,.2f}"


def u(v):
    r = round(v, 2)
    return f"{int(r)}" if abs(r - round(r)) < 1e-9 else f"{r:.2f}"


def ex(n):
    """exact fraction text with its decimal, e.g. 1160/23 (50.43)"""
    if "/" in n["exact"]:
        return f'{n["exact"]} <span class="dec">({u(n["value"])})</span>'
    return n["exact"]


def svg(name):
    return open(os.path.join(ROOT, "results", name), encoding="utf-8").read()


def png(path, alt, width="100%"):
    data = base64.b64encode(open(path, "rb").read()).decode()
    return f'<img alt="{alt}" style="width:{width}" src="data:image/png;base64,{data}">'


def pretty_op(o):
    import re
    o = o.replace("<-", "←").replace(" - ", " − ").replace("*", "·")
    return re.sub(r"(?<![0-9/])1·R", "R", o)


def seg_text(segs, unit, neg=False):
    parts = []
    for g in segs:
        v = -g["shadow_price"]["value"] if neg else g["shadow_price"]["value"]
        parts.append(f'{m2(v)} AED from {u(g["from"]["value"])} to {u(g["to"]["value"])} {unit}')
    return "; ".join(parts)


def table(head, rows, cls=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


V = {v["name"]: v for v in B["variables"]}
C = {c["name"]: c for c in B["constraints"]}
x = B["x"]
z = B["z"]["value"]
INT = R["integer"]
ALT = R["alternatives"]
SC = {s["label"]: s for s in R["scenarios"]}
carp = C["Carpentry hours"]
desk = V["Desk"]
d = R["data"]

# ----------------------------------------------------------------- data tables
data_rows = []
for p in P:
    data_rows.append([p] + [d["usage"][r][p] for r in RES] + [d["price"][p], d["max_demand"][p], d["min_demand"][p]])
data_tbl = table(["Product", "Carpentry h", "Finishing h", "Wood bd-ft", "Machine h", "Price (AED)",
                  "Market max", "Contract min"], data_rows)
res_tbl = table(["Resource", "Available per week", "Cost (AED per unit)"],
                [[r, d["available"][r], d["cost"][r]] for r in RES])
profit_rows = []
for p in P:
    parts = " + ".join(f'{d["usage"][r][p]}×{d["cost"][r]}' for r in RES)
    profit_rows.append([p, d["price"][p], f"{parts} = {u(B['unit_cost'][p]['value'])}", u(B["unit_profit"][p]["value"])])
profit_tbl = table(["Product", "Price", "Resource cost per unit", "Unit profit p<sub>j</sub>"], profit_rows)

# ----------------------------------------------------------------- formulation
xs = ["x<sub>1</sub>", "x<sub>2</sub>", "x<sub>3</sub>", "x<sub>4</sub>"]


def lin(coefs):
    out = []
    for a, v in zip(coefs, xs):
        if a in ("0",):
            continue
        out.append(v if a == "1" else f"{a}{v}")
    return " + ".join(out)


REL = {"<=": "≤", ">=": "≥", "=": "="}
form_rows = "".join(f'<tr><td class="l">{lin(a)}</td><td>{REL[s]}</td><td class="l">{b}</td><td class="l note">{n}</td></tr>'
                    for a, s, b, n in zip(R["lp"]["A"], R["lp"]["senses"], R["lp"]["b"], R["lp"]["con_names"]))
formulation = f'''<div class="lp"><p><b>Maximise</b> Z = {lin(R["lp"]["c"])}</p>
<p><b>subject to</b></p><table class="form">{form_rows}
<tr><td class="l">x<sub>1</sub>, x<sub>2</sub>, x<sub>3</sub>, x<sub>4</sub></td><td>≥</td><td class="l">0</td><td class="l note">non-negativity</td></tr></table></div>'''

# ----------------------------------------------------------------- tableaus
def tableau_html(s, compact=False):
    cols = s["columns"]
    head = ["Basis"] + cols + (["Ratio"] if s["entering"] and s["leaving"] else [])
    rows = []
    for i, (bname, row) in enumerate(zip(s["basis"], s["rows"])):
        cells = []
        for j, v in enumerate(row):
            mark = s["pivot_row"] == i and s["pivot_col"] == j and s["leaving"]
            cells.append(f'<b class="piv">{v}</b>' if mark else v)
        if s["entering"] and s["leaving"]:
            q = s["ratios"][i][1]
            cells.append("" if q is None else q)
        rows.append([bname] + cells)
    zr = ["z<sub>j</sub> − c<sub>j</sub>"] + s["zrow"] + ([""] if s["entering"] and s["leaving"] else [])
    rows.append(zr)
    cap = f'Phase {s["phase"]}, tableau {s["iteration"]}'
    if s["entering"] and s["leaving"]:
        cap += f': {s["entering"]} enters, {s["leaving"]} leaves, pivot element {s["pivot_value"]}'
    else:
        cap += ": " + s["note"]
    t = table(head, rows, "tab")
    ops = ""
    if s["operations"]:
        ops = '<p class="ops">Row operations: ' + "; ".join(pretty_op(o) for o in s["operations"]) + "</p>"
    return f'<div class="tblock"><p class="cap">{cap}</p>{t}{ops}</div>'


all_tableaus = "".join(tableau_html(s) for s in R["steps"] if s["rows"])
pivot_summary = table(["Phase", "Step", "Entering", "Leaving", "Pivot element", "Objective after pivot"],
                      [[s["phase"], s["iteration"] + 1, s["entering"], s["leaving"], s["pivot_value"],
                        nxt["zrow"][-1] if s["phase"] == 2 else f'sum of artificials {(nxt["zrow"][-1].lstrip("-"))}']
                       for s, nxt in zip(R["steps"], R["steps"][1:]) if s["entering"] and s["leaving"]])

# ----------------------------------------------------------------- sensitivity tables
def rng(lo, hi):
    a = "−∞" if lo is None else m2(lo["value"])
    b = "+∞" if hi is None else m2(hi["value"])
    return f"{a} to {b}"


var_tbl = table(["Product", "Units", "Unit profit", "Reduced cost", "Allowable decrease", "Allowable increase",
                 "Unit-profit range"],
                [[v["name"], ex(v["value"]), u(v["objective_coef"]["value"]), u(v["reduced_cost"]["value"]),
                  "∞" if v["allow_decrease"] is None else m2(v["allow_decrease"]["value"]),
                  "∞" if v["allow_increase"] is None else m2(v["allow_increase"]["value"]),
                  rng(v["lower"], v["upper"])] for v in B["variables"]])
con_tbl = table(["Constraint", "Used", "Limit", "Slack", "Status", "Shadow price", "RHS range for the price"],
                [[c["name"], u(c["lhs"]["value"]), f'{REL[c["sense"]]} {u(c["rhs"]["value"])}', u(c["slack"]["value"]),
                  "binding" if c["binding"] else "slack", ex(c["shadow_price"]), rng(c["lower"], c["upper"])]
                 for c in B["constraints"]])
plan_tbl = table(["Product", "Units (exact)", "Units", "Unit profit", "Profit (AED)"],
                 [[p, x[p]["exact"], u(x[p]["value"]), u(B["unit_profit"][p]["value"]),
                   m2(x[p]["value"] * B["unit_profit"][p]["value"])] for p in P] +
                 [["<b>Total</b>", "", "", "", f'<b>{m2(z)}</b>']])
use_tbl = table(["Resource", "Used", "Available", "Left over"],
                [[r, u(B["resource_use"][r]["value"]), d["available"][r],
                  u(float(eval(d["available"][r])) - B["resource_use"][r]["value"])] for r in RES])

D_ = R["duality"]
cs_tbl = table(["Primal constraint", "Dual value y<sub>i</sub>", "Slack", "y<sub>i</sub> × slack"],
               [[c["name"], ex(c["y"]), u(c["slack"]["value"]), c["product"]["exact"]] for c in D_["complementary_slackness"]])
dc_tbl = table(["Dual constraint (one per product)", "Σ a<sub>ij</sub> y<sub>i</sub>", "c<sub>j</sub>", "Surplus", "Primal x<sub>j</sub>"],
               [[f'for {c["product"]}', u(c["dual_lhs"]["value"]), u(c["c"]["value"]), u(c["dual_surplus"]["value"]),
                 u(c["x"]["value"])] for c in D_["dual_constraints"]])

# ----------------------------------------------------------------- scenarios
sc_rows = []
for s in R["scenarios"]:
    if s["status"] != "optimal":
        continue
    sc_rows.append([s["label"]] + [u(s["x"][p]["value"]) for p in P] +
                   [m2(s["z"]["value"]), ("+" if s["dz"]["value"] > 0 else "") + m2(s["dz"]["value"]),
                    m2(s["integer_z"]["value"]), "same" if s["basis_same"] else "changed"])
sc_tbl = table(["Scenario", "Chair", "Table", "Bookshelf", "Desk", "LP profit", "Change", "Whole-unit profit", "Basis"], sc_rows, "small")
s1 = SC["Carpentry +10% (280 -> 308 h)"]
s_ch = SC["Chair price 190 -> 180 (profit 74 -> 64)"]
s_wood = SC["Wood cost 6 -> 7.5 AED per board-ft (+25%)"]
s_tab = SC["Table demand cap 40 -> 25"]
s_nod = SC["Desk contract removed (5 -> 0)"]
s_d15 = SC["Desk contract raised to 15"]
s_mach = SC["Machine hours 150 -> 120"]
s_dp = [s for s in R["scenarios"] if s["label"].startswith("Desk price")][0]
s_fin = SC["Finishing +10% (200 -> 220 h)"]
s_all = SC["All labour +10% (carpentry 308 h, finishing 220 h)"]
PERF = R["performance"]

# ----------------------------------------------------------------- comparison
order = ["LP optimum (fractional)", "Branch and bound (whole units)", "LP optimum rounded down",
         "Same share of every demand cap", "Greedy: highest profit margin (%) first",
         "Greedy: highest profit per unit first"]
cmp_tbl = table(["Plan", "Chair", "Table", "Bookshelf", "Desk", "Carpentry used", "Profit (AED)", "Gap to best whole-unit plan"],
                [[k] + [u(ALT[k]["plan"][p]["value"]) for p in P] + [u(ALT[k]["carpentry_used"]["value"]),
                 m2(ALT[k]["profit"]["value"]), "LP bound" if k.startswith("LP optimum (") else
                 ("best" if k.startswith("Branch") else f'{ALT[k]["gap_vs_integer_pct"]:.2f}%')] for k in order], "small")
g_unit = ALT["Greedy: highest profit per unit first"]
g_marg = ALT["Greedy: highest profit margin (%) first"]
share = ALT["Same share of every demand cap"]
rd = ALT["LP optimum rounded down"]

s0 = R["steps"][0]
_r = [(s0["basis"][i], q) for i, q in s0["ratios"] if q is not None]
_min = [b for b, q in _r if q == s0["ratios"][s0["pivot_row"]][1]][0]
first_pivot_text = (f'the entering variable is {s0["entering"]} (its z<sub>j</sub> − c<sub>j</sub> = {s0["zrow"][s0["pivot_col"]]} is the most negative; Desk has the same value, and the tie goes to the lower index). '
                    f'The ratio test gives ' + ", ".join(f"{q} for row {b}" for b, q in _r) +
                    f'. The smallest ratio is in row {_min}, so {s0["leaving"]} leaves, with pivot element {s0["pivot_value"]}. Row operations: ' +
                    "; ".join(pretty_op(o) for o in s0["operations"]) + ".")
_sw = R["sweeps"]["chair_price"]
_no = [p["value"] for p in _sw if p["x"] and p["x"][0] < 1e-9]
_cap = [p["value"] for p in _sw if p["x"] and p["x"][0] > 100 - 1e-9]
_low = [p for p in _sw if p["value"] == max(_no)][0]
chair_sweep_text = (f"At {max(_no):.0f} AED and below, no chairs are made and desks come back into the plan "
                    f"({u(_low['x'][3])} desks, {u(_low['x'][1])} tables). From {min(_cap):.0f} AED upwards, chairs reach their market limit of 100.")
dash_png = os.path.join(ROOT, "report", "dashboard.png")
dash_img = png(dash_png, "Screenshot of the sensitivity dashboard") if os.path.exists(dash_png) else ""

per_carp = {p: B["unit_profit"][p]["value"] / float(eval(d["usage"]["Carpentry hours"][p])) for p in P}

html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Production Planning with a Sensitivity Analysis Dashboard</title>
<style>
@page {{ size: A4; margin: 18mm 16mm 18mm 16mm; }}
body {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #191919; }}
h1 {{ font-size: 20pt; margin: 0 0 4pt; }}
h2 {{ font-size: 13.5pt; margin: 18pt 0 6pt; border-bottom: 1px solid #d0d0d0; padding-bottom: 3pt; break-after: avoid; }}
h3 {{ font-size: 11pt; margin: 12pt 0 4pt; break-after: avoid; }}
p {{ margin: 4pt 0 6pt; }}
table {{ border-collapse: collapse; margin: 6pt 0 10pt; font-size: 9.5pt; break-inside: avoid; }}
th, td {{ border-bottom: 1px solid #e0e0e0; padding: 3pt 7pt; text-align: right; }}
th {{ background: #f3f3f3; font-weight: 600; }}
th:first-child, td:first-child {{ text-align: left; }}
table.small {{ font-size: 8.6pt; }}
table.tab {{ font-size: 7.2pt; font-family: Consolas, "Courier New", monospace; }}
table.tab th, table.tab td {{ padding: 1.5pt 3pt; }}
.piv {{ background: #ffe08a; padding: 0 2pt; }}
.cap {{ font-weight: 600; font-size: 9pt; margin: 8pt 0 0; }}
.ops {{ font-size: 8pt; color: #444; margin: 0 0 6pt; }}
.tblock {{ break-inside: avoid; }}
.dec {{ color: #666; }}
.cover {{ border-bottom: 2px solid #191919; padding-bottom: 10pt; margin-bottom: 10pt; }}
.cover p {{ margin: 2pt 0; color: #333; }}
.summary {{ background: #f6f6f6; border-left: 3px solid #257de0; padding: 8pt 12pt; margin: 10pt 0; }}
.summary ul {{ margin: 4pt 0; padding-left: 16pt; }}
.lp {{ background: #fafafa; border: 1px solid #e0e0e0; padding: 8pt 12pt; }}
table.form td {{ border: none; padding: 1pt 6pt; }}
td.l {{ text-align: left; }}
table.files td, table.files th {{ text-align: left; }}
.note {{ color: #666; }}
.fig {{ break-inside: avoid; margin: 8pt 0; }}
.fig svg {{ width: 100%; height: auto; }}
.figcap {{ font-size: 9pt; color: #555; margin-top: 2pt; }}
code {{ font-family: Consolas, monospace; font-size: 9pt; background: #f3f3f3; padding: 0 3pt; }}
.formula {{ text-align: center; margin: 6pt 0; font-style: italic; }}
.pb {{ break-before: page; }}
</style></head><body>

<div class="cover">
<h1>Production Planning with a Sensitivity Analysis Dashboard</h1>
<p><b>MATH F212 Optimization</b>, I Semester 2026-27, BITS Pilani Dubai Campus</p>
<p>Project 26 (Sensitivity Analysis Dashboard), built on Project 3 (Production Planning)</p>
<p>Group: {TEAM_TEXT} · Course instructor: Prof. A. Somasundaram</p>
</div>

<div class="summary"><b>Summary</b>
<ul>
<li>A four-product furniture workshop is modelled as a linear program with 4 variables and 10 constraints (4 resources, 4 market limits, 2 signed contracts).</li>
<li>The model is solved with a <b>two-phase simplex method written from scratch</b> in exact fractions. The same code computes shadow prices, reduced costs, ranges, the dual and a whole-number plan by branch and bound.</li>
<li><b>Optimal plan:</b> {u(x["Chair"]["value"])} chairs, {u(x["Table"]["value"])} tables, {u(x["Bookshelf"]["value"])} bookshelves and {u(x["Desk"]["value"])} desks per week, for a profit of <b>AED {m2(z)}</b>. In whole units: {", ".join(u(INT["x"][p]["value"]) for p in P)}, AED {m2(INT["z"]["value"])}.</li>
<li><b>Carpentry time is the main bottleneck</b> (shadow price AED {m2(carp["shadow_price"]["value"])} per hour, valid from {m2(carp["lower"]["value"])} to {m2(carp["upper"]["value"])} h). Finishing time and wood are also used up; machine time is not.</li>
<li>The desk has the highest unit profit but is made only to meet its contract. A planner who makes the most profitable product first earns <b>{g_unit["gap_vs_integer_pct"]:.2f}% less</b> than the optimal whole-unit plan.</li>
<li>Raising all labour by 10% (carpentry and finishing together) adds <b>AED {m2(s_all["dz"]["value"])}</b> a week; almost all of the gain comes from carpentry.</li>
<li>An interactive dashboard (a single HTML file) re-solves the model whenever a price, cost, availability or demand changes.</li>
</ul></div>

<h3>Where each project requirement is covered</h3>
{table(["Requirement (from the project list)", "Where"], cls="files", rows=[
    ["1. Problem statement", "Section 1"], ["2. Decision variables", "Section 2"], ["3. Objective function", "Section 3"],
    ["4. Constraints", "Section 4"], ["5. Mathematical formulation", "Section 5"],
    ["6. Solution methodology and usage of software/tool", "Section 6 (6.5: why these algorithms)"],
    ["7. Implementation", "Section 7, Appendix A (every tableau), dashboard (Figure 1)"],
    ["8. Optimal solution", "Section 8 (with solver performance)"], ["9. Interpretation of the solution", "Section 9"],
    ["10. At least one what-if / sensitivity analysis", f"Section 10 ({len(R['scenarios'])} scenarios, 3 sweeps)"],
    ["11. Limitations", "Section 11"], ["12. Comparison with a non-optimal or alternative solution", "Section 12"],
    ["Project 26: user can change product profit, resource availability, resource costs and demand", "Dashboard (Section 7, Figure 1); unit profit = price − resource cost, so changing a price changes the product's profit"],
    ["Project 26: re-solve and show how the optimal solution changes", "Dashboard (base plan vs new plan, changed cells marked); Section 10"],
    ['Project 26 example: "labour availability increases by 10%"', "Section 10.1 (carpentry, finishing, and both)"],
    ['Project 26 example: "profit of Product A decreases"', "Section 10.2 (Product A = chair)"],
    ["Project 3: optimal quantities, maximum profit, bottleneck resource", "Sections 8 and 9.3"],
])}

<h2>1. Problem statement</h2>
<p>A small furniture workshop makes four products: chairs, tables, bookshelves and desks. Each week it has a fixed amount of four resources: carpentry hours, finishing hours, wood and machine hours. Each product uses the resources in different amounts, sells at a different price, and can only be sold up to a market limit. The workshop has signed two contracts that must be met: at least {d["min_demand"]["Table"]} tables for a hotel and at least {d["min_demand"]["Desk"]} desks for a school.</p>
<p><b>Question.</b> How many units of each product should be made next week to maximise profit? Which resource limits profit most? How does the best plan change if a price, a resource cost, the amount of a resource or the demand changes?</p>
{data_tbl}
{res_tbl}
<p class="note">All figures are illustrative values chosen for this project (in AED), not data from a real company. Resource costs are treated as variable costs: a resource is paid for only when it is used.</p>

<h2>2. Decision variables</h2>
<p>x<sub>1</sub>, x<sub>2</sub>, x<sub>3</sub>, x<sub>4</sub> = number of <b>chairs, tables, bookshelves and desks</b> made in the week. In the LP they are continuous; Section 12 adds the requirement that they be whole numbers.</p>

<h2>3. Objective function</h2>
<p>The profit of one unit is its selling price minus the cost of the resources it uses:</p>
<p class="formula">p<sub>j</sub> = price<sub>j</sub> − Σ<sub>i</sub> a<sub>ij</sub> · cost<sub>i</sub></p>
{profit_tbl}
<p>Objective: <b>maximise Z = {lin(R["lp"]["c"])}</b> (AED per week). Building the profit from price and cost, rather than typing it in, is what lets the dashboard change prices and resource costs separately.</p>

<h2>4. Constraints</h2>
<ul>
<li><b>Resources (4):</b> the amount of each resource used by the plan cannot exceed what is available, Σ<sub>j</sub> a<sub>ij</sub> x<sub>j</sub> ≤ b<sub>i</sub>.</li>
<li><b>Market limits (4):</b> x<sub>j</sub> ≤ market maximum for each product.</li>
<li><b>Contracts (2):</b> x<sub>2</sub> ≥ {d["min_demand"]["Table"]} and x<sub>4</sub> ≥ {d["min_demand"]["Desk"]}. Because these are ≥ constraints, the origin is not feasible and the simplex method needs a Phase I to find a starting plan.</li>
<li><b>Non-negativity:</b> x<sub>j</sub> ≥ 0.</li>
</ul>

<h2>5. Mathematical formulation</h2>
{formulation}
<p>In standard form, slack variables s<sub>1</sub>…s<sub>8</sub> are added to the ≤ rows, surplus variables e<sub>9</sub>, e<sub>10</sub> are subtracted from the two ≥ rows, and artificial variables a<sub>9</sub>, a<sub>10</sub> give those rows a starting basis. The tableau therefore has 16 columns and 10 rows.</p>

<h2>6. Solution methodology and software</h2>
<h3>6.1 Two-phase simplex method</h3>
<p>The solver (<code>solver/lp.py</code>) is written in Python using <code>fractions.Fraction</code>, so every tableau entry is exact (for example 1160/23 rather than 50.434782…). No optimisation library is used by the solver.</p>
<ul>
<li><b>Phase I</b> maximises −(a<sub>9</sub> + a<sub>10</sub>). If the best value is below zero there is no feasible plan. Otherwise any artificial variable still in the basis at value 0 is pivoted out.</li>
<li><b>Phase II</b> starts from that basis with the real unit profits.</li>
<li><b>Entering variable:</b> most negative z<sub>j</sub> − c<sub>j</sub> (Dantzig's rule). <b>Leaving variable:</b> minimum ratio test, with ties going to the smallest variable index.</li>
<li><b>Anti-cycling:</b> right after a degenerate pivot (step length 0), the entering rule switches to Bland's smallest-index rule until a pivot makes progress. The test suite includes Beale's example, which cycles under the plain Dantzig rule; the solver finishes it.</li>
<li>The solver reports "infeasible" when Phase I ends with artificials above zero, and "unbounded" when the entering column has no positive entry.</li>
</ul>
<h3>6.2 Sensitivity analysis from the optimal basis</h3>
<p>With B the optimal basis matrix and c<sub>B</sub> the profits of the basic variables:</p>
<ul>
<li>Shadow prices (dual values): <b>y = c<sub>B</sub> B<sup>−1</sup></b>. y<sub>i</sub> is the change in optimal profit per unit increase of right-hand side b<sub>i</sub>.</li>
<li>Reduced costs: <b>d<sub>j</sub> = c<sub>j</sub> − y A<sub>j</sub></b>. For a product not in the plan, −d<sub>j</sub> is how much its unit profit must rise before it enters.</li>
<li>Right-hand-side range: the basic solution x<sub>B</sub> + Δ B<sup>−1</sup>e<sub>i</sub> must stay ≥ 0. The Δ values allowed give the interval in which y<sub>i</sub> stays valid.</li>
<li>Objective-coefficient range for a basic variable in row r: every non-basic d<sub>k</sub> − Δ·(B<sup>−1</sup>A<sub>k</sub>)<sub>r</sub> must stay ≤ 0.</li>
</ul>
<h3>6.3 Duality, integer plan and dashboard</h3>
<ul>
<li><code>dual_of()</code> builds the dual LP automatically (min b·y, Aᵀy ≥ c, sign of y<sub>i</sub> set by the row type). It is solved with the same simplex code to check strong duality and complementary slackness.</li>
<li><code>branch_and_bound()</code> finds the best whole-number plan. It searches depth-first, branches on the most fractional variable, and prunes nodes whose LP bound cannot beat the best plan found so far.</li>
<li>The dashboard (<code>Sensitivity-Dashboard.html</code>) runs a JavaScript port of the same algorithm in the browser and re-solves after every change.</li>
</ul>
<h3>6.4 How the code was checked</h3>
<ul>
<li>On <b>600 random LPs</b> (mixed ≤, ≥ and = rows, negative right-hand sides, max and min), the simplex optimum equals the best corner point found by brute-force enumeration, in exact arithmetic. Infeasible cases are detected correctly.</li>
<li>The Reddy Mikks textbook example (Taha) gives the published optimum, shadow prices (0.75, 0.5) and ranges.</li>
<li>Shadow prices and ranges are checked on 288 random LPs by actually changing the data inside and outside the reported ranges and re-solving.</li>
<li>Strong duality and complementary slackness hold on 222 random LPs.</li>
<li>Branch and bound equals brute-force integer search on 103 LPs.</li>
<li>The JavaScript port matches the Python solver on 501 LPs, including every shadow price and range.</li>
<li>In Google Colab, the notebook compares the results with SciPy's HiGHS solver.</li>
</ul>

<h3>6.5 Why these algorithms</h3>
<ul>
<li><b>Simplex rather than a library call.</b> The model is a linear program with a few rows, which the simplex method solves exactly in a handful of pivots. Writing it ourselves shows every tableau and pivot (the course's learning outcome). It also gives the optimal basis B, from which all the sensitivity results come; a black-box solver only returns the numbers.</li>
<li><b>Two-phase rather than Big-M.</b> The two ≥ contract rows need artificial variables. Phase I avoids choosing a "large enough" M and gives a clean infeasibility test (sum of artificials above zero), which the dashboard needs when a user sets an impossible contract.</li>
<li><b>Exact fractions rather than floating point.</b> The tableaus print as exact values (1160/23), ties in the ratio test are detected exactly, and "binding" means exactly zero slack. The browser version uses floating point with a 10<sup>−9</sup> tolerance and is checked against the exact solver.</li>
<li><b>Branch and bound for whole units</b>, because rounding the LP answer is feasible here but not optimal (Section 12). The model is small, so a depth-first search with LP bounds finishes quickly.</li>
</ul>

<h2>7. Implementation</h2>
<p>The project is organised as follows:</p>
<ul>
<li><code>solver/lp.py</code>: simplex, sensitivity, dual, branch and bound.</li>
<li><code>solver/model.py</code>: workshop data, model builder, heuristic plans, what-if helpers.</li>
<li><code>analysis.py</code>: every number and chart in this report.</li>
<li><code>tests/</code>: the checks listed above.</li>
<li><code>notebook/</code>: a Colab notebook that runs the whole study step by step.</li>
<li><code>Sensitivity-Dashboard.html</code>: the interactive dashboard.</li>
</ul>
<p>The solver keeps a log of every tableau, so the method can be followed step by step. The base model needs {B["pivots"]} pivots: 2 in Phase I (Table and Desk enter to satisfy the contracts) and 5 in Phase II.</p>
{pivot_summary}
<p>All {sum(1 for s in R["steps"] if s["rows"])} tableaus, with the pivot element highlighted, the ratio test and the row operations, are in Appendix A. For example, in the first Phase I pivot {first_pivot_text}</p>
<div class="fig">{dash_img}<p class="figcap">Figure 1. The dashboard. Inputs on the left. On the right: profit, the whole-unit plan, the bottleneck, a plain-language reading of the result, the plan with reduced costs and ranges, the constraints with shadow prices, parameter sweeps, and a comparison with simple rules.</p></div>

<h2>8. Optimal solution</h2>
{plan_tbl}
{use_tbl}
<p>The workshop should make <b>{u(x["Chair"]["value"])} chairs, {u(x["Table"]["value"])} tables, {u(x["Bookshelf"]["value"])} bookshelves and {u(x["Desk"]["value"])} desks</b>, for a maximum weekly profit of <b>Z* = {B["z"]["exact"]} = AED {m2(z)}</b>. Since part units cannot be sold, the whole-unit plan from branch and bound is <b>{", ".join(f'{u(INT["x"][p]["value"])} {p.lower()}s' for p in P)}</b> with profit <b>AED {m2(INT["z"]["value"])}</b>. That is only {m2(z - INT["z"]["value"])} below the LP bound; {INT["nodes"]} LP relaxations were solved to prove it.</p>

<p><b>Solver performance</b> (measured on a Windows laptop):</p>
<ul>
<li><b>Python, exact fractions:</b> one full solve with sensitivity takes {PERF["python_lp_ms"]} ms; branch and bound takes {PERF["python_bb_ms"]:.0f} ms.</li>
<li><b>Dashboard (JavaScript):</b> {PERF["js_lp_ms"]} ms per solve and {PERF["js_bb_ms"]} ms for branch and bound. Each 81-point sweep chart re-solves in a few milliseconds, so the dashboard updates while a slider is still moving.</li>
</ul>

<h2>9. Interpretation of the solution</h2>
<h3>9.1 Products: reduced costs and ranges</h3>
{var_tbl}
<h3>9.2 Constraints: shadow prices and ranges</h3>
{con_tbl}
<h3>9.3 What the numbers mean for the workshop</h3>
<ul>
<li><b>Carpentry is the bottleneck.</b> Its shadow price is AED {m2(carp["shadow_price"]["value"])} per hour. This is on top of the 30 AED an hour already counted in the unit profits, so overtime carpentry is worth buying at up to 30 + {m2(carp["shadow_price"]["value"])} = <b>{m2(30 + carp["shadow_price"]["value"])} AED an hour</b>. The value holds between {m2(carp["lower"]["value"])} and {m2(carp["upper"]["value"])} hours.</li>
<li><b>Finishing time and wood are also binding</b>, but each is worth less at the margin: AED {m2(C["Finishing hours"]["shadow_price"]["value"])} per finishing hour and AED {m2(C["Wood (board-ft)"]["shadow_price"]["value"])} per board-foot. The wood value is valid only up to {m2(C["Wood (board-ft)"]["upper"]["value"])} board-feet; beyond that, wood stops being scarce.</li>
<li><b>Machine time has {u(C["Machine hours"]["slack"]["value"])} spare hours</b>, so its shadow price is 0. Buying more machine time adds nothing, and the workshop could lose up to {u(C["Machine hours"]["slack"]["value"])} hours without any effect.</li>
<li><b>No market limit is binding.</b> The workshop is limited by its own capacity, not by demand, so marketing to sell more would not raise profit.</li>
<li><b>The desk paradox.</b> The desk has the highest unit profit (AED {u(B["unit_profit"]["Desk"]["value"])}) but is made only to meet the contract. Per carpentry hour it earns the least: {", ".join(f"{p} {per_carp[p]:.2f}" for p in P)} AED per hour. Its unit profit would have to rise above <b>AED {m2(desk["upper"]["value"])}</b> (a price above AED {m2(s_dp["break_even_price"]["value"])}) before making more desks pays.</li>
<li><b>The school contract has a cost.</b> Its shadow price is {m2(C["Contract Desk"]["shadow_price"]["value"])}: every desk the contract requires lowers profit by AED {m2(-C["Contract Desk"]["shadow_price"]["value"])}. The 5-desk contract costs {m2(-5 * C["Contract Desk"]["shadow_price"]["value"])} AED a week. That is useful when deciding whether to renew it, or what price to ask for extra desks.</li>
<li>The table contract (≥ {d["min_demand"]["Table"]}) is not binding; the optimal plan already makes {u(x["Table"]["value"])} tables.</li>
<li>The optimum is <b>non-degenerate</b> (every basic variable is positive), so the shadow prices are unique.</li>
</ul>
<h3>9.4 The dual problem</h3>
<p>The dual has one variable per constraint and one constraint per product: minimise Σ b<sub>i</sub> y<sub>i</sub> subject to Σ<sub>i</sub> a<sub>ij</sub> y<sub>i</sub> ≥ p<sub>j</sub>. Here y<sub>i</sub> ≥ 0 for ≤ rows and y<sub>i</sub> ≤ 0 for the two ≥ contract rows. Read economically, the dual prices the workshop's resources and commitments so that no product earns more than the resources it uses are worth.</p>
<p>Solved separately with the same simplex code, the dual optimum is <b>{D_["dual_z"]["exact"]} = AED {m2(D_["dual_z"]["value"])}</b>, equal to the primal optimum (strong duality). Its solution is identical to the shadow prices in 9.2. Complementary slackness holds on every row: each dual value or slack is zero. Every dual constraint is tight because all four products are basic.</p>
{cs_tbl}
{dc_tbl}

<h2>10. What-if and sensitivity analysis</h2>
<p>Each scenario changes one input from the base data and re-solves the full model.</p>
{sc_tbl}
<h3>10.1 "What happens if labour availability increases by 10%?"</h3>
<p>Carpentry goes from 280 to 308 hours and profit rises by <b>AED {m2(s1["dz"]["value"])}</b> to {m2(s1["z"]["value"])}. The shadow price predicts 28 × {m2(carp["shadow_price"]["value"])} = {m2(s1["shadow_prediction"]["value"])}. The real gain is slightly smaller because 308 h is past the top of the valid range ({m2(carp["upper"]["value"])} h). There the basis changes: wood stops being binding and the table market limit becomes binding (tables reach 40). Figure 2 shows profit against carpentry hours. It is piecewise linear and concave, and its slope (the shadow price of carpentry) falls in steps as each new limit is reached. The exact pieces, taken from the right-hand-side ranges, are: {seg_text(R["segments"]["carpentry"], "h")}.</p>
<p>The workshop has two kinds of labour, carpentry and finishing, so the question can be read three ways:</p>
<ul>
<li><b>Finishing only</b> (200 → 220 h): profit rises by just AED {m2(s_fin["dz"]["value"])}. Finishing is worth 8.91 per hour only up to {m2(C["Finishing hours"]["upper"]["value"])} h; beyond that, carpentry and wood are the limit.</li>
<li><b>Carpentry only</b>: +AED {m2(s1["dz"]["value"])}, as above.</li>
<li><b>Both labour pools</b>: +AED {m2(s_all["dz"]["value"])}, to {m2(s_all["z"]["value"])} ({m2(s_all["integer_z"]["value"])} in whole units). Chairs rise to their market limit of 100; carpentry and wood bind, and finishing now has spare hours.</li>
</ul>
<p>The lesson for the workshop: extra hours pay only where the bottleneck is. Hiring extra finishers alone would add little.</p>
<div class="fig">{svg("carpentry_sweep.svg")}<p class="figcap">Figure 2. Optimal profit as carpentry hours change. Shaded: the range where the shadow price of 37.83 AED/h is valid. Each kink is a change of optimal basis.</p></div>
<h3>10.2 "What happens if the profit of Product A decreases?"</h3>
<p>Product A is the chair. Its unit-profit range is {rng(V["Chair"]["lower"], V["Chair"]["upper"])}. A drop of 10 AED in the chair price (unit profit 74 → 64) is outside that range, so the mix changes: chairs fall to {u(s_ch["x"]["Chair"]["value"])}, tables rise to {u(s_ch["x"]["Table"]["value"])}, and profit falls by AED {m2(-s_ch["dz"]["value"])}. Figure 3 sweeps the chair price in 1-AED steps. {chair_sweep_text}</p>
<div class="fig">{svg("chair_price_mix.svg")}<p class="figcap">Figure 3. The optimal number of each product as the chair price changes. The narrow chair-profit range (72.23 to 76.00) appears as the steep middle section.</p></div>
<h3>10.3 Resource cost, demand and contract changes</h3>
<ul>
<li><b>Wood cost +25%</b> (6 → 7.5 AED per board-foot) lowers every unit profit, bookshelves most (22 bd-ft each). Profit falls by AED {m2(-s_wood["dz"]["value"])}, and chairs rise to their market limit of {u(s_wood["x"]["Chair"]["value"])}.</li>
<li><b>Table demand falls to 25.</b> The plan already makes {u(x["Table"]["value"])} tables, so the cut binds. Profit drops only {m2(-s_tab["dz"]["value"])} AED because the freed capacity moves to other products.</li>
<li><b>Desk contract removed:</b> profit +{m2(s_nod["dz"]["value"])} = 5 × {m2(-C["Contract Desk"]["shadow_price"]["value"])}, as the shadow price predicts. <b>Desk contract raised to 15:</b> profit −{m2(-s_d15["dz"]["value"])} = 10 × {m2(-C["Contract Desk"]["shadow_price"]["value"])}, with the basis unchanged (15 is inside the range 0 to {m2(C["Contract Desk"]["upper"]["value"])}). Figure 4 shows the full picture. The cost per extra contract desk rises in steps: {seg_text(R["segments"]["desk_contract"], "desks", neg=True)}.</li>
<li><b>Machine hours 150 → 120:</b> no change in plan or profit, as the 47.5 h of slack predicts.</li>
<li><b>Desk price {d["price"]["Desk"]} → {m2(s_dp["break_even_price"]["value"] + 5)}</b> (just above the computed break-even price of {m2(s_dp["break_even_price"]["value"])}): desks enter the plan ({u(s_dp["x"]["Desk"]["value"])} units), exactly as the objective range predicts.</li>
</ul>
<div class="fig">{svg("desk_contract.svg")}<p class="figcap">Figure 4. Optimal profit against the number of desks the contract requires.</p></div>

<h2>11. Limitations</h2>
<ul>
<li><b>Linearity.</b> Unit profits and resource use per unit are taken as constant. In practice, wood bought in bulk is cheaper and overtime is paid at a higher rate, which would need a non-linear or piecewise-linear model.</li>
<li><b>Fractional plans.</b> The LP allows 50.43 chairs. Branch and bound gives the whole-number plan, but integer programs do not have shadow prices in the same sense, so the sensitivity results apply to the LP.</li>
<li><b>Certainty.</b> Prices, times and demand are fixed numbers. The ranges show how far each can move before the plan changes, but not how likely that is. A stochastic or robust model would be the next step.</li>
<li><b>One input at a time.</b> Each range assumes all other inputs stay fixed (no 100% rule is applied). Simultaneous changes need a re-solve, which the dashboard does instantly.</li>
<li><b>Single period.</b> There is no inventory, set-up time or carry-over between weeks.</li>
<li><b>Illustrative data.</b> The numbers were chosen to show the method; a real plan needs measured times and costs.</li>
</ul>

<h2>12. Comparison with non-optimal and alternative solutions</h2>
<p>Each rule below starts from the contract minimums, then makes as many whole units as fit, product by product.</p>
{cmp_tbl}
<div class="fig">{svg("plan_comparison.svg")}<p class="figcap">Figure 5. Weekly profit of each plan. The highlighted bar is the best whole-unit plan.</p></div>
<ul>
<li><b>"Make the most profitable product first"</b> fills carpentry with desks (6 h each) and earns AED {m2(g_unit["profit"]["value"])}, which is <b>{g_unit["gap_vs_integer_pct"]:.2f}%</b> below the optimum, about AED {m2(INT["z"]["value"] - g_unit["profit"]["value"])} a week. Unit profit is the wrong measure when one resource is scarce; what matters is profit per unit of the bottleneck, and when three resources bind, only the LP weighs them correctly.</li>
<li><b>"Highest margin first"</b> ({g_marg["gap_vs_integer_pct"]:.2f}% below) and <b>"same share of every demand limit"</b> ({share["gap_vs_integer_pct"]:.2f}% below) are better but still leave money on the table.</li>
<li><b>Rounding the LP answer down</b> is feasible but loses {rd["gap_vs_integer_pct"]:.2f}% (AED {m2(INT["z"]["value"] - rd["profit"]["value"])}), because it leaves resources idle. Branch and bound finds a different whole-number mix (56 chairs instead of 50, 30 tables instead of 31) that uses the capacity better.</li>
</ul>

<h2>13. Conclusion</h2>
<p>The LP gives a clear plan and, more usefully, the information around it. Carpentry is the constraint worth relaxing, at up to about 67.83 AED per overtime hour. Machine time and extra marketing would add nothing. The desk contract costs 16.52 AED per desk. The plan is sensitive to the chair price (a range of only 72.23 to 76.00 in unit profit), so chair pricing deserves the closest watch. A dashboard that re-solves instantly turns these one-at-a-time ranges into a tool for exploring several changes at once.</p>

<h2 class="pb">Appendix A. All simplex tableaus for the base model</h2>
<p>Columns: decision variables, slacks s<sub>1</sub>–s<sub>8</sub>, surpluses e<sub>9</sub>, e<sub>10</sub>, artificials a<sub>9</sub>, a<sub>10</sub> (Phase I only). The bottom row is z<sub>j</sub> − c<sub>j</sub>; its last entry is the objective value (in Phase I, −(a<sub>9</sub> + a<sub>10</sub>)). The pivot element is highlighted. Artificial columns are dropped in Phase II.</p>
{all_tableaus}

<h2>Appendix B. Branch and bound</h2>
<p>{INT["nodes"]} nodes were solved: {sum(1 for n in INT["tree"] if "incumbent" in n["action"])} gave a new best whole-number plan, {sum(1 for n in INT["tree"] if "bound" in n["action"])} were pruned because their LP bound could not beat the best plan, and {sum(1 for n in INT["tree"] if "infeasible" in n["action"])} were infeasible. The root branches on {INT["tree"][0]["action"].replace("branch on ", "")}. The final plan, {", ".join(u(INT["x"][p]["value"]) for p in P)}, matches SciPy's MILP solver in the notebook.</p>

<h2>Appendix C. Files and how to run them</h2>
{table(["File", "What it is"], cls="files", rows=[
    ["Sensitivity-Dashboard.html", "The dashboard. Open it in any browser; it works offline."],
    ["notebook/Production_Planning_Sensitivity.ipynb", "The full study, run top to bottom in Google Colab, including the SciPy check."],
    ["solver/lp.py, solver/model.py", "Simplex, sensitivity, dual and branch and bound; the workshop model."],
    ["analysis.py, build_report.py", "Produce every number and chart in this report and the report itself."],
    ["tests/test_lp.py, tests/test_js.cjs", "Run with <code>python tests/test_lp.py</code> and <code>node tests/test_js.cjs</code>."],
])}
</body></html>"""

out_html = os.path.join(ROOT, "report", "Report.html")
open(out_html, "w", encoding="utf-8").write(html)
pdf = os.path.join(ROOT, "report", "Production-Planning-Sensitivity-Report.pdf")
subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                f"--print-to-pdf={pdf}", "file:///" + out_html.replace("\\", "/")], check=True,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
print("wrote", pdf, os.path.getsize(pdf), "bytes")
