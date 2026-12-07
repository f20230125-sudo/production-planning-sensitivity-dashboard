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
# Group members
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

<div class="summary"><b>Abstract</b>
<p>We model a small furniture workshop that makes chairs, tables, bookshelves and desks as a linear program with 4 variables and 10 constraints (4 resources, 4 market limits and 2 contracts). We solve it with our own two-phase simplex code, which works in exact fractions and also gives the shadow prices, reduced costs, ranges, the dual and a whole-number plan using branch and bound. The optimal weekly plan is {u(x["Chair"]["value"])} chairs, {u(x["Table"]["value"])} tables, {u(x["Bookshelf"]["value"])} bookshelves and {u(x["Desk"]["value"])} desks, with a profit of AED {m2(z)}. In whole units the plan is {", ".join(u(INT["x"][p]["value"]) for p in P)} with a profit of AED {m2(INT["z"]["value"])}. Carpentry is the bottleneck: its shadow price is AED {m2(carp["shadow_price"]["value"])} per hour between {m2(carp["lower"]["value"])} and {m2(carp["upper"]["value"])} hours. Finishing time and wood are also fully used, but machine time is not. Increasing both kinds of labour by 10% raises profit by AED {m2(s_all["dz"]["value"])}, and almost all of that comes from carpentry. Making the product with the highest unit profit first (the desk) gives {g_unit["gap_vs_integer_pct"]:.2f}% less profit than the optimal whole-unit plan. For Project 26 we also built a dashboard, a single HTML file, where the user can change prices, resource costs, availabilities and demand, and the model is solved again immediately.</p></div>

<h3>Where each requirement is covered</h3>
{table(["Requirement (from the project list)", "Where"], cls="files", rows=[
    ["1. Problem statement", "Section 1"], ["2. Decision variables", "Section 2"], ["3. Objective function", "Section 3"],
    ["4. Constraints", "Section 4"], ["5. Mathematical formulation", "Section 5"],
    ["6. Solution methodology and usage of software/tool", "Section 6 (6.5: why we chose these methods)"],
    ["7. Implementation", "Section 7, Appendix A (all tableaus), dashboard (Figure 1)"],
    ["8. Optimal solution", "Section 8 (with solver run times)"], ["9. Interpretation of the solution", "Section 9"],
    ["10. At least one what-if / sensitivity analysis", f"Section 10 ({len(R['scenarios'])} scenarios, 3 sweeps)"],
    ["11. Limitations", "Section 11"], ["12. Comparison with a non-optimal or alternative solution", "Section 12"],
    ["Project 26: user can change product profit, resource availability, resource costs and demand", "Dashboard (Section 7, Figure 1). Unit profit = price − resource cost, so changing a price changes the profit of that product"],
    ["Project 26: re-solve and show how the optimal solution changes", "Dashboard (base plan and new plan side by side, changed values marked); Section 10"],
    ['Project 26 example: "labour availability increases by 10%"', "Section 10.1 (carpentry, finishing, and both)"],
    ['Project 26 example: "profit of Product A decreases"', "Section 10.2 (Product A = chair)"],
    ["Project 3: optimal quantities, maximum profit, bottleneck resource", "Sections 8 and 9.3"],
])}

<h2>1. Problem statement</h2>
<p>A small furniture workshop makes four products: chairs, tables, bookshelves and desks. Every week it has a fixed amount of four resources: carpentry hours, finishing hours, wood and machine hours. Each product uses these resources in different amounts, sells at a different price, and can only be sold up to a market limit. The workshop has also signed two contracts that it must meet: at least {d["min_demand"]["Table"]} tables for a hotel and at least {d["min_demand"]["Desk"]} desks for a school.</p>
<p>We want to find how many units of each product to make next week so that profit is as large as possible, which resource limits profit the most, and how the best plan changes when a price, a resource cost, the amount of a resource or the demand changes.</p>
{data_tbl}
{res_tbl}
<p class="note">The figures (in AED) were chosen by us for this project and do not come from a real company. Resource costs are treated as variable costs, so a resource is only paid for when it is used.</p>

