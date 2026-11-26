"""Wedding seating as a SAT problem: build the CNF formula, solve it with PySAT."""

import argparse
import time

from pysat.solvers import Solver

TABLES = 10
SEATS = 10
MAX_DIFF = 3


def read_instance(path):
    gender = {}
    apart = []
    together = []
    with open(path) as f:
        for line in f:
            words = line.split("#")[0].split()
            if not words:
                continue
            if words[0] == "guest":
                gender[words[1]] = words[2]
            elif words[0] == "apart":
                apart.append((words[1], words[2]))
            elif words[0] == "together":
                together.append(words[1:])
    return gender, apart, together


class Formula:
    def __init__(self):
        self.clauses = []
        self.nvars = 0
        self.parts = {}

    def new_var(self):
        self.nvars += 1
        return self.nvars

    def add(self, part, *literals):
        self.clauses.append(list(literals))
        self.parts[part] = self.parts.get(part, 0) + 1

    def at_most(self, part, k, x):
        """At most k of the literals x are true (sequential counter, Sinz 2005).

        s[i][j] means: at least j+1 of x[0..i] are true.
        """
        n = len(x)
        if n <= k:
            return
        s = [[self.new_var() for _ in range(k)] for _ in range(n - 1)]
        self.add(part, -x[0], s[0][0])
        for j in range(1, k):
            self.add(part, -s[0][j])
        for i in range(1, n - 1):
            self.add(part, -x[i], s[i][0])
            self.add(part, -s[i - 1][0], s[i][0])
            for j in range(1, k):
                self.add(part, -x[i], -s[i - 1][j - 1], s[i][j])
                self.add(part, -s[i - 1][j], s[i][j])
            self.add(part, -x[i], -s[i - 1][k - 1])
        self.add(part, -x[n - 1], -s[n - 2][k - 1])


def build_formula(gender, apart, together):
    guests = list(gender)
    if len(guests) != TABLES * SEATS:
        raise ValueError(f"expected {TABLES * SEATS} guests, got {len(guests)}")
    tables = range(TABLES)
    f = Formula()

    # x[g][t] is true when guest g sits at table t
    x = {g: [f.new_var() for _ in tables] for g in guests}

    for g in guests:
        f.add("guest at some table", *x[g])
        for t in tables:
            for u in range(t + 1, TABLES):
                f.add("guest at one table only", -x[g][t], -x[g][u])

    for t in tables:
        f.at_most("at most 10 per table", SEATS, [x[g][t] for g in guests])

    for a, b in apart:
        for t in tables:
            f.add("cannot sit together", -x[a][t], -x[b][t])

    for group in together:
        for a, b in zip(group, group[1:]):
            for t in tables:
                f.add("must sit together", -x[a][t], x[b][t])
                f.add("must sit together", x[a][t], -x[b][t])

    # a full table has men + women = SEATS, so |men - women| <= MAX_DIFF
    # is the same as: at most (SEATS + MAX_DIFF) // 2 of each gender
    most = (SEATS + MAX_DIFF) // 2
    men = [g for g in guests if gender[g] == "M"]
    women = [g for g in guests if gender[g] == "F"]
    for t in tables:
        f.at_most("gender balance", most, [x[g][t] for g in men])
        f.at_most("gender balance", most, [x[g][t] for g in women])

    return f, x


def write_dimacs(f, path):
    with open(path, "w") as out:
        out.write(f"p cnf {f.nvars} {len(f.clauses)}\n")
        for clause in f.clauses:
            out.write(" ".join(map(str, clause)) + " 0\n")


def decode(model, x):
    true = {v for v in model if v > 0}
    seating = [[] for _ in range(TABLES)]
    for g, variables in x.items():
        for t, v in enumerate(variables):
            if v in true:
                seating[t].append(g)
    return seating


def check(seating, gender, apart, together):
    """Check the seating against the original rules, without using the formula."""
    table_of = {g: t for t, table in enumerate(seating) for g in table}
    errors = []
    if sorted(g for table in seating for g in table) != sorted(gender):
        errors.append("every guest must sit at exactly one table")
    for t, table in enumerate(seating):
        men = sum(gender[g] == "M" for g in table)
        if len(table) != SEATS:
            errors.append(f"table {t + 1} has {len(table)} guests")
        if abs(men - (len(table) - men)) > MAX_DIFF:
            errors.append(f"table {t + 1} has {men} men and {len(table) - men} women")
    for a, b in apart:
        if table_of.get(a) == table_of.get(b):
            errors.append(f"{a} and {b} sit together")
    for group in together:
        if len({table_of.get(g) for g in group}) != 1:
            errors.append(f"{' '.join(group)} are split")
    return errors


def main():
    parser = argparse.ArgumentParser(description="SAT formula for the seating problem")
    parser.add_argument("instance", nargs="?", default="guests.txt")
    parser.add_argument("--cnf", default="seating.cnf", help="where to write the DIMACS file")
    parser.add_argument("--solver", default="cadical153", help="PySAT solver name")
    args = parser.parse_args()

    gender, apart, together = read_instance(args.instance)
    men = sum(g == "M" for g in gender.values())
    print(f"{args.instance}: {len(gender)} guests ({men} men, {len(gender) - men} women), "
          f"{len(apart)} apart pairs, {len(together)} together groups")

    f, x = build_formula(gender, apart, together)
    write_dimacs(f, args.cnf)
    print(f"\nformula: {f.nvars} variables ({len(x) * TABLES} seat variables + "
          f"{f.nvars - len(x) * TABLES} counter variables), {len(f.clauses)} clauses")
    for part, count in f.parts.items():
        print(f"  {part:<24}{count:>7}")
    print(f"written to {args.cnf}")

    start = time.time()
    with Solver(name=args.solver, bootstrap_with=f.clauses) as solver:
        sat = solver.solve()
        model = solver.get_model() if sat else None
    print(f"\n{args.solver}: {'SATISFIABLE' if sat else 'UNSATISFIABLE'} in {time.time() - start:.3f} s")
    if not sat:
        return

    seating = decode(model, x)
    for t, table in enumerate(seating):
        m = sum(gender[g] == "M" for g in table)
        print(f"table {t + 1:>2} ({m} men, {len(table) - m} women): " + " ".join(table))
    errors = check(seating, gender, apart, together)
    print("\ncheck:", "all constraints hold" if not errors else errors)


if __name__ == "__main__":
    main()
