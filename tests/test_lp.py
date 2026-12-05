"""
Checks for solver/lp.py. Plain Python, no libraries:  python tests/test_lp.py

1. Random LPs: the simplex answer must equal the best corner point found by
   brute-force enumeration (exact arithmetic, so equality is exact).
2. Infeasible, unbounded, redundant-row and degenerate (Beale's cycling
   example) cases.
3. Sensitivity: shadow prices and ranges are checked by actually changing the
   data inside the reported range and re-solving.
4. Duality: the dual solved separately gives the same objective, and its
   solution equals the shadow prices when the primal is non-degenerate.
5. Branch and bound equals brute-force integer search on small boxes.
"""
import itertools
import os
import random
import sys
from fractions import Fraction as F

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from solver.lp import LP, solve, dual_of, branch_and_bound, LE, GE, EQ  # noqa: E402

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)


def solve_linear(M, v):
    """Exact solve of a square system; None if singular."""
    k = len(M)
    A = [row[:] + [v[i]] for i, row in enumerate(M)]
    for c in range(k):
        p = next((r for r in range(c, k) if A[r][c] != 0), None)
        if p is None:
            return None
        A[c], A[p] = A[p], A[c]
        pv = A[c][c]
        A[c] = [x / pv for x in A[c]]
        for r in range(k):
            if r != c and A[r][c] != 0:
                f = A[r][c]
                A[r] = [a - f * b for a, b in zip(A[r], A[c])]
    return [A[i][k] for i in range(k)]


def brute_force(lp):
    """Best vertex of {rows, x >= 0}; the caller makes the region bounded."""
    n = lp.n
    rows = [(lp.A[i], lp.b[i]) for i in range(lp.m)]
    rows += [([F(int(j == k)) for j in range(n)], F(0)) for k in range(n)]
    best = None
    for combo in itertools.combinations(range(len(rows)), n):
        x = solve_linear([rows[i][0] for i in combo], [rows[i][1] for i in combo])
        if x is None or not lp.is_feasible(x):
            continue
        z = lp.objective_value(x)
        if best is None or (z > best if lp.maximize else z < best):
            best = z
    return best


def random_lp(rng, n, m, box=12):
    A, b, s = [], [], []
    for _ in range(m):
        A.append([rng.randint(-3, 8) for _ in range(n)])
        s.append(rng.choice([LE, LE, LE, GE, EQ]))
        b.append(rng.randint(-4, 30))
    for j in range(n):          # box keeps the region bounded so brute force is valid
        A.append([int(j == k) for k in range(n)])
        s.append(LE)
        b.append(box)
    c = [rng.randint(-5, 9) for _ in range(n)]
    return LP(c, A, s, b, maximize=rng.random() < 0.6)


def test_random_against_brute_force(count=600):
    rng = random.Random(212)
    feas = 0
    for t in range(count):
        n, m = rng.randint(2, 4), rng.randint(1, 4)
        lp = random_lp(rng, n, m)
        res = solve(lp)
        bf = brute_force(lp)
        if bf is None:
            check(res.status == "infeasible", f"random {t}: expected infeasible, got {res.status}")
            continue
        feas += 1
        check(res.status == "optimal", f"random {t}: expected optimal, got {res.status}")
        if res.status == "optimal":
            check(res.z == bf, f"random {t}: z={res.z} brute={bf}")
            check(lp.is_feasible(res.x), f"random {t}: returned plan is not feasible")
            check(lp.objective_value(res.x) == res.z, f"random {t}: z does not match plan")
    return feas