<h2>2. Decision variables</h2>
<p>Let x<sub>1</sub>, x<sub>2</sub>, x<sub>3</sub>, x<sub>4</sub> be the number of chairs, tables, bookshelves and desks made in one week. In the LP these can take fractional values; in Section 12 we also solve the version where they must be whole numbers.</p>

<h2>3. Objective function</h2>
<p>The profit on one unit is its selling price minus the cost of the resources used to make it:</p>
<p class="formula">p<sub>j</sub> = price<sub>j</sub> − Σ<sub>i</sub> a<sub>ij</sub> · cost<sub>i</sub></p>
{profit_tbl}
<p>So the objective is to <b>maximise Z = {lin(R["lp"]["c"])}</b> (AED per week). We calculate the unit profit from the price and the resource costs instead of entering it directly, so that in the dashboard a price and a resource cost can be changed separately.</p>

<h2>4. Constraints</h2>
<ul>
<li>Resource constraints (4): the amount of each resource used cannot be more than what is available, Σ<sub>j</sub> a<sub>ij</sub> x<sub>j</sub> ≤ b<sub>i</sub>.</li>
<li>Market limits (4): x<sub>j</sub> ≤ the market maximum for each product.</li>
<li>Contracts (2): x<sub>2</sub> ≥ {d["min_demand"]["Table"]} and x<sub>4</sub> ≥ {d["min_demand"]["Desk"]}. Since these are ≥ constraints, x = 0 is not feasible, so the simplex method needs a Phase I to find a starting basic feasible solution.</li>
<li>Non-negativity: x<sub>j</sub> ≥ 0.</li>
</ul>

<h2>5. Mathematical formulation</h2>
{formulation}
<p>For the simplex method we add slack variables s<sub>1</sub>…s<sub>8</sub> to the ≤ rows, subtract surplus variables e<sub>9</sub>, e<sub>10</sub> from the two ≥ rows, and add artificial variables a<sub>9</sub>, a<sub>10</sub> to those two rows to get a starting basis. The tableau has 16 columns and 10 rows.</p>

