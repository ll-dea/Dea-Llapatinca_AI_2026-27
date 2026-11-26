"""Blocked N-Queens solved with A* search and several heuristics."""

import argparse
import heapq
import re
import time

INF = float("inf")


def read_instance(path):
    """ASP competition format: num(1). ... num(N). block(row,col). ..."""
    with open(path) as f:
        text = f.read()
    n = max(int(i) for i in re.findall(r"num\((\d+)\)", text))
    blocked = {(int(r) - 1, int(c) - 1) for r, c in re.findall(r"block\((\d+),(\d+)\)", text)}
    return n, blocked


def free_squares(n, blocked, state):
    """For every row without a queen: the columns that are not blocked and not attacked."""
    cols = set(state)
    diag1 = {r - c for r, c in enumerate(state)}
    diag2 = {r + c for r, c in enumerate(state)}
    return [[c for c in range(n)
             if c not in cols and r - c not in diag1 and r + c not in diag2 and (r, c) not in blocked]
            for r in range(len(state), n)]


# every heuristic gets the free squares of the remaining rows; len(free) = queens still missing

def h_zero(free, n):
    return 0


def h_queens_left(free, n):
    return len(free)


def h_free_rows(free, n):
    if any(not row for row in free):
        return INF
    return len(free)


def h_weighted(free, n):
    if any(not row for row in free):
        return INF
    if not free:
        return 0
    lost = 1 - sum(len(row) for row in free) / (len(free) * n)
    return 2 * len(free) + lost


def h_rooks(free, n):
    """Relaxed problem: the missing queens only need different rows and columns."""
    row_of = {}

    def assign(i, seen):
        for c in free[i]:
            if c not in seen:
                seen.add(c)
                if c not in row_of or assign(row_of[c], seen):
                    row_of[c] = i
                    return True
        return False

    for i in range(len(free)):
        if not assign(i, set()):
            return INF
    return len(free)


HEURISTICS = {
    "zero": h_zero,
    "queens_left": h_queens_left,
    "free_rows": h_free_rows,
    "weighted": h_weighted,
    "rooks": h_rooks,
}


class Stats:
    def __init__(self):
        self.expanded = 0
        self.generated = 1
        self.frontier = 1
        self.time = 0.0
        self.timeout = False


def astar(n, blocked, h, tie_break=False, time_limit=None):
    """A state is a tuple with the queen's column for rows 0..k-1, g = k, f = g + h.

    Equal f: the deeper node first; with tie_break also the one with more free squares.
    """
    stats = Stats()
    start = time.time()
    frontier = [(h(free_squares(n, blocked, ()), n), 0, 0, 0, ())]
    counter = 0
    solution = None
    while frontier:
        f, _, _, _, state = heapq.heappop(frontier)
        if len(state) == n:
            solution = state
            break
        if time_limit and time.time() - start > time_limit:
            stats.timeout = True
            break
        stats.expanded += 1
        for col in free_squares(n, blocked, state)[0]:
            child = state + (col,)
            free = free_squares(n, blocked, child)
            stats.generated += 1
            hc = h(free, n)
            if hc == INF:
                continue
            g = len(child)
            tie = -sum(len(row) for row in free) if tie_break else 0
            counter += 1
            heapq.heappush(frontier, (g + hc, -g, tie, counter, child))
        stats.frontier = max(stats.frontier, len(frontier))
    stats.time = time.time() - start
    return solution, stats


def is_solution(n, blocked, state):
    if state is None or len(state) != n:
        return False
    if len(set(state)) != n or any((r, c) in blocked for r, c in enumerate(state)):
        return False
    return len({r - c for r, c in enumerate(state)}) == n and len({r + c for r, c in enumerate(state)}) == n


def show(n, blocked, state):
    for r in range(n):
        print(" ".join("Q" if state[r] == c else "#" if (r, c) in blocked else "." for c in range(n)))
    print(" ".join(f"queen({r + 1},{c + 1})." for r, c in enumerate(state)))


def compare(paths, time_limit):
    runs = [(name, False) for name in HEURISTICS] + [("rooks", True)]
    print(f"{'instance':<22}{'heuristic':<14}{'expanded':>10}{'generated':>11}{'frontier':>10}{'time s':>9}  result")
    for path in paths:
        n, blocked = read_instance(path)
        for name, tie in runs:
            solution, stats = astar(n, blocked, HEURISTICS[name], tie, time_limit)
            if stats.timeout:
                result = "timeout"
            elif solution is None:
                result = "no solution"
            else:
                result = "solved" if is_solution(n, blocked, solution) else "WRONG"
            label = name + ("+tie" if tie else "")
            print(f"{path.split('/')[-1]:<22}{label:<14}{stats.expanded:>10}{stats.generated:>11}"
                  f"{stats.frontier:>10}{stats.time:>9.2f}  {result}")
        print()


def check_admissible(path):
    """Compare every heuristic with the true cost h* on all states of the search tree."""
    n, blocked = read_instance(path)
    names = [name for name in HEURISTICS if name != "zero"]
    over = dict.fromkeys(names, 0)
    detected = dict.fromkeys(names, 0)
    count = {"alive": 0, "dead": 0}

    def visit(state):
        free = free_squares(n, blocked, state)
        if not free:
            solvable = True
        else:
            results = [visit(state + (col,)) for col in free[0]]
            solvable = any(results)
        true_cost = len(free) if solvable else INF
        count["alive" if solvable else "dead"] += 1
        for name in names:
            value = HEURISTICS[name](free, n)
            if value > true_cost:
                over[name] += 1
            if not solvable and value == INF:
                detected[name] += 1
        return solvable

    visit(())
    print(f"{path}: {count['alive'] + count['dead']} states, "
          f"{count['alive']} can still reach a solution, {count['dead']} are dead ends")
    print(f"{'heuristic':<14}{'h > h*':>10}{'dead ends found':>18}")
    for name in names:
        share = 100 * detected[name] / max(1, count["dead"])
        print(f"{name:<14}{over[name]:>10}{detected[name]:>11} ({share:3.0f}%)")


def main():
    parser = argparse.ArgumentParser(description="Blocked N-Queens with A*")
    parser.add_argument("instances", nargs="+")
    parser.add_argument("--heuristic", choices=HEURISTICS, default="rooks")
    parser.add_argument("--tie", action="store_true", help="break ties by the number of free squares")
    parser.add_argument("--time-limit", type=float, default=60)
    parser.add_argument("--compare", action="store_true", help="run every heuristic on the instances")
    parser.add_argument("--admissible", action="store_true", help="check h <= h* on every state (small boards)")
    args = parser.parse_args()

    if args.compare:
        compare(args.instances, args.time_limit)
        return
    for path in args.instances:
        if args.admissible:
            check_admissible(path)
            continue
        n, blocked = read_instance(path)
        solution, stats = astar(n, blocked, HEURISTICS[args.heuristic], args.tie, args.time_limit)
        print(f"{path}: N={n}, {len(blocked)} blocked squares, heuristic={args.heuristic}"
              + ("+tie" if args.tie else ""))
        if stats.timeout:
            print("time limit reached")
        elif solution is None:
            print("no solution exists")
        else:
            show(n, blocked, solution)
            print("valid:", is_solution(n, blocked, solution))
        print(f"expanded={stats.expanded} generated={stats.generated} "
              f"max frontier={stats.frontier} time={stats.time:.3f}s")


if __name__ == "__main__":
    main()
