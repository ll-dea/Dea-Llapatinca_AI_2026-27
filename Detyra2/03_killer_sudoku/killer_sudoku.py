"""Killer Sudoku solved with constraint programming (OR-Tools CP-SAT)."""

import argparse
import time

from ortools.sat.python import cp_model


def read_puzzle(path):
    """Each line is one cage: the sum followed by its cells (row, column digits)."""
    cages = []
    with open(path) as f:
        for line in f:
            line = line.split("#")[0].split()
            if not line:
                continue
            total = int(line[0])
            cells = [(int(cell[0]) - 1, int(cell[1]) - 1) for cell in line[1:]]
            cages.append((total, cells))
    return cages


def check_cages(cages):
    seen = [cell for _, cells in cages for cell in cells]
    if sorted(seen) != [(r, c) for r in range(9) for c in range(9)]:
        raise ValueError("the cages must cover every cell exactly once")
    if sum(total for total, _ in cages) != 405:
        raise ValueError("the cage sums must add up to 405")


def build_model(cages):
    model = cp_model.CpModel()
    x = [[model.new_int_var(1, 9, f"x{r + 1}{c + 1}") for c in range(9)] for r in range(9)]

    for i in range(9):
        model.add_all_different(x[i])
        model.add_all_different([x[r][i] for r in range(9)])
    for br in range(0, 9, 3):
        for bc in range(0, 9, 3):
            model.add_all_different([x[br + i][bc + j] for i in range(3) for j in range(3)])

    for total, cells in cages:
        cage = [x[r][c] for r, c in cells]
        model.add(sum(cage) == total)
        model.add_all_different(cage)
    return model, x


class SolutionCounter(cp_model.CpSolverSolutionCallback):
    def __init__(self, limit):
        super().__init__()
        self.count = 0
        self.limit = limit

    def on_solution_callback(self):
        self.count += 1
        if self.count >= self.limit:
            self.stop_search()


def solve(cages, seed=None):
    model, x = build_model(cages)
    solver = cp_model.CpSolver()
    if seed is not None:
        solver.parameters.random_seed = seed
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None, solver
    grid = [[solver.value(x[r][c]) for c in range(9)] for r in range(9)]
    return grid, solver


def count_solutions(cages, limit=2):
    model, _ = build_model(cages)
    solver = cp_model.CpSolver()
    solver.parameters.enumerate_all_solutions = True
    counter = SolutionCounter(limit)
    solver.solve(model, counter)
    return counter.count


def is_valid(grid, cages):
    units = [[(i, j) for j in range(9)] for i in range(9)]
    units += [[(j, i) for j in range(9)] for i in range(9)]
    units += [[(br + i, bc + j) for i in range(3) for j in range(3)]
              for br in range(0, 9, 3) for bc in range(0, 9, 3)]
    for unit in units:
        if sorted(grid[r][c] for r, c in unit) != list(range(1, 10)):
            return False
    for total, cells in cages:
        values = [grid[r][c] for r, c in cells]
        if sum(values) != total or len(set(values)) != len(values):
            return False
    return True


def show_cages(cages):
    names = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    board = [["?"] * 9 for _ in range(9)]
    for i, (_, cells) in enumerate(cages):
        for r, c in cells:
            board[r][c] = names[i % len(names)]
    for r in range(9):
        if r % 3 == 0 and r:
            print("------+-------+------")
        print(" | ".join(" ".join(board[r][c:c + 3]) for c in range(0, 9, 3)))
    print("sums:", "  ".join(f"{names[i % len(names)]}={total}" for i, (total, _) in enumerate(cages)))


def show_grid(grid):
    for r in range(9):
        if r % 3 == 0 and r:
            print("------+-------+------")
        print(" | ".join(" ".join(str(v) for v in grid[r][c:c + 3]) for c in range(0, 9, 3)))


def main():
    parser = argparse.ArgumentParser(description="Killer Sudoku with CP-SAT")
    parser.add_argument("puzzle", nargs="?", default="puzzles/wikipedia.txt")
    parser.add_argument("--cages", action="store_true", help="print the cage layout")
    parser.add_argument("--unique", action="store_true", help="check that the solution is unique")
    args = parser.parse_args()

    cages = read_puzzle(args.puzzle)
    check_cages(cages)
    sizes = [len(cells) for _, cells in cages]
    print(f"{args.puzzle}: {len(cages)} cages, sizes {min(sizes)}-{max(sizes)}")
    if args.cages:
        show_cages(cages)
        print()

    start = time.time()
    grid, solver = solve(cages)
    elapsed = time.time() - start
    if grid is None:
        print("no solution")
        return

    show_grid(grid)
    print()
    print("valid     :", is_valid(grid, cages))
    print("time      : %.3f s" % elapsed)
    print("branches  :", solver.num_branches)
    print("conflicts :", solver.num_conflicts)
    if args.unique:
        n = count_solutions(cages)
        print("unique    :", "yes" if n == 1 else "no (at least 2 solutions)")


if __name__ == "__main__":
    main()