<h2>6. Solution methodology and software used</h2>
<p><b>Software and tools.</b> The solver and the analysis are written in Python 3 using only the standard library (<code>fractions.Fraction</code> for exact arithmetic). The dashboard is an HTML page with the solver written again in JavaScript, so it runs in any browser without installing anything. The whole study is also in a Jupyter notebook, which we ran on Google Colab. SciPy (HiGHS) is used only in the notebook, to check our answers. The charts are drawn as SVG by our own script, and the report is generated from the same results file, so the numbers in the text are the ones the code produced.</p>
<h3>6.1 Two-phase simplex method</h3>
<p>Our solver (<code>solver/lp.py</code>) uses <code>fractions.Fraction</code>, so every entry of the tableau is exact (for example 1160/23 instead of 50.434782…). It does not call any optimisation library. It works as follows:</p>
<ul>
<li>Phase I maximises −(a<sub>9</sub> + a<sub>10</sub>). If the best value is below zero there is no feasible plan. If an artificial variable is still in the basis at zero level, it is pivoted out.</li>
<li>Phase II starts from this basis and uses the actual unit profits.</li>
<li>The entering variable is the one with the most negative z<sub>j</sub> − c<sub>j</sub> (Dantzig's rule), and the leaving variable is chosen by the minimum ratio test. Ties go to the smallest variable index.</li>
<li>To avoid cycling, after a degenerate pivot (step length 0) the solver switches to Bland's smallest-index rule until a pivot makes progress. We tested this on Beale's example, which cycles under the plain Dantzig rule; our solver finishes it.</li>
<li>The solver returns "infeasible" if Phase I ends with an artificial variable above zero, and "unbounded" if the entering column has no positive entry.</li>
</ul>
<h3>6.2 Sensitivity analysis from the optimal basis</h3>
<p>Let B be the optimal basis matrix and c<sub>B</sub> the profits of the basic variables. Then:</p>
<ul>
<li>Shadow prices (dual values) are <b>y = c<sub>B</sub> B<sup>−1</sup></b>. y<sub>i</sub> is the change in optimal profit when the right-hand side b<sub>i</sub> goes up by one unit.</li>
<li>Reduced costs are <b>d<sub>j</sub> = c<sub>j</sub> − y A<sub>j</sub></b>. For a product that is not in the plan, −d<sub>j</sub> is how much its unit profit has to rise before it enters.</li>
<li>Right-hand-side range: the basic solution x<sub>B</sub> + Δ B<sup>−1</sup>e<sub>i</sub> must stay ≥ 0. The values of Δ that satisfy this give the interval in which y<sub>i</sub> stays valid.</li>
<li>Objective coefficient range for a basic variable in row r: every non-basic d<sub>k</sub> − Δ·(B<sup>−1</sup>A<sub>k</sub>)<sub>r</sub> must stay ≤ 0.</li>
</ul>
<h3>6.3 Duality, integer plan and dashboard</h3>
<ul>
<li><code>dual_of()</code> writes down the dual LP automatically (min b·y, Aᵀy ≥ c, with the sign of each y<sub>i</sub> set by the row type). We solve it with the same simplex code to check strong duality and complementary slackness.</li>
<li><code>branch_and_bound()</code> finds the best whole-number plan. It searches depth-first, branches on the variable whose value is most fractional, and drops any node whose LP bound cannot beat the best whole-number plan found so far.</li>
<li>The dashboard (<code>Sensitivity-Dashboard.html</code>) runs the same algorithm in JavaScript in the browser and solves the model again after every change.</li>
</ul>
<h3>6.4 Testing</h3>
<p>We checked the code in the following ways:</p>
<ul>
<li>On 600 random LPs (with ≤, ≥ and = rows, negative right-hand sides, both max and min), the simplex optimum was equal to the best corner point found by brute-force enumeration, in exact arithmetic. Infeasible cases were detected correctly.</li>
<li>The Reddy Mikks example from Taha gives the same optimum, shadow prices (0.75, 0.5) and ranges as the textbook.</li>
<li>On 288 random LPs we changed the data just inside and just outside each reported range and solved again, to confirm the shadow prices and ranges.</li>
<li>Strong duality and complementary slackness hold on 222 random LPs.</li>
<li>Branch and bound gives the same answer as a brute-force integer search on 103 LPs.</li>
<li>The JavaScript version gives the same results as the Python solver on 501 LPs, including all shadow prices and ranges.</li>
<li>In Google Colab, the notebook compares our results with SciPy's HiGHS solver; all 300 random LPs in that test agree.</li>
</ul>

<h3>6.5 Why we chose these methods</h3>
<ul>
<li>Simplex instead of a library call. The model is small, so the simplex method solves it exactly in a few pivots. Writing it ourselves lets us show every tableau and pivot, and it gives us the optimal basis B, which all of the sensitivity results are calculated from. A library solver would only return the final numbers.</li>
<li>Two-phase instead of Big-M. The two ≥ contract rows need artificial variables. With Phase I we do not have to choose a value for M, and we get a simple infeasibility test (the sum of the artificials stays above zero). The dashboard needs this when a user enters a contract that cannot be met.</li>
<li>Exact fractions instead of floating point. The tableaus come out as exact values such as 1160/23, ties in the ratio test are found exactly, and a constraint counts as binding only when its slack is exactly zero. The browser version uses floating point with a tolerance of 10<sup>−9</sup>, and we compared it with the exact solver.</li>
<li>Branch and bound for whole units. Rounding the LP answer down gives a feasible plan here, but not the best one (Section 12). Since the model is small, a depth-first search with LP bounds finishes quickly.</li>
</ul>

<h2>7. Implementation</h2>
<p>The code is split into these files:</p>
<ul>
<li><code>solver/lp.py</code>: simplex, sensitivity, dual, branch and bound.</li>
<li><code>solver/model.py</code>: workshop data, model builder, the simple rule-based plans and the what-if helpers.</li>
<li><code>analysis.py</code>: computes every number and chart in this report.</li>
<li><code>tests/</code>: the checks listed in 6.4.</li>
<li><code>notebook/</code>: a Colab notebook that runs the whole study step by step.</li>
<li><code>Sensitivity-Dashboard.html</code>: the interactive dashboard.</li>
</ul>
<p>The solver records every tableau, so the method can be followed step by step. For the base model it takes {B["pivots"]} pivots: 2 in Phase I, where Table and Desk enter to meet the contracts, and 5 in Phase II.</p>
{pivot_summary}
<p>Appendix A has all {sum(1 for s in R["steps"] if s["rows"])} tableaus, with the pivot element highlighted, the ratio test and the row operations. As an example, in the first Phase I pivot {first_pivot_text}</p>
<div class="fig">{dash_img}<p class="figcap">Figure 1. The dashboard. The inputs are on the left. The right side shows the profit, the whole-unit plan, the bottleneck resource, a short explanation of the result in words, the plan with reduced costs and ranges, the constraints with shadow prices, the parameter sweeps and a comparison with simple rules.</p></div>

<h2>8. Optimal solution</h2>
{plan_tbl}
{use_tbl}
<p>The workshop should make <b>{u(x["Chair"]["value"])} chairs, {u(x["Table"]["value"])} tables, {u(x["Bookshelf"]["value"])} bookshelves and {u(x["Desk"]["value"])} desks</b>, for a maximum weekly profit of <b>Z* = {B["z"]["exact"]} = AED {m2(z)}</b>. Since part of a chair cannot be sold, we also found the whole-unit plan by branch and bound: <b>{", ".join(f'{u(INT["x"][p]["value"])} {p.lower()}s' for p in P)}</b>, with a profit of <b>AED {m2(INT["z"]["value"])}</b>. This is only {m2(z - INT["z"]["value"])} below the LP bound, and {INT["nodes"]} LP relaxations were solved to prove that it is optimal.</p>

<p>Solver run times, measured on a Windows laptop:</p>
<ul>
<li>Python with exact fractions: {PERF["python_lp_ms"]} ms for one full solve including the sensitivity analysis, and {PERF["python_bb_ms"]:.0f} ms for branch and bound.</li>
<li>Dashboard (JavaScript): {PERF["js_lp_ms"]} ms per solve and {PERF["js_bb_ms"]} ms for branch and bound. Each sweep chart has 81 points and is recalculated in a few milliseconds, so the dashboard updates while a slider is being moved.</li>
</ul>

<h2>9. Interpretation of the solution</h2>
<h3>9.1 Products: reduced costs and ranges</h3>
{var_tbl}
<h3>9.2 Constraints: shadow prices and ranges</h3>
{con_tbl}
<h3>9.3 What the results mean for the workshop</h3>
<p><b>Carpentry is the bottleneck.</b> Its shadow price is AED {m2(carp["shadow_price"]["value"])} per hour. This is on top of the 30 AED per hour that is already counted in the unit profits, so it is worth paying up to 30 + {m2(carp["shadow_price"]["value"])} = {m2(30 + carp["shadow_price"]["value"])} AED per hour for overtime carpentry. This value holds between {m2(carp["lower"]["value"])} and {m2(carp["upper"]["value"])} hours.</p>
<p>Finishing time and wood are also binding, but one extra unit of each is worth less: AED {m2(C["Finishing hours"]["shadow_price"]["value"])} per finishing hour and AED {m2(C["Wood (board-ft)"]["shadow_price"]["value"])} per board-foot of wood. The wood value only holds up to {m2(C["Wood (board-ft)"]["upper"]["value"])} board-feet; above that, wood is no longer scarce.</p>
<p>Machine time has {u(C["Machine hours"]["slack"]["value"])} spare hours, so its shadow price is zero. Buying more machine time would not add anything, and the workshop could lose up to {u(C["Machine hours"]["slack"]["value"])} hours without any effect on the plan. None of the market limits are binding either, so the workshop is limited by its own capacity and not by demand, and more marketing would not increase profit.</p>
<p>The desk is an interesting case. It has the highest unit profit (AED {u(B["unit_profit"]["Desk"]["value"])}) but is only made to meet the contract, because it earns the least per carpentry hour: {", ".join(f"{p} {per_carp[p]:.2f}" for p in P)} AED per hour. Its unit profit would have to rise above AED {m2(desk["upper"]["value"])} (a selling price above AED {m2(s_dp["break_even_price"]["value"])}) before it pays to make more desks.</p>
<p>The school contract also has a cost. Its shadow price is {m2(C["Contract Desk"]["shadow_price"]["value"])}, which means every desk the contract requires lowers profit by AED {m2(-C["Contract Desk"]["shadow_price"]["value"])}. The 5-desk contract therefore costs {m2(-5 * C["Contract Desk"]["shadow_price"]["value"])} AED a week, which is useful to know when deciding whether to renew it or what to charge for extra desks. The table contract (≥ {d["min_demand"]["Table"]}) is not binding, because the optimal plan already makes {u(x["Table"]["value"])} tables.</p>
<p>The optimal solution is non-degenerate (all basic variables are positive), so the shadow prices are unique.</p>
<h3>9.4 The dual problem</h3>
<p>The dual has one variable for each constraint and one constraint for each product: minimise Σ b<sub>i</sub> y<sub>i</sub> subject to Σ<sub>i</sub> a<sub>ij</sub> y<sub>i</sub> ≥ p<sub>j</sub>, with y<sub>i</sub> ≥ 0 for the ≤ rows and y<sub>i</sub> ≤ 0 for the two ≥ contract rows. In economic terms, y<sub>i</sub> is the value of one unit of resource i, and each dual constraint says that the resources used by a product must be worth at least the profit it makes.</p>
<p>We solved the dual separately with the same simplex code. Its optimum is <b>{D_["dual_z"]["exact"]} = AED {m2(D_["dual_z"]["value"])}</b>, the same as the primal optimum (strong duality), and the dual solution is exactly the set of shadow prices in 9.2. Complementary slackness holds in every row: either the dual value or the slack is zero. All the dual constraints are tight because all four products are in the basis.</p>
{cs_tbl}
{dc_tbl}

<h2>10. What-if and sensitivity analysis</h2>
<p>For each scenario we change one input from the base data and solve the full model again.</p>
{sc_tbl}
<h3>10.1 "What happens if labour availability increases by 10%?"</h3>
<p>Increasing carpentry from 280 to 308 hours raises profit by <b>AED {m2(s1["dz"]["value"])}</b> to {m2(s1["z"]["value"])}. Using the shadow price we would predict 28 × {m2(carp["shadow_price"]["value"])} = {m2(s1["shadow_prediction"]["value"])}. The actual gain is a little smaller because 308 h is above the upper end of the valid range ({m2(carp["upper"]["value"])} h). At that point the basis changes: wood is no longer binding and the market limit for tables becomes binding (tables reach 40). Figure 2 plots profit against carpentry hours. The curve is piecewise linear and concave, and its slope (the shadow price of carpentry) drops each time another constraint becomes binding. The exact pieces, from the right-hand-side ranges, are: {seg_text(R["segments"]["carpentry"], "h")}.</p>
<p>Since the workshop has two kinds of labour, carpentry and finishing, we looked at three versions of this question:</p>
<ul>
<li>Finishing only (200 → 220 h): profit goes up by only AED {m2(s_fin["dz"]["value"])}. Finishing is worth 8.91 per hour only up to {m2(C["Finishing hours"]["upper"]["value"])} h; after that, carpentry and wood are the limit.</li>
<li>Carpentry only: +AED {m2(s1["dz"]["value"])}, as above.</li>
<li>Both: +AED {m2(s_all["dz"]["value"])}, to {m2(s_all["z"]["value"])} ({m2(s_all["integer_z"]["value"])} in whole units). Chairs go up to their market limit of 100, carpentry and wood are binding, and finishing now has spare hours.</li>
</ul>
<p>So extra hours only help where the bottleneck is. Hiring more finishers on their own would add very little.</p>
<div class="fig">{svg("carpentry_sweep.svg")}<p class="figcap">Figure 2. Optimal profit as carpentry hours change. The shaded part is the range where the shadow price of 37.83 AED/h holds. Each kink is a change of optimal basis.</p></div>
<h3>10.2 "What happens if the profit of Product A decreases?"</h3>
<p>We take Product A to be the chair. Its unit-profit range is {rng(V["Chair"]["lower"], V["Chair"]["upper"])}. A 10 AED drop in the chair price (unit profit 74 → 64) goes outside this range, so the product mix changes: chairs drop to {u(s_ch["x"]["Chair"]["value"])}, tables go up to {u(s_ch["x"]["Table"]["value"])}, and profit falls by AED {m2(-s_ch["dz"]["value"])}. Figure 3 shows what happens as the chair price is varied in steps of 1 AED. {chair_sweep_text}</p>
<div class="fig">{svg("chair_price_mix.svg")}<p class="figcap">Figure 3. Optimal quantity of each product as the chair price changes. The narrow range for the chair's unit profit (72.23 to 76.00) is the steep part in the middle.</p></div>
<h3>10.3 Resource cost, demand and contract changes</h3>
<ul>
<li>Wood cost +25% (6 → 7.5 AED per board-foot) lowers every unit profit, and bookshelves the most since they use 22 bd-ft each. Profit falls by AED {m2(-s_wood["dz"]["value"])}, and chairs go up to their market limit of {u(s_wood["x"]["Chair"]["value"])}.</li>
<li>Table demand cut to 25. The optimal plan makes {u(x["Table"]["value"])} tables, so this new limit is binding. Profit only drops by {m2(-s_tab["dz"]["value"])} AED because the capacity that is freed is used for other products.</li>
<li>Desk contract removed: profit rises by {m2(s_nod["dz"]["value"])} = 5 × {m2(-C["Contract Desk"]["shadow_price"]["value"])}, as the shadow price predicts. Desk contract raised to 15: profit falls by {m2(-s_d15["dz"]["value"])} = 10 × {m2(-C["Contract Desk"]["shadow_price"]["value"])}, and the basis does not change because 15 is inside the range 0 to {m2(C["Contract Desk"]["upper"]["value"])}. Figure 4 shows the whole curve. The cost of each extra contract desk goes up in steps: {seg_text(R["segments"]["desk_contract"], "desks", neg=True)}.</li>
<li>Machine hours 150 → 120: the plan and the profit do not change, as expected from the 47.5 h of slack.</li>
<li>Desk price {d["price"]["Desk"]} → {m2(s_dp["break_even_price"]["value"] + 5)} (just above the break-even price of {m2(s_dp["break_even_price"]["value"])} that we calculated): desks enter the plan ({u(s_dp["x"]["Desk"]["value"])} units), as the objective coefficient range predicts.</li>
</ul>
<div class="fig">{svg("desk_contract.svg")}<p class="figcap">Figure 4. Optimal profit against the number of desks the contract requires.</p></div>

<h2>11. Limitations</h2>
<ul>
<li>Linearity: we assume that unit profits and the resource use per unit are constant. In practice wood bought in bulk is cheaper and overtime is paid at a higher rate, which would need a non-linear or piecewise-linear model.</li>
<li>Fractional plans: the LP allows answers like 50.43 chairs. Branch and bound gives a whole-number plan, but integer programs do not have shadow prices in the same way, so our sensitivity results apply to the LP only.</li>
<li>Certainty: prices, times and demand are taken as fixed. The ranges show how far each value can move before the plan changes, but not how likely such a change is. A stochastic or robust model would be needed for that.</li>
<li>One change at a time: each range assumes that everything else stays the same (we did not apply the 100% rule). For several changes at once the model has to be solved again, which the dashboard does.</li>
<li>Single period: we do not model inventory, set-up times or carry-over from one week to the next.</li>
<li>Data: the numbers were chosen to demonstrate the method. A real plan would need measured times and costs.</li>
</ul>

<h2>12. Comparison with non-optimal and alternative solutions</h2>
<p>Each rule below first meets the contract minimums and then makes as many whole units as fit, one product at a time in the rule's order.</p>
{cmp_tbl}
<div class="fig">{svg("plan_comparison.svg")}<p class="figcap">Figure 5. Weekly profit of each plan. The highlighted bar is the best whole-unit plan.</p></div>
<ul>
<li>"Make the product with the highest unit profit first" fills carpentry with desks (6 h each) and earns AED {m2(g_unit["profit"]["value"])}, which is <b>{g_unit["gap_vs_integer_pct"]:.2f}%</b> below the optimum, or about AED {m2(INT["z"]["value"] - g_unit["profit"]["value"])} a week. Unit profit is not the right thing to rank by when a resource is scarce; profit per unit of the bottleneck resource matters more, and when three resources are binding at the same time only the LP balances them properly.</li>
<li>"Highest margin first" ({g_marg["gap_vs_integer_pct"]:.2f}% below) and "the same share of every demand limit" ({share["gap_vs_integer_pct"]:.2f}% below) do better, but are still not optimal.</li>
<li>Rounding the LP solution down gives a feasible plan but loses {rd["gap_vs_integer_pct"]:.2f}% (AED {m2(INT["z"]["value"] - rd["profit"]["value"])}), because it leaves some resources unused. Branch and bound finds a different mix (56 chairs instead of 50, 30 tables instead of 31) that uses the capacity better.</li>
</ul>

<h2>13. Conclusion</h2>
<p>The LP gives the optimal plan, and the sensitivity analysis shows how stable that plan is and which changes are worth making. Carpentry is the resource worth adding, at up to about 67.83 AED per overtime hour, while more machine time or more marketing would add nothing. The desk contract costs 16.52 AED per desk. The plan is most sensitive to the chair price (the chair's unit profit can only move between 72.23 and 76.00 before the plan changes), so that is the price to watch most closely. The ranges only hold for one change at a time, so the dashboard, which solves the model again after every change, is useful for looking at several changes together.</p>

<h2 class="pb">Appendix A. All simplex tableaus for the base model</h2>
<p>The columns are the decision variables, the slacks s<sub>1</sub>–s<sub>8</sub>, the surpluses e<sub>9</sub>, e<sub>10</sub> and the artificials a<sub>9</sub>, a<sub>10</sub> (Phase I only). The bottom row is z<sub>j</sub> − c<sub>j</sub>, and its last entry is the objective value (in Phase I this is −(a<sub>9</sub> + a<sub>10</sub>)). The pivot element is highlighted. The artificial columns are dropped in Phase II.</p>
{all_tableaus}

<h2>Appendix B. Branch and bound</h2>
<p>{INT["nodes"]} nodes were solved: {sum(1 for n in INT["tree"] if "incumbent" in n["action"])} gave a new best whole-number plan, {sum(1 for n in INT["tree"] if "bound" in n["action"])} were pruned because their LP bound could not beat the best plan found so far, and {sum(1 for n in INT["tree"] if "infeasible" in n["action"])} were infeasible. The first branch is on {INT["tree"][0]["action"].replace("branch on ", "")}. The final plan, {", ".join(u(INT["x"][p]["value"]) for p in P)}, is the same as the one found by SciPy's MILP solver in the notebook.</p>

<h2>Appendix C. Files and how to run them</h2>
{table(["File", "What it is"], cls="files", rows=[
    ["Sensitivity-Dashboard.html", "The dashboard. Open it in any browser; it works offline."],
    ["notebook/Production_Planning_Sensitivity.ipynb", "The full study, run top to bottom in Google Colab, including the SciPy check."],
    ["solver/lp.py, solver/model.py", "Simplex, sensitivity, dual and branch and bound; the workshop model."],
    ["analysis.py, build_report.py", "Compute all the numbers and charts in this report, and build the report."],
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
