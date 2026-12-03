"""Torso Decompositions: initial solutions, reordering, simulated annealing and tabu search."""

import argparse
import heapq
import math
import random
import time
from collections import deque

from torso import MAX_WIDTH, best_points, bits, degrees, front, hypervolume, read_graph, save_solution, score


def eliminate(perm, adj):
    """Fill-in along the permutation.

    Returns for every position the out-degree and the position of the parent
    (the first later neighbour, n if there is none), or None above MAX_WIDTH.
    """
    n = len(perm)
    pos = [0] * n
    for i, u in enumerate(perm):
        pos[u] = i
    adj = adj[:]
    later = (1 << n) - 1
    deg = []
    parent = []
    for u in perm:
        later ^= 1 << u
        out = adj[u] & later
        if out.bit_count() > MAX_WIDTH:
            return None
        first = n
        for v in bits(out):
            adj[v] |= out
            first = min(first, pos[v])
        deg.append(out.bit_count())
        parent.append(first)
    return deg, parent


def reorder(perm, deg, parent):
    """Best order for the same fill-in: a vertex only has to come before its parent.

    The permutation is rebuilt from the back, always taking the available vertex
    with the smallest out-degree, so the large out-degrees end up at the front.
    """
    n = len(perm)
    children = [[] for _ in range(n + 1)]
    for i in range(n):
        children[parent[i]].append(i)
    heap = [(deg[i], i) for i in children[n]]
    heapq.heapify(heap)
    order = []
    while heap:
        _, i = heapq.heappop(heap)
        order.append(i)
        for child in children[i]:
            heapq.heappush(heap, (deg[child], child))
    order.reverse()
    return [perm[i] for i in order], [deg[i] for i in order]


def evaluate(perm, adj):
    result = eliminate(perm, adj)
    if result is None:
        return None
    return reorder(perm, *result)


def min_degree(n, adj):
    """Greedy ordering: always eliminate a vertex with the fewest neighbours left."""
    adj = adj[:]
    left = set(range(n))
    alive = (1 << n) - 1
    perm = []
    while left:
        u = min(left, key=lambda v: (adj[v] & alive).bit_count())
        left.remove(u)
        perm.append(u)
        alive ^= 1 << u
        out = adj[u] & alive
        for v in bits(out):
            adj[v] |= out & ~(1 << v)
    return perm


def fill_in(v, adj, alive):
    """Number of edges that eliminating v would add."""
    nb = adj[v] & alive
    d = nb.bit_count()
    inside = sum((adj[u] & nb).bit_count() for u in bits(nb))
    return d * (d - 1) // 2 - inside // 2


def min_fill(n, adj, rng=None, candidates=8):
    """Greedy ordering: among the vertices with the smallest degree, eliminate
    the one that adds the fewest edges (ties at random when rng is given)."""
    adj = adj[:]
    left = set(range(n))
    alive = (1 << n) - 1
    perm = []
    while left:
        degree = {v: (adj[v] & alive).bit_count() for v in left}
        noise = (lambda: rng.random()) if rng else (lambda: 0)
        pool = sorted(left, key=lambda v: (degree[v], noise(), v))[:candidates]
        fill = {v: fill_in(v, adj, alive) for v in pool}
        u = min(pool, key=lambda v: (fill[v], noise(), v))
        left.remove(u)
        perm.append(u)
        alive ^= 1 << u
        out = adj[u] & alive
        for v in bits(out):
            adj[v] |= out & ~(1 << v)
    return perm


def best_min_fill(n, adj, rng, runs):
    """Deterministic min-fill plus runs-1 randomized ones, the best is kept."""
    best = None
    for run in range(runs):
        solution = evaluate(min_fill(n, adj, rng if run else None), adj)
        if solution and (best is None or score(solution[1]) > score(best[1])):
            best = solution
    return best


def reverse_bfs(n, adj, root):
    """Vertices far away from the root first, the root last."""
    seen = 1 << root
    order = [root]
    queue = deque([root])
    while queue:
        u = queue.popleft()
        for v in bits(adj[u] & ~seen):
            seen |= 1 << v
            order.append(v)
            queue.append(v)
    return order[::-1]


def best_reverse_bfs(n, adj, rng, roots):
    best = None
    for root in rng.sample(range(n), min(roots, n)):
        solution = evaluate(reverse_bfs(n, adj, root), adj)
        if solution and (best is None or score(solution[1]) > score(best[1])):
            best = solution
    return best


def corners(deg):
    """Positions that decide the width for some t (where max(deg[t:]) changes)."""
    result = []
    width = -1
    for i in range(len(deg) - 1, -1, -1):
        if deg[i] > width:
            width = deg[i]
            result.append(i)
    return result


def move(perm, deg, rng):
    """Pick a move: (position of the vertex, new position)."""
    n = len(perm)
    r = rng.random()
    if r < 0.5:
        return rng.choice(corners(deg)), 0
    if r < 0.75:
        i = rng.choice(corners(deg))
        return i, rng.randrange(i + 1)
    return rng.randrange(n), rng.randrange(n)


def apply(perm, i, j):
    new = perm[:]
    new.insert(j, new.pop(i))
    return new


def neighbour(perm, deg, rng):
    """Move one vertex; mostly a vertex that decides the width is eliminated earlier."""
    return apply(perm, *move(perm, deg, rng))


