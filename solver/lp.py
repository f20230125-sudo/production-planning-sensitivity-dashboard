"""
Two-phase simplex method with exact arithmetic, written from scratch.

Every number is a fractions.Fraction, so tableaus show exact values such as 5/2
instead of 2.4999999. Nothing here calls an optimisation library.

What this module gives you
    LP                 a linear program  (max or min, rows with <=, >= or =, x >= 0)
    solve(lp)          two-phase simplex; returns a Result with the plan, the
                       objective, every tableau and pivot (if log=True) and the
                       sensitivity report (shadow prices, reduced costs, ranges)
    dual_of(lp)        builds the dual LP and says how to map its answer back
    branch_and_bound   whole-number version of the same model

Conventions
    The objective row stores z_j - c_j for a maximisation (a minimisation is
    solved as max of -c). The tableau is optimal when no entry is negative.
    Entering column: most negative z_j - c_j (Dantzig). Leaving row: minimum
    ratio, ties broken by the smallest basic-variable index. Right after a
    degenerate pivot (step length 0) the entering rule switches to Bland's
    smallest-index rule until a pivot makes progress, so the method cannot cycle.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction as F
from typing import Optional

LE, GE, EQ = "<=", ">=", "="


def fr(v) -> F:
    """Exact Fraction from int, str, Fraction or float (floats via their decimal text)."""
    if isinstance(v, F):
        return v
    if isinstance(v, float):
        return F(repr(v))
    return F(v)


def fmt(v: F) -> str:
    """Short exact text for a Fraction: 3, -1/2, 25/3."""
    v = fr(v)
    return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"


@dataclass
class LP:
    c: list
    A: list
    senses: list
    b: list
    maximize: bool = True
    var_names: Optional[list] = None
    con_names: Optional[list] = None

    def __post_init__(self):
        self.c = [fr(v) for v in self.c]
        self.A = [[fr(v) for v in row] for row in self.A]
        self.b = [fr(v) for v in self.b]
        m, n = len(self.A), len(self.c)
        if len(self.b) != m or len(self.senses) != m:
            raise ValueError("A, b and senses must have the same number of rows")
        for row in self.A:
            if len(row) != n:
                raise ValueError("every row of A needs one entry per variable")
        for s in self.senses:
            if s not in (LE, GE, EQ):
                raise ValueError(f"unknown constraint sense {s!r}")
        self.var_names = list(self.var_names or [f"x{j+1}" for j in range(n)])
        self.con_names = list(self.con_names or [f"c{i+1}" for i in range(m)])

    @property
    def m(self):
        return len(self.A)

    @property
    def n(self):
        return len(self.c)

    def with_rows(self, rows):
        """Copy of this LP with extra rows (list of (coeffs, sense, rhs, name))."""
        A = [r[:] for r in self.A] + [list(r[0]) for r in rows]
        return LP(self.c[:], A, self.senses[:] + [r[1] for r in rows],
                  self.b[:] + [r[2] for r in rows], self.maximize, self.var_names[:],
                  self.con_names[:] + [r[3] for r in rows])

    def objective_value(self, x):
        return sum((cj * fr(xj) for cj, xj in zip(self.c, x)), F(0))

    def is_feasible(self, x, tol=F(0)):
        x = [fr(v) for v in x]
        if any(v < -tol for v in x):
            return False
        for row, s, bi in zip(self.A, self.senses, self.b):
            lhs = sum((a * v for a, v in zip(row, x)), F(0))
            if s == LE and lhs > bi + tol:
                return False
            if s == GE and lhs < bi - tol:
                return False
            if s == EQ and abs(lhs - bi) > tol:
                return False
        return True


@dataclass
class Step:
    """One pivot: the tableau before it, the choice made and the row operations."""
    phase: int
    iteration: int
    columns: list
    basis: list            # names of basic variables, one per row
    rows: list             # constraint rows (coefficients + RHS)
    zrow: list             # objective row (z_j - c_j ... + value)
    entering: Optional[str] = None
    leaving: Optional[str] = None
    pivot_row: Optional[int] = None
    pivot_col: Optional[int] = None
    pivot_value: Optional[F] = None
    ratios: list = field(default_factory=list)   # (row, ratio or None)
    rule: str = ""
    operations: list = field(default_factory=list)
    note: str = ""


@dataclass
class Result:
    status: str                    # optimal | infeasible | unbounded
    x: Optional[list] = None       # decision variable values (exact)
    z: Optional[F] = None          # objective value in the LP's own sense
    basis: Optional[list] = None   # final basic variable names
    steps: list = field(default_factory=list)
    sensitivity: Optional[dict] = None
    message: str = ""
    pivots: int = 0

    def plan(self, lp):
        return dict(zip(lp.var_names, self.x)) if self.x else None


# --------------------------------------------------------------------------- #
#  Standard form
# --------------------------------------------------------------------------- #
class _Std:
    """Equality standard form with slack, surplus and artificial columns."""

    def __init__(self, lp: LP):
        self.lp = lp
        m, n = lp.m, lp.n
        self.sign = []            # +1, or -1 when a row was multiplied by -1 (b < 0)
        rows, senses, b = [], [], []
        for i in range(m):
            a, s, bi = lp.A[i][:], lp.senses[i], lp.b[i]
            if bi < 0:
                a, bi = [-v for v in a], -bi
                s = {LE: GE, GE: LE, EQ: EQ}[s]
                self.sign.append(-1)
            else:
                self.sign.append(1)
            rows.append(a)
            senses.append(s)
            b.append(bi)
        self.senses = senses
        self.b = b
        self.names = lp.var_names[:]
        self.kind = ["x"] * n
        self.row_of_col = [None] * n         # for slack/surplus/artificial: its row
        extra = []                            # (row, value, name, kind)
        basis = [None] * m
        for i, s in enumerate(senses):
            if s == LE:
                extra.append((i, F(1), f"s{i+1}", "slack"))
            elif s == GE:
                extra.append((i, F(-1), f"e{i+1}", "surplus"))
        for i, s in enumerate(senses):
            if s in (GE, EQ):
                extra.append((i, F(1), f"a{i+1}", "art"))
        for (i, val, name, kind) in extra:
            self.names.append(name)
            self.kind.append(kind)
            self.row_of_col.append(i)
        N = len(self.names)
        self.T = []
        for i in range(m):
            row = rows[i] + [F(0)] * (N - n) + [b[i]]
            self.T.append(row)
        for k, (i, val, name, kind) in enumerate(extra):
            col = n + k
            self.T[i][col] = val
            if kind in ("slack", "art"):
                basis[i] = col
        self.basis = basis
        # the original (row-sign-corrected) standard-form matrix, kept for sensitivity
        self.A0 = [r[:-1] for r in self.T]
        self.b0 = b[:]


def _zrow(T, basis, cost):
    N = len(cost)
    z = []
    for j in range(N):
        z.append(sum((cost[basis[i]] * T[i][j] for i in range(len(T))), F(0)) - cost[j])
    z.append(sum((cost[basis[i]] * T[i][-1] for i in range(len(T))), F(0)))
    return z


def _pivot(T, z, r, k, names, ops):
    p = T[r][k]
    if p != 1:
        T[r] = [v / p for v in T[r]]
        ops.append(f"R{r+1} <- R{r+1} / {fmt(p)}")
    for i in range(len(T)):
        if i == r:
            continue
        f = T[i][k]
        if f != 0:
            T[i] = [a - f * bv for a, bv in zip(T[i], T[r])]
            ops.append(_op_text(f"R{i+1}", f, r))
    f = z[k]
    if f != 0:
        z[:] = [a - f * bv for a, bv in zip(z, T[r])]
        ops.append(_op_text("Z", f, r))


def _op_text(target, f, r):
    if f > 0:
        return f"{target} <- {target} - {fmt(f)}*R{r+1}"
    return f"{target} <- {target} + {fmt(-f)}*R{r+1}"


def _snapshot(phase, it, std, cols, T, z, basis):
    return Step(phase=phase, iteration=it, columns=[std.names[j] for j in cols] + ["RHS"],
                basis=[std.names[j] for j in basis],
                rows=[[T[i][j] for j in cols] + [T[i][-1]] for i in range(len(T))],
                zrow=[z[j] for j in cols] + [z[-1]])


def _run_phase(phase, std, T, z, basis, cols, log, steps, max_iter):
    """Simplex iterations on columns `cols`. Returns ('optimal'|'unbounded', col, pivots)."""
    degenerate_last = False
    pivots = 0
    for it in range(max_iter):
        in_basis = set(basis)
        cand = [j for j in cols if j not in in_basis and z[j] < 0]
        snap = _snapshot(phase, it, std, cols, T, z, basis) if log else None
        if not cand:
            if log:
                snap.note = "optimal: no negative entry in the objective row"
                steps.append(snap)
            return "optimal", None, pivots
        if degenerate_last:
            k = min(cand)
            rule = "Bland (previous pivot was degenerate): smallest-index column with z_j - c_j < 0"
        else:
            k = min(cand, key=lambda j: (z[j], j))
            rule = "Dantzig: most negative z_j - c_j"
        ratios = []
        best = None
        for i in range(len(T)):
            if T[i][k] > 0:
                q = T[i][-1] / T[i][k]
                ratios.append((i, q))
                key = (q, basis[i])
                if best is None or key < best[0]:
                    best = (key, i)
            else:
                ratios.append((i, None))
        if best is None:
            if log:
                snap.entering = std.names[k]
                snap.pivot_col = cols.index(k)
                snap.rule = rule
                snap.ratios = ratios
                snap.note = (f"unbounded: {std.names[k]} can grow without limit "
                             f"(no positive entry in its column)")
                steps.append(snap)
            return "unbounded", k, pivots
        r = best[1]
        degenerate_last = T[r][-1] == 0
        if log:
            snap.entering = std.names[k]
            snap.leaving = std.names[basis[r]]
            snap.pivot_row, snap.pivot_col = r, cols.index(k)
            snap.pivot_value = T[r][k]
            snap.ratios = ratios
            snap.rule = rule
            if degenerate_last:
                snap.note = "degenerate pivot (minimum ratio is 0): objective does not change"
        ops = []
        _pivot(T, z, r, k, std.names, ops)
        basis[r] = k
        pivots += 1
        if log:
            snap.operations = ops
            steps.append(snap)
    raise RuntimeError("iteration limit reached")


def solve(lp: LP, log: bool = False, sensitivity: bool = True, max_iter: int = 500) -> Result:
    std = _Std(lp)
    m, n = lp.m, lp.n
    T = [row[:] for row in std.T]
    basis = std.basis[:]
    N = len(std.names)
    art = [j for j in range(N) if std.kind[j] == "art"]
    steps = []
    pivots = 0
    removed_rows = []

    # ------------------------------ Phase I ------------------------------ #
    if art:
        cost1 = [F(-1) if std.kind[j] == "art" else F(0) for j in range(N)]
        z = _zrow(T, basis, cost1)
        cols = list(range(N))
        status, _, p = _run_phase(1, std, T, z, basis, cols, log, steps, max_iter)
        pivots += p
        # Phase I cannot be unbounded (sum of artificials >= 0)
        if z[-1] < 0:
            return Result("infeasible", steps=steps, pivots=pivots,
                          message=f"Phase I ended with sum of artificials = {fmt(-z[-1])} > 0, "
                                  "so no plan satisfies every constraint")
        # drive any artificial left in the basis (at value 0) out of it
        i = 0
        while i < len(T):
            if std.kind[basis[i]] == "art":
                k = next((j for j in range(N) if std.kind[j] != "art" and T[i][j] != 0), None)
                if k is None:
                    removed_rows.append(std.row_of_col[basis[i]])
                    if log:
                        steps.append(Step(1, -1, [], [], [], [], note=(
                            f"row {i+1} is redundant (a copy of other rows); removed")))
                    del T[i]
                    del basis[i]
                    continue
                ops = []
                _pivot(T, z, i, k, std.names, ops)
                if log:
                    steps.append(Step(1, -1, [], [], [], [], entering=std.names[k],
                                      leaving=std.names[basis[i]], operations=ops,
                                      note="artificial variable at 0 pivoted out of the basis"))
                basis[i] = k
                pivots += 1
            i += 1

    # ------------------------------ Phase II ----------------------------- #
    cmax = lp.c if lp.maximize else [-v for v in lp.c]
    cost2 = list(cmax) + [F(0)] * (N - n)
    cols = [j for j in range(N) if std.kind[j] != "art"]
    z = _zrow(T, basis, cost2)
    status, k, p = _run_phase(2, std, T, z, basis, cols, log, steps, max_iter)
    pivots += p
    if status == "unbounded":
        return Result("unbounded", steps=steps, pivots=pivots,
                      message=f"the objective can improve without limit along {std.names[k]}")

    x = [F(0)] * n
    for i, j in enumerate(basis):
        if j < n:
            x[j] = T[i][-1]
    zval = z[-1] if lp.maximize else -z[-1]
    res = Result("optimal", x=x, z=zval, basis=[std.names[j] for j in basis],
                 steps=steps, pivots=pivots)
    if sensitivity:
        if removed_rows:
            res.sensitivity = None
            res.message = "sensitivity skipped: the model has redundant equality rows"
        else:
            res.sensitivity = _sensitivity(lp, std, basis, cost2, x)
    return res


# --------------------------------------------------------------------------- #
#  Sensitivity analysis from the optimal basis
# --------------------------------------------------------------------------- #
def _inverse(M):
    """Exact Gauss-Jordan inverse of a square Fraction matrix."""
    k = len(M)
    A = [row[:] + [F(int(i == j)) for j in range(k)] for i, row in enumerate(M)]
    for col in range(k):
        piv = next((r for r in range(col, k) if A[r][col] != 0), None)
        if piv is None:
            raise ValueError("singular basis")
        A[col], A[piv] = A[piv], A[col]
        p = A[col][col]
        A[col] = [v / p for v in A[col]]
        for r in range(k):
            if r != col and A[r][col] != 0:
                f = A[r][col]
                A[r] = [a - f * b for a, b in zip(A[r], A[col])]
    return [row[k:] for row in A]


def _sensitivity(lp, std, basis, cost, x):
    m, n = lp.m, lp.n
    cols = [j for j in range(len(std.names)) if std.kind[j] != "art"]
    A0 = std.A0
    B = [[A0[i][j] for j in basis] for i in range(m)]
    Binv = _inverse(B)
    cB = [cost[j] for j in basis]
    y = [sum((cB[r] * Binv[r][i] for r in range(m)), F(0)) for i in range(m)]
    xB = [sum((Binv[r][i] * std.b0[i] for i in range(m)), F(0)) for r in range(m)]
    in_basis = {j: r for r, j in enumerate(basis)}
    sense_sign = 1 if lp.maximize else -1

    def col(j):
        return [A0[i][j] for i in range(m)]

    def alpha(j):
        a = col(j)
        return [sum((Binv[r][i] * a[i] for i in range(m)), F(0)) for r in range(m)]

    nonbasic = [j for j in cols if j not in in_basis]
    d = {j: cost[j] - sum((y[i] * A0[i][j] for i in range(m)), F(0)) for j in cols}
    alphas = {j: alpha(j) for j in nonbasic}

    variables = []
    for j in range(n):
        if j in in_basis:
            r = in_basis[j]
            lo, hi = None, None        # allowed change of c_j in the max form
            for k in nonbasic:
                a = alphas[k][r]
                if a > 0:
                    v = d[k] / a
                    lo = v if lo is None or v > lo else lo
                elif a < 0:
                    v = d[k] / a
                    hi = v if hi is None or v < hi else hi
            dec, inc = (None if lo is None else -lo), hi
        else:
            dec, inc = None, -d[j]
        if not lp.maximize:            # c_orig = -c_max: swap and keep magnitudes
            dec, inc = inc, dec
        rc = sense_sign * d[j]
        variables.append({
            "name": lp.var_names[j], "value": x[j], "basic": j in in_basis,
            "objective_coef": lp.c[j], "reduced_cost": rc,
            "allow_increase": inc, "allow_decrease": dec,
            "lower": None if dec is None else lp.c[j] - dec,
            "upper": None if inc is None else lp.c[j] + inc,
        })

    constraints = []
    for i in range(m):
        lhs = sum((lp.A[i][j] * x[j] for j in range(n)), F(0))
        colB = [Binv[r][i] for r in range(m)]
        lo, hi = None, None            # allowed change of the (sign-corrected) rhs
        for r in range(m):
            if colB[r] > 0:
                v = -xB[r] / colB[r]
                lo = v if lo is None or v > lo else lo
            elif colB[r] < 0:
                v = -xB[r] / colB[r]
                hi = v if hi is None or v < hi else hi
        dec, inc = (None if lo is None else -lo), hi
        if std.sign[i] == -1:
            dec, inc = inc, dec
        shadow = sense_sign * std.sign[i] * y[i]
        s = lp.senses[i]
        slack = lp.b[i] - lhs if s == LE else (lhs - lp.b[i] if s == GE else F(0))
        constraints.append({
            "name": lp.con_names[i], "sense": s, "rhs": lp.b[i], "lhs": lhs,
            "slack": slack, "binding": slack == 0, "shadow_price": shadow,
            "allow_increase": inc, "allow_decrease": dec,
            "lower": None if dec is None else lp.b[i] - dec,
            "upper": None if inc is None else lp.b[i] + inc,
        })
    degenerate = any(v == 0 for v in xB)
    return {"variables": variables, "constraints": constraints,
            "degenerate": degenerate, "B_inverse": Binv,
            "basis": [std.names[j] for j in basis]}


# --------------------------------------------------------------------------- #
#  Duality
# --------------------------------------------------------------------------- #
def dual_of(lp: LP):
    """
    Dual of   max c.x  s.t. rows (<=, >=, =), x >= 0
       is     min b.y  s.t. A^T y >= c,  y_i >= 0 (<= row), y_i <= 0 (>= row), y_i free (= row).
    (For a min primal the roles swap.) The solver needs non-negative variables, so
    y_i <= 0 is written y_i = -u_i and a free y_i = p_i - q_i.
    Returns (dual LP, recover) where recover(dual_x) gives y in the primal's row order.
    """
    m, n = lp.m, lp.n
    cols, names, maps = [], [], []
    for i in range(m):
        s = lp.senses[i]
        cname = lp.con_names[i]
        own = (s == LE) if lp.maximize else (s == GE)
        if s == EQ:
            maps.append((i, 1, len(cols))); cols.append(i); names.append(f"y_{cname}+")
            maps.append((i, -1, len(cols))); cols.append(i); names.append(f"y_{cname}-")
        elif own:
            maps.append((i, 1, len(cols))); cols.append(i); names.append(f"y_{cname}")
        else:
            maps.append((i, -1, len(cols))); cols.append(i); names.append(f"u_{cname}")
    signs = [sg for (_, sg, _) in maps]
    A = []
    for j in range(n):
        A.append([signs[k] * lp.A[cols[k]][j] for k in range(len(cols))])
    c = [signs[k] * lp.b[cols[k]] for k in range(len(cols))]
    sense = GE if lp.maximize else LE
    dual = LP(c, A, [sense] * n, lp.c[:], maximize=not lp.maximize, var_names=names,
              con_names=[f"dual_{v}" for v in lp.var_names])

    def recover(dx):
        y = [F(0)] * m
        for (i, sg, k) in maps:
            y[i] += sg * dx[k]
        return y
    return dual, recover


# --------------------------------------------------------------------------- #
#  Branch and bound for whole-number plans
# --------------------------------------------------------------------------- #
def branch_and_bound(lp: LP, int_vars=None, max_nodes: int = 2000):
    """Depth-first branch and bound; every LP relaxation is solved with solve()."""
    int_vars = list(range(lp.n)) if int_vars is None else list(int_vars)
    better = (lambda a, b: a > b) if lp.maximize else (lambda a, b: a < b)
    best_x, best_z = None, None
    nodes = []
    stack = [(0, None, [], "root")]
    next_id = 1
    while stack:
        nid, parent, extra, label = stack.pop()
        if len(nodes) >= max_nodes:
            raise RuntimeError("node limit reached")
        sub = lp.with_rows(extra) if extra else lp
        r = solve(sub, sensitivity=False)
        node = {"id": nid, "parent": parent, "branch": label, "status": r.status,
                "z": r.z, "x": r.x, "action": ""}
        nodes.append(node)
        if r.status != "optimal":
            node["action"] = "pruned: infeasible" if r.status == "infeasible" else "unbounded"
            continue
        if best_z is not None and not better(r.z, best_z):
            node["action"] = "pruned: bound no better than incumbent"
            continue
        frac_vars = [(abs((r.x[j] - r.x[j].numerator // r.x[j].denominator) - F(1, 2)), j)
                     for j in int_vars if r.x[j].denominator != 1]
        if not frac_vars:
            best_x, best_z = r.x, r.z
            node["action"] = "new incumbent (all whole numbers)"
            continue
        _, j = min(frac_vars)
        v = r.x[j]
        fl = v.numerator // v.denominator
        e = [F(0)] * lp.n
        e[j] = F(1)
        name = lp.var_names[j]
        node["action"] = f"branch on {name} = {fmt(v)}"
        # push the 'up' branch first so the 'down' branch is explored first
        stack.append((next_id + 1, nid, extra + [(e, GE, F(fl + 1), f"{name}>={fl+1}")],
                      f"{name} >= {fl + 1}"))
        stack.append((next_id, nid, extra + [(e, LE, F(fl), f"{name}<={fl}")],
                      f"{name} <= {fl}"))
        next_id += 2
    status = "optimal" if best_x is not None else "infeasible"
    return {"status": status, "x": best_x, "z": best_z, "nodes": nodes}
