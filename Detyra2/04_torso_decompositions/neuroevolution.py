"""Torso Decompositions with neuroevolution.

A small neural network gives every vertex a priority from its features; the
vertices are eliminated in order of increasing priority. The weights of the
network are evolved with an evolution strategy, the fitness is the
hypervolume of the ordering.
"""

import argparse
import random
import time
from collections import deque

import numpy as np

from search import best_reverse_bfs, evaluate, min_degree, min_fill, report, simulated_annealing
from torso import bits, front, read_graph, score

FEATURES = ["degree", "neighbour degree", "core number", "clustering",
            "distance", "fiedler", "min-degree rank", "min-fill rank", "reverse BFS rank"]
HIDDEN = 8


def core_numbers(n, adj):
    """k-core of every vertex: remove the vertex with the smallest degree, again and again."""
    deg = [a.bit_count() for a in adj]
    core = [0] * n
    left = set(range(n))
    k = 0
    buckets = {}
    for v in range(n):
        buckets.setdefault(deg[v], set()).add(v)
    while left:
        d = min(b for b in buckets if buckets[b])
        k = max(k, d)
        v = buckets[d].pop()
        left.remove(v)
        core[v] = k
        for u in bits(adj[v]):
            if u in left:
                buckets[deg[u]].discard(u)
                deg[u] -= 1
                buckets.setdefault(deg[u], set()).add(u)
    return core


def distances(n, adj):
    """BFS distance from a vertex at the border of the graph."""
    def bfs(root):
        dist = [0] * n
        seen = 1 << root
        queue = deque([root])
        while queue:
            u = queue.popleft()
            for v in bits(adj[u] & ~seen):
                seen |= 1 << v
                dist[v] = dist[u] + 1
                queue.append(v)
        return dist

    first = bfs(0)
    return bfs(first.index(max(first)))


def fiedler(n, adj):
    """Second eigenvector of the graph Laplacian (spectral position of each vertex)."""
    lap = np.zeros((n, n))
    for v in range(n):
        for u in bits(adj[v]):
            lap[v, u] = -1
        lap[v, v] = adj[v].bit_count()
    _, vectors = np.linalg.eigh(lap)
    return vectors[:, 1]


def features(n, adj, starts):
    deg = np.array([a.bit_count() for a in adj], dtype=float)
    nb_deg = np.array([deg[list(bits(adj[v]))].mean() for v in range(n)])
    triangles = np.array([sum((adj[u] & adj[v]).bit_count() for u in bits(adj[v])) / 2 for v in range(n)])
    pairs = deg * (deg - 1) / 2
    clustering = np.divide(triangles, pairs, out=np.zeros(n), where=pairs > 0)
    columns = [deg, nb_deg, np.array(core_numbers(n, adj), dtype=float), clustering,
               np.array(distances(n, adj), dtype=float), fiedler(n, adj)]
    for perm in starts:
        rank = np.zeros(n)
        rank[perm] = np.arange(n)
        columns.append(rank)
    x = np.column_stack(columns)
    std = x.std(axis=0)
    std[std == 0] = 1
    return (x - x.mean(axis=0)) / std


class Network:
    """priority = x . a + tanh(x W1 + b1) . w2  (a linear part plus one hidden layer)"""

    def __init__(self, inputs, values):
        self.inputs = inputs
        self.values = values

    @staticmethod
    def size(inputs):
        return inputs + inputs * HIDDEN + HIDDEN + HIDDEN

    def priority(self, x):
        k = self.inputs
        v = self.values
        a = v[:k]
        w1 = v[k:k + k * HIDDEN].reshape(k, HIDDEN)
        b1 = v[k + k * HIDDEN:k + k * HIDDEN + HIDDEN]
        w2 = v[k + k * HIDDEN + HIDDEN:]
        return x @ a + np.tanh(x @ w1 + b1) @ w2


def fitness(net, x, adj):
    """Order the vertices by priority, evaluate it; -1 if the width limit is broken."""
    perm = [int(v) for v in np.argsort(net.priority(x), kind="stable")]
    solution = evaluate(perm, adj)
    if solution is None:
        return -1, None
    return score(solution[1]), solution