def simulated_annealing(perm, deg, adj, iterations, t_start, t_end, rng):
    current = score(deg)
    best = (perm, deg)
    best_score = current
    cooling = (t_end / t_start) ** (1 / max(1, iterations))
    temperature = t_start
    for _ in range(iterations):
        solution = evaluate(neighbour(perm, deg, rng), adj)
        if solution:
            delta = score(solution[1]) - current
            if delta >= 0 or rng.random() < math.exp(delta / temperature):
                perm, deg = solution
                current += delta
                if current > best_score:
                    best, best_score = solution, current
        temperature *= cooling
    return best


def tabu_search(perm, deg, adj, iterations, candidates, tenure, rng):
    """Tabu search with a sampled neighbourhood.

    Every iteration looks at `candidates` random moves and takes the best one
    that is not tabu, even if it is worse. A vertex that was moved is tabu for
    `tenure` iterations; a tabu move is still allowed if it gives a new best
    solution (aspiration).
    """
    current = (perm, deg)
    best, best_score = current, score(deg)
    tabu_until = {}
    for it in range(iterations):
        chosen = None
        for _ in range(candidates):
            i, j = move(*current, rng)
            vertex = current[0][i]
            solution = evaluate(apply(current[0], i, j), adj)
            if solution is None:
                continue
            value = score(solution[1])
            is_tabu = tabu_until.get(vertex, -1) >= it
            if is_tabu and value <= best_score:
                continue
            if chosen is None or value > chosen[0]:
                chosen = (value, solution, vertex)
        if chosen is None:
            continue
        value, current, vertex = chosen
        tabu_until[vertex] = it + tenure
        if value > best_score:
            best, best_score = current, value
    return best


def report(archive, n, adj, graph, output):
    """Best 20 points of all fronts in the archive {(t, width): permutation}."""
    points = best_points(list(archive), n)
    for t, width in points:
        assert max(degrees(archive[t, width], adj)[t:]) == width
    print(f"\nbest {len(points)} points of all fronts (t, width):")
    print(" ".join(f"({t},{width})" for t, width in points))
    area = hypervolume(points, n)
    print(f"hypervolume = {area}  ({100 * area / (n * n):.2f}% of n*n), challenge score = -{area}")
    if output:
        names = {"easy": "small-graph", "medium": "medium-graph", "hard": "large-graph"}
        name = graph.replace("\\", "/").split("/")[-1].split(".")[0]
        save_solution(output, [(archive[p], p[0]) for p in points], names.get(name, name))
        print("written to", output)
    return area


def starting_solutions(n, adj, rng, roots, fill_runs):
    return {"min-degree": evaluate(min_degree(n, adj), adj),
            "min-fill": best_min_fill(n, adj, rng, fill_runs),
            "reverse BFS": best_reverse_bfs(n, adj, rng, roots)}


def main():
    parser = argparse.ArgumentParser(description="Simulated annealing and tabu search for Torso Decompositions")
    parser.add_argument("graph", nargs="?", default="data/easy.gr")
    parser.add_argument("--method", choices=["sa", "hc", "tabu"], default="sa",
                        help="simulated annealing, hill climbing or tabu search")
    parser.add_argument("--iterations", type=int, default=1000, help="per starting solution")
    parser.add_argument("--t-start", type=float, default=None, help="SA: start temperature, default n / 20")
    parser.add_argument("--t-end", type=float, default=1.0, help="SA: end temperature")
    parser.add_argument("--hill-climbing", action="store_true", help="same as --method hc")
    parser.add_argument("--candidates", type=int, default=20, help="tabu: moves looked at per iteration")
    parser.add_argument("--tenure", type=int, default=10, help="tabu: iterations a moved vertex stays tabu")
    parser.add_argument("--roots", type=int, default=30, help="roots tried for the reverse BFS start")
    parser.add_argument("--fill-runs", type=int, default=3, help="min-fill runs (the first one without randomness)")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--output", default=None, help="write the submission file (json)")
    args = parser.parse_args()
    if args.hill_climbing:
        args.method = "hc"

    rng = random.Random(args.seed)
    n, adj = read_graph(args.graph)
    print(f"{args.graph}: {n} vertices, {sum(a.bit_count() for a in adj) // 2} edges, n*n = {n * n}")

    began = time.time()
    starts = starting_solutions(n, adj, rng, args.roots, args.fill_runs)
    print(f"starting solutions: {time.time() - began:.1f} s")

    t_start = args.t_start or n / 20
    t_end = min(args.t_end, t_start)
    if args.method == "hc":
        t_start = t_end = 1e-9
    method = {"sa": f"simulated annealing, T from {t_start:g} to {t_end:g}",
              "hc": "hill climbing",
              "tabu": f"tabu search, {args.candidates} candidate moves per iteration, tenure {args.tenure}"}
    print(f"{args.iterations} iterations per start, {method[args.method]}")

    archive = {}
    print(f"{'start':<13}{'initial':>10}{'final':>10}{'width t=0':>11}{'time s':>8}")
    for name, solution in starts.items():
        if solution is None:
            print(f"{name:<13} no feasible ordering")
            continue
        began = time.time()
        perm, deg = solution
        initial = score(deg)
        if args.method == "tabu":
            perm, deg = tabu_search(perm, deg, adj, args.iterations, args.candidates, args.tenure, rng)
        else:
            perm, deg = simulated_annealing(perm, deg, adj, args.iterations, t_start, t_end, rng)
        print(f"{name:<13}{initial:>10}{score(deg):>10}{max(deg):>11}{time.time() - began:>8.1f}")
        for point in front(deg):
            archive.setdefault(point, perm)
    report(archive, n, adj, args.graph, args.output)


if __name__ == "__main__":
    main()