def test_special_cases():
    # infeasible: x1 + x2 <= 2 and x1 + x2 >= 5
    r = solve(LP([1, 1], [[1, 1], [1, 1]], [LE, GE], [2, 5]))
    check(r.status == "infeasible", "infeasible case")
    # unbounded: max x1 + x2 with x1 - x2 <= 1
    r = solve(LP([1, 1], [[1, -1]], [LE], [1]))
    check(r.status == "unbounded", "unbounded case")
    # redundant equality rows
    r = solve(LP([1, 2], [[1, 1], [2, 2], [1, 0]], [EQ, EQ, LE], [4, 8, 3]))
    check(r.status == "optimal" and r.z == 8, f"redundant rows: {r.status} {r.z}")
    # negative right-hand side: x1 - x2 <= -1 means x2 >= x1 + 1
    r = solve(LP([1, 1], [[1, -1], [1, 1]], [LE, LE], [-1, 5]))
    check(r.status == "optimal" and r.z == 5, f"negative rhs: {r.z}")
    # Beale's example: cycles under the plain Dantzig rule (Bazaraa et al.)
    lp = LP([F(3, 4), -150, F(1, 50), -6],
            [[F(1, 4), -60, F(-1, 25), 9], [F(1, 2), -90, F(-1, 50), 3], [0, 0, 1, 0]],
            [LE, LE, LE], [0, 0, 1])
    r = solve(lp)
    check(r.status == "optimal" and r.z == F(1, 20), f"Beale: {r.status} {r.z}")
    # textbook check (Taha, Reddy Mikks): max 5x1 + 4x2 -> z = 21 at (3, 1.5)
    lp = LP([5, 4], [[6, 4], [1, 2], [-1, 1], [0, 1]], [LE] * 4, [24, 6, 1, 2])
    r = solve(lp)
    check(r.z == 21 and r.x == [3, F(3, 2)], f"Reddy Mikks: {r.z} {r.x}")
    s = r.sensitivity
    check([c["shadow_price"] for c in s["constraints"]] == [F(3, 4), F(1, 2), 0, 0],
          f"Reddy Mikks duals: {[c['shadow_price'] for c in s['constraints']]}")
    # textbook ranges: c1 in [2, 6], c2 in [10/3, 10]; b1 in [20, 36], b2 in [4, 20/3]
    v = s["variables"]
    check((v[0]["lower"], v[0]["upper"]) == (2, 6), f"Reddy Mikks c1 range {v[0]['lower']} {v[0]['upper']}")
    check((v[1]["lower"], v[1]["upper"]) == (F(10, 3), 10), "Reddy Mikks c2 range")
    c = s["constraints"]
    check((c[0]["lower"], c[0]["upper"]) == (20, 36), f"Reddy Mikks b1 range {c[0]['lower']} {c[0]['upper']}")
    check((c[1]["lower"], c[1]["upper"]) == (4, F(20, 3)), f"Reddy Mikks b2 range {c[1]['lower']} {c[1]['upper']}")
    # minimisation with >= rows (diet-style): min 2x1 + 3x2, x1 + x2 >= 4, x1 + 3x2 >= 6
    r = solve(LP([2, 3], [[1, 1], [1, 3]], [GE, GE], [4, 6], maximize=False))
    check(r.z == 9 and r.x == [3, 1], f"min case: {r.z} {r.x}")
    sp = [c["shadow_price"] for c in r.sensitivity["constraints"]]
    check(sp == [F(3, 2), F(1, 2)], f"min case duals {sp}")
    # logging produces tableaus and row operations
    r = solve(LP([5, 4], [[6, 4], [1, 2], [-1, 1], [0, 1]], [LE] * 4, [24, 6, 1, 2]), log=True)
    piv = [s for s in r.steps if s.entering and s.leaving]
    check(len(piv) == 2 and piv[0].entering == "x1" and piv[0].leaving == "s1",
          "log: first pivot should be x1 in, s1 out")


def nondegenerate_unique(res):
    s = res.sensitivity
    if s is None or s["degenerate"]:
        return False
    return all(v["basic"] or v["reduced_cost"] != 0 for v in s["variables"])


