"""Brute-force test of the at-most-k encoding on small cases."""

from itertools import product

from pysat.solvers import Solver

from seating_sat import Formula

for n in range(1, 9):
    for k in range(1, n + 1):
        f = Formula()
        x = [f.new_var() for _ in range(n)]
        f.at_most("test", k, x)
        with Solver(name="glucose3", bootstrap_with=f.clauses) as solver:
            for values in product([False, True], repeat=n):
                fixed = [v if value else -v for v, value in zip(x, values)]
                assert solver.solve(assumptions=fixed) == (sum(values) <= k), (n, k, values)
print("at_most(k, x) accepts exactly the assignments with at most k true literals (n <= 8)")