def evolve(x, adj, generations, population, parents, sigma, rng):
    """(mu + lambda) evolution strategy with uniform crossover and Gaussian mutation."""
    k = x.shape[1]
    size = Network.size(k)

    # seeds: the three greedy orderings, written as networks (only their rank feature is used)
    pool = []
    for column in (k - 3, k - 2, k - 1):
        values = np.zeros(size)
        values[column] = 1.0
        pool.append(Network(k, values))
    while len(pool) < population:
        pool.append(Network(k, rng.normal(0, 0.5, size)))

    scored = [(fitness(net, x, adj), net) for net in pool]
    history = []
    archive = {}
    for gen in range(generations + 1):
        scored.sort(key=lambda item: item[0][0], reverse=True)
        best = scored[0][0][0]
        history.append(best)
        for (value, solution), _ in scored:
            if solution:
                for point in front(solution[1]):
                    archive.setdefault(point, solution[0])
        print(f"{gen:>10}{best:>12}{np.mean([s[0][0] for s in scored]):>14.0f}{sigma:>8.3f}")
        if gen == generations:
            break

        elite = [net for _, net in scored[:parents]]
        children = []
        for _ in range(population - parents):
            mother, father = rng.choice(len(elite), 2, replace=len(elite) < 2)
            mask = rng.random(size) < 0.5
            values = np.where(mask, elite[mother].values, elite[father].values)
            values = values + rng.normal(0, sigma, size)
            children.append(Network(k, values))
        scored = scored[:parents] + [(fitness(net, x, adj), net) for net in children]
        sigma *= 0.97
    return scored[0][0], archive, history


def main():
    parser = argparse.ArgumentParser(description="Neuroevolution for Torso Decompositions")
    parser.add_argument("graph", nargs="?", default="data/easy.gr")
    parser.add_argument("--generations", type=int, default=40)
    parser.add_argument("--population", type=int, default=20)
    parser.add_argument("--parents", type=int, default=5)
    parser.add_argument("--sigma", type=float, default=0.1, help="mutation strength at the start")
    parser.add_argument("--roots", type=int, default=30, help="roots tried for the reverse BFS feature")
    parser.add_argument("--polish", type=int, default=0, metavar="ITERATIONS",
                        help="hybrid: simulated annealing from the best ordering afterwards")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--output", default=None, help="write the submission file (json)")
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    n, adj = read_graph(args.graph)
    print(f"{args.graph}: {n} vertices, {sum(a.bit_count() for a in adj) // 2} edges, n*n = {n * n}")

    began = time.time()
    rbfs = best_reverse_bfs(n, adj, random.Random(args.seed), args.roots)
    starts = [min_degree(n, adj), min_fill(n, adj), rbfs[0] if rbfs else list(range(n))]
    x = features(n, adj, starts)
    print(f"{len(FEATURES)} features: {', '.join(FEATURES)}  [{time.time() - began:.1f} s]")
    print(f"network: {x.shape[1]} inputs, {HIDDEN} hidden, 1 output = {Network.size(x.shape[1])} weights")
    print(f"evolution: population {args.population}, {args.parents} parents, {args.generations} generations\n")
    print(f"{'generation':>10}{'best':>12}{'population':>14}{'sigma':>8}")

    (best, solution), archive, history = evolve(x, adj, args.generations, args.population,
                                                args.parents, args.sigma, rng)
    print(f"\nbest ordering: hypervolume {best} (start {history[0]}), time {time.time() - began:.1f} s")

    if args.polish:
        polish_began = time.time()
        perm, deg = simulated_annealing(*solution, adj, args.polish, n / 20, 1.0, random.Random(args.seed))
        print(f"hybrid: simulated annealing from the best network, {args.polish} iterations: "
              f"{best} -> {score(deg)}  [{time.time() - polish_began:.1f} s]")
        for point in front(deg):
            archive.setdefault(point, perm)
    report(archive, n, adj, args.graph, args.output)

if __name__ == "__main__":
    main()