def test_sensitivity_by_resolving(count=400):
    rng = random.Random(7)
    checked = 0
    for t in range(count):
        lp = random_lp(rng, rng.randint(2, 4), rng.randint(1, 3))
        res = solve(lp)
        if res.status != "optimal" or not nondegenerate_unique(res):
            continue
        s = res.sensitivity
        checked += 1
        # shadow price: change b_i by a small step inside its range
        for i, con in enumerate(s["constraints"]):
            for direction in (1, -1):
                room = con["allow_increase"] if direction == 1 else con["allow_decrease"]
                step = F(1, 7) if room is None else min(F(1, 7), room / 2)
                if step == 0:
                    continue
                b2 = lp.b[:]
                b2[i] += direction * step
                r2 = solve(LP(lp.c, lp.A, lp.senses, b2, lp.maximize), sensitivity=False)
                check(r2.status == "optimal" and r2.z - res.z == con["shadow_price"] * direction * step,
                      f"sens {t}: shadow price of row {i} wrong ({r2.z - res.z} vs "
                      f"{con['shadow_price'] * direction * step})")
        # objective ranges: inside the range the plan stays the same, outside it changes
        for j, var in enumerate(s["variables"]):
            for direction, room in ((1, var["allow_increase"]), (-1, var["allow_decrease"])):
                if room is None:
                    room_in, room_out = F(5), None
                else:
                    room_in, room_out = room / 2, room + F(1, 3)
                c2 = lp.c[:]
                c2[j] += direction * room_in
                r2 = solve(LP(c2, lp.A, lp.senses, lp.b, lp.maximize), sensitivity=False)
                check(r2.status == "optimal" and r2.x == res.x,
                      f"sens {t}: plan changed inside the range of c{j}")
                if room_out is not None:
                    c2 = lp.c[:]
                    c2[j] += direction * room_out
                    r3 = solve(LP(c2, lp.A, lp.senses, lp.b, lp.maximize), sensitivity=False)
                    old = LP(c2, lp.A, lp.senses, lp.b, lp.maximize).objective_value(res.x)
                    check(r3.status == "optimal" and (r3.z > old if lp.maximize else r3.z < old),
                          f"sens {t}: old plan still optimal outside the range of c{j}")
    return checked


def test_duality(count=300):
    rng = random.Random(99)
    checked = 0
    for t in range(count):
        lp = random_lp(rng, rng.randint(2, 4), rng.randint(1, 3))
        res = solve(lp)
        if res.status != "optimal":
            continue
        dual, recover = dual_of(lp)
        dr = solve(dual, sensitivity=False)
        check(dr.status == "optimal" and dr.z == res.z, f"dual {t}: {dr.status} {dr.z} vs {res.z}")
        y = recover(dr.x)
        # complementary slackness for the dual solution
        for i, con in enumerate(res.sensitivity["constraints"]):
            check(y[i] == 0 or con["slack"] == 0, f"dual {t}: CS violated on row {i}")
        if not res.sensitivity["degenerate"]:
            sp = [c["shadow_price"] for c in res.sensitivity["constraints"]]
            check(y == sp, f"dual {t}: dual solution {y} differs from shadow prices {sp}")
        checked += 1
    return checked


def test_branch_and_bound(count=150):
    rng = random.Random(5)
    checked = 0
    for t in range(count):
        n = rng.randint(2, 3)
        lp = random_lp(rng, n, rng.randint(1, 3), box=6)
        bb = branch_and_bound(lp)
        best = None
        for x in itertools.product(range(7), repeat=n):
            if lp.is_feasible(x):
                z = lp.objective_value(x)
                if best is None or (z > best if lp.maximize else z < best):
                    best = z
        if best is None:
            check(bb["status"] == "infeasible", f"bb {t}: expected infeasible")
        else:
            check(bb["status"] == "optimal" and bb["z"] == best, f"bb {t}: {bb['z']} vs {best}")
            checked += 1
    return checked


if __name__ == "__main__":
    feas = test_random_against_brute_force()
    test_special_cases()
    sens = test_sensitivity_by_resolving()
    dual = test_duality()
    bb = test_branch_and_bound()
    print(f"random LPs: 600 ({feas} feasible) | sensitivity re-solve checks on {sens} LPs | "
          f"duality on {dual} LPs | branch and bound on {bb} LPs")
    if FAILS:
        print(f"{len(FAILS)} FAILURES")
        for f in FAILS[:30]:
            print("  -", f)
        sys.exit(1)
    print("ALL CHECKS PASSED")
