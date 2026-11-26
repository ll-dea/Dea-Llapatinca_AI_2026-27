"""Torso Decompositions: initial solutions, reordering and simulated annealing."""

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


def neighbour(perm, deg, rng):
    """Move one vertex; mostly a vertex that decides the width is eliminated earlier."""
    n = len(perm)
    r = rng.random()
    if r < 0.5:
        i, j = rng.choice(corners(deg)), 0
    elif r < 0.75:
        i = rng.choice(corners(deg))
        j = rng.randrange(i + 1)
    else:
        i, j = rng.randrange(n), rng.randrange(n)
    new = perm[:]
    new.insert(j, new.pop(i))
    return new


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


def main():
    parser = argparse.ArgumentParser(description="Simulated annealing for Torso Decompositions")
    parser.add_argument("graph", nargs="?", default="data/easy.gr")
    parser.add_argument("--iterations", type=int, default=1000, help="per starting solution")
    parser.add_argument("--t-start", type=float, default=None, help="start temperature, default n / 20")
    parser.add_argument("--t-end", type=float, default=1.0)
    parser.add_argument("--hill-climbing", action="store_true", help="never accept a worse move")
    parser.add_argument("--roots", type=int, default=30, help="roots tried for the reverse BFS start")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--output", default=None, help="write the submission file (json)")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    n, adj = read_graph(args.graph)
    print(f"{args.graph}: {n} vertices, {sum(a.bit_count() for a in adj) // 2} edges, n*n = {n * n}")

    starts = {"min-degree": evaluate(min_degree(n, adj), adj),
              "reverse BFS": best_reverse_bfs(n, adj, rng, args.roots)}
    t_start = args.t_start or n / 20
    t_end = min(args.t_end, t_start)
    if args.hill_climbing:
        t_start = t_end = 1e-9
    method = "hill climbing" if args.hill_climbing else f"simulated annealing, T from {t_start:g} to {t_end:g}"
    print(f"{args.iterations} iterations per start, {method}")

    archive = {}
    print(f"{'start':<13}{'initial':>10}{'final':>10}{'width t=0':>11}{'time s':>8}")
    for name, solution in starts.items():
        if solution is None:
            print(f"{name:<13} no feasible ordering")
            continue
        began = time.time()
        perm, deg = solution
        initial = score(deg)
        perm, deg = simulated_annealing(perm, deg, adj, args.iterations, t_start, t_end, rng)
        print(f"{name:<13}{initial:>10}{score(deg):>10}{max(deg):>11}{time.time() - began:>8.1f}")
        for point in front(deg):
            archive.setdefault(point, perm)

    points = best_points(list(archive), n)
    for t, width in points:
        assert max(degrees(archive[t, width], adj)[t:]) == width
    print(f"\nbest {len(points)} points of both fronts (t, width):")
    print(" ".join(f"({t},{width})" for t, width in points))
    print(f"hypervolume = {hypervolume(points, n)}  ({100 * hypervolume(points, n) / (n * n):.2f}% of n*n), "
          f"challenge score = -{hypervolume(points, n)}")
    if args.output:
        names = {"easy": "small-graph", "medium": "medium-graph", "hard": "large-graph"}
        name = args.graph.replace("\\", "/").split("/")[-1].split(".")[0]
        save_solution(args.output, [(archive[p], p[0]) for p in points], names.get(name, name))
        print("written to", args.output)


if __name__ == "__main__":
    main()
