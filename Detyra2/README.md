# Detyra 2 – Informed Search, SAT, CSP and Local Search

Artificial Intelligence 2026/27, master's program
Author: Dea Llapatinca

Four problems, each solved with the technique the assignment asks for. The sections follow the points of the assignment in the same order:

1. Blocked N-Queens
   - 1.1 Apply A\* (*Aplikoni A Star (A\*) algoritmin*)
   - 1.2 At least three heuristics (*Definoni të paktën tri heuristika*)
   - 1.3 An admissible heuristic based on the results of 1.2 (*Propozoni një "admissible" heuristic duke u bazuar në rezultatet e ofruara nga #2*)
2. SAT problem – the SAT formula for seating 100 guests (*Të definohet SAT formula*)
3. Killer Sudoku with Constraint Programming (*Të zgjidhet problemi Killer Sudoku duke aplikuar Constraint Programming*)
4. Torso Decompositions with metaheuristics – simulated annealing, tabu search, neuroevolution and SMS-EMOA (*Të zgjidhet problemi Torso Decompositions duke aplikuar algoritme metaheuristike*)

A\* and all metaheuristics of part 4 are written by hand (numpy only for the matrix operations). The SAT formula is built by hand and given to a SAT solver (PySAT), the Killer Sudoku model is solved by a CP solver (OR-Tools CP-SAT).

## How to run

Python 3.10 or newer.

```
pip install ortools python-sat numpy

cd 01_blocked_queens
python blocked_queens.py instances/example.txt                 # the example of the benchmark page
python blocked_queens.py instances/n20.txt --heuristic rooks --tie
python blocked_queens.py instances/n08.txt instances/n12.txt instances/n16.txt instances/n20.txt --compare --time-limit 20
python blocked_queens.py instances/n12.txt --admissible        # compares every heuristic with h*
python make_instance.py 20 0.15 my_instance.txt --seed 3       # new random instance

cd ../02_sat_seating
python seating_sat.py                       # builds the formula for guests.txt, writes seating.cnf, solves it
python seating_sat.py guests_unsat.txt      # an instance without a solution
python check_encoding.py                    # tests the "at most k" part of the formula
python make_instance.py my_guests.txt --apart 300 --together 20 --seed 5

cd ../03_killer_sudoku
python killer_sudoku.py                     # puzzles/wikipedia.txt
python killer_sudoku.py puzzles/hard.txt --cages --unique
python generate.py medium my_puzzle.txt --seed 4

cd ../04_torso_decompositions
python search.py data/easy.gr --iterations 1000                    # simulated annealing
python search.py data/medium.gr --iterations 1000 --method hc       # hill climbing
python search.py data/medium.gr --iterations 50 --method tabu       # tabu search
python neuroevolution.py data/hard.gr --polish 1000                 # neuroevolution + simulated annealing
python moea.py data/medium.gr --evaluations 2000 --output medium.json   # SMS-EMOA
```

Every script has `--help`. Times below are from a fast desktop; on a laptop expect 2-4x more.

## 1. Blocked N-Queens – A\*

N queens have to be placed on an N×N board so that no two share a row, a column or a diagonal. Some squares are blocked and cannot hold a queen. The instances use the format of the ASP competition page: `num(1). ... num(N).` gives the size, `block(i,j).` is a blocked square (row i, column j), the answer is printed as `queen(i,j).` facts.

```
$ python blocked_queens.py instances/example.txt
# . Q .
Q # . .
. . . Q
. Q # .
queen(1,3). queen(2,1). queen(3,4). queen(4,2).
```

### 1.1 A\* (Aplikoni A\* algoritmin)

The problem is written as a search problem with a path cost:

| | |
|---|---|
| State | queens in the first k rows, stored as a tuple of columns, e.g. `(2, 0, 3)`. Only placements without attacks and without blocked squares are generated |
| Initial state | the empty board `()` |
| Action | put a queen on a free square of row k (not blocked, not attacked by the queens above). Cost 1 |
| Goal test | k = N |
| g(n) | number of queens on the board (k) |
| h(n) | estimate of the queens that still have to be placed |

`astar()` keeps the frontier in a priority queue (`heapq`) ordered by f(n) = g(n) + h(n). The node with the smallest f is taken out; if it is a goal the search stops, otherwise its children are generated, evaluated and pushed. A child with h = ∞ is thrown away. When two nodes have the same f, the deeper one (larger g, smaller h) goes first.

Two things are special for this problem:

- Every state is reached by exactly one path (the rows are filled top to bottom), so the state space is a tree and no explored set is needed.
- Every solution has exactly N queens, so every goal costs N. The true remaining cost is therefore h\*(n) = N − k if n can still be completed and h\*(n) = ∞ if it cannot.

### 1.2 Three heuristics (Definoni të paktën tri heuristika)

`free(r)` is the number of free squares in a row r that has no queen yet.

| | Name in the code | h(n) | Idea |
|---|---|---|---|
| h1 | `queens_left` | N − k | how many queens are missing; does not look at the board |
| h2 | `free_rows` | N − k, but ∞ if some remaining row has free(r) = 0 | a row without a free square can never get its queen |
| h3 | `weighted` | 2·(N − k) + lost(n), ∞ if some row has free(r) = 0 | lost(n) is the share of squares in the remaining rows that are blocked or attacked (between 0 and 1); the factor 2 makes the search greedy |
| – | `zero` | 0 | no heuristic (uniform cost search), only for comparison |

Results (`--compare --time-limit 20`), instances with 15 % blocked squares; the number is expanded nodes:

| Heuristic | N=8 | N=12 | N=16 | N=20 | N=24 | N=30 | N=40 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `zero` | 658 | 225 569 | – | – | – | – | – |
| h1 `queens_left` | 18 | 610 | 7 442 | 112 152 | 37 296 | – | – |
| h2 `free_rows` | 14 | 196 | 3 044 | 44 585 | 12 456 | – | – |
| h3 `weighted` | 9 | 149 | 20 | 263 | 626 | 1 507 | 45 486 |
| h4 `rooks` (section 1.3) | 13 | 134 | 1 707 | 23 778 | 6 183 | – | – |
| h4 `rooks` + tie-break (section 1.3) | 8 | 100 | 18 | 90 | 270 | 726 | 18 164 |

"–" means not solved in 20 s. The longest solved runs take 1.5 s (h1, N = 20), 1.8 s (h3, N = 40) and 1.1 s (h4 + tie-break, N = 40). The program also prints the generated nodes and the largest frontier: for `zero` the frontier reaches 1.3 million nodes on N = 16, for all others it stays below 500.

What the results show:

- `zero`: f = g, so all nodes of depth k are expanded before depth k+1. This is breadth-first search, the frontier grows to more than a million nodes and N = 16 is already out of reach.
- h1 is admissible (it is exactly h\* on every state that can be completed), but f = k + (N − k) = N for every node. It gives no information at all; the order is decided only by the tie-breaking rule, so A\* behaves like depth-first search.
- h2 returns the same numbers as h1 except for dead ends it can see. On the larger boards this alone removes more than half of the expansions.
- h3 is by far the fastest of the three: 263 expansions instead of 112 152 for N = 20, and it is the only one that solves N = 30 and N = 40. But on every unfinished state that can be completed h3 ≥ 2·(N − k) > N − k = h\*, so it overestimates and is not admissible. Here it still returns a correct placement because every solution costs N, but the guarantee of A\* is lost.

### 1.3 Admissible heuristic (Propozoni një "admissible" heuristic)

The results of 1.2 say three things:

1. On a state that can be completed the true cost is exactly N − k. An admissible heuristic can never return more than that, so the "2·" of h3 has to go.
2. The only way an admissible heuristic can be better than h1 is to recognise more dead ends (states with h\* = ∞). h2 does this for single rows and already halves the search.
3. The information that makes h3 fast (how many free squares are left) is useful, but it has to stay out of h.

The proposed heuristic comes from a relaxed problem, as in the lecture: drop the diagonal rule between the queens that are still missing. They only need different rows and different columns on their free squares (a "blocked N-rooks" problem). This relaxed problem is solved exactly with bipartite matching between the remaining rows and the columns:

```
h4(n) = N − k   if every remaining row can get its own column among its free squares
h4(n) = ∞       otherwise
```

In the code this is `h_rooks` (augmenting paths, about 15 lines).

- Admissible: every real completion of n is also a solution of the relaxed problem. If the relaxed problem has no solution, n has none (h\* = ∞). Otherwise h4 = N − k ≤ h\*.
- Consistent: a child has one queen more, so h4(child) is N − k − 1 or ∞, and h4(n) ≤ 1 + h4(child). If n has no matching, no child has one.
- It dominates the other two admissible heuristics: a row without free squares has no matching, so h4 ≥ h2 ≥ h1 on every state, i.e. h4 = max(h1, h2, h4).

`--admissible` checks this on every state of the search tree by computing h\* with a full search:

```
$ python blocked_queens.py instances/n12.txt --admissible
instances/n12.txt: 227404 states, 14904 can still reach a solution, 212500 are dead ends
heuristic         h > h*   dead ends found
queens_left            0          0 (  0%)
free_rows              0     145141 ( 68%)
weighted           13069     145141 ( 68%)
rooks                  0     172325 ( 81%)
```

`h > h*` counts the states where the heuristic overestimates. It is 0 for h1, h2 and h4 on all boards. h3 overestimates on almost every state that can be completed.

To keep the speed of h3, its information is used only for tie-breaking: among nodes with the same f and the same depth, the one with more free squares is expanded first (`--tie`). This does not change h, so the heuristic stays admissible. The results are in the table above in the rows `rooks` and `rooks+tie`: `rooks` alone needs about half the expansions of h2, and `rooks+tie` needs fewer expansions than h3 on every instance and also solves N = 30 and N = 40.

`instances/n10_unsolvable.txt` has no solution. A\* proves it by emptying the frontier: 409 expansions with h1, 91 with h2 and 29 with h4.

## 2. SAT problem – seating 100 guests

100 guests sit at 10 tables with 10 chairs each. Given are the pairs that cannot sit at the same table, the guests that must sit at the same table, and for each guest the gender. At a table the number of men and women may differ by at most 3.

### 2.1 Variables

One Boolean variable for every guest g and table t:

```
x(g,t) = true   ⇔   guest g sits at table t        g = 1..100, t = 1..10
```

That is 1000 variables. In the DIMACS file x(g,t) has the number 10·(g − 1) + t.

### 2.2 The formula (Të definohet SAT formula)

The formula is a conjunction of six groups of clauses, F = F1 ∧ F2 ∧ F3 ∧ F4 ∧ F5 ∧ F6, all in CNF.

**F1 – every guest sits at some table** (100 clauses)

```
for every guest g:      x(g,1) ∨ x(g,2) ∨ ... ∨ x(g,10)
```

**F2 – no guest sits at two tables** (100 · 45 = 4500 clauses)

```
for every guest g and tables t < u:      ¬x(g,t) ∨ ¬x(g,u)
```

**F3 – at most 10 guests per table**

```
for every table t:      AtMost10( x(1,t), x(2,t), ..., x(100,t) )
```

Together with F1 and F2 every table then has exactly 10 guests (100 guests, 10 tables, none with more than 10).

**F4 – guests who cannot sit together** (10 clauses per pair)

```
for every pair (a,b) of the list and every table t:      ¬x(a,t) ∨ ¬x(b,t)
```

**F5 – guests who must sit together** (20 clauses per pair)

```
for every pair (a,b) of the list and every table t:      (¬x(a,t) ∨ x(b,t)) ∧ (x(a,t) ∨ ¬x(b,t))
```

This is x(a,t) ⇔ x(b,t). A group of three or more guests is written as a chain of pairs.

**F6 – gender difference at most 3**

A full table has men + women = 10, so |men − women| ≤ 3 means that the number of men is 4, 5 or 6 (the difference is always even). This is the same as "at most 6 men and at most 6 women":

```
for every table t:      AtMost6( x(g,t) for all men g )  ∧  AtMost6( x(g,t) for all women g )
```

**AtMost k in CNF.** Written directly, "at most 10 of 100" needs one clause for every group of 11 guests, which is C(100,11) ≈ 1.4 · 10^14 clauses. The formula uses the sequential counter encoding (Sinz, 2005) instead. For the literals x1..xn it adds new variables s(i,j), i = 1..n−1, j = 1..k, with the meaning "at least j of x1..xi are true":

```
¬x1 ∨ s(1,1)
¬s(1,j)                                 for 1 < j ≤ k
for 1 < i < n:
    ¬xi ∨ s(i,1)
    ¬s(i−1,1) ∨ s(i,1)
    ¬xi ∨ ¬s(i−1,j−1) ∨ s(i,j)          for 1 < j ≤ k
    ¬s(i−1,j) ∨ s(i,j)                  for 1 < j ≤ k
    ¬xi ∨ ¬s(i−1,k)
¬xn ∨ ¬s(n−1,k)
```

The clause `¬xi ∨ ¬s(i−1,k)` is the one that forbids a (k+1)-th true literal. This needs (n − 1)·k new variables and 2nk + n − 3k − 1 clauses: 2069 clauses for one table in F3 instead of 10^14. `check_encoding.py` tests the encoding against all assignments for n ≤ 8.

### 2.3 Program and result

`seating_sat.py` reads the instance, builds F (`build_formula`), writes it in DIMACS format (`seating.cnf`) and gives it to a SAT solver from PySAT (CaDiCaL by default). The model is decoded back to tables and checked against the original rules without using the formula (`check`).

The instance `guests.txt` has 100 guests M1..M100 (49 men, 51 women), 200 pairs that cannot sit together and 15 groups that must sit together. It was made by `make_instance.py` around a hidden valid seating, so it is satisfiable.

```
$ python seating_sat.py
guests.txt: 100 guests (49 men, 51 women), 200 apart pairs, 15 together groups

formula: 16780 variables (1000 seat variables + 15780 counter variables), 40290 clauses
  guest at some table         100
  guest at one table only    4500
  at most 10 per table      20690
  cannot sit together        2000
  must sit together           380
  gender balance            12620
written to seating.cnf

cadical153: SATISFIABLE in 0.257 s
table  1 (6 men, 4 women): M32 M33 M34 M37 M38 M42 M43 M53 M76 M83
table  2 (4 men, 6 women): M54 M57 M58 M61 M62 M63 M65 M72 M86 M90
...
table 10 (5 men, 5 women): M17 M36 M45 M52 M64 M67 M68 M70 M81 M99

check: all constraints hold
```

`guests_unsat.txt` is the same instance with one more line: 7 men who must sit at the same table. A table can have at most 6 men, so the solver answers `UNSATISFIABLE`.

## 3. Killer Sudoku – Constraint Programming

Killer Sudoku is a 9×9 Sudoku without given digits. Instead the grid is divided into cages; every cage has a sum, and a digit may not repeat inside a cage. The normal Sudoku rules still hold.

### 3.1 The CSP model

| | |
|---|---|
| Variables | X(r,c) for every cell, r, c = 1..9 – 81 variables |
| Domain | {1, ..., 9} for every variable |
| Constraints | AllDifferent for each of the 9 rows, 9 columns and 9 boxes (27 constraints) |
| | for every cage: sum of its cells = cage sum, and AllDifferent on its cells |

There is no objective function, every assignment that satisfies all constraints is a solution. The size of the search space is 9^81 ≈ 2 · 10^77 complete assignments.

In `killer_sudoku.py` the model is exactly these lines (`build_model`):

```python
x = [[model.new_int_var(1, 9, f"x{r + 1}{c + 1}") for c in range(9)] for r in range(9)]
for i in range(9):
    model.add_all_different(x[i])                               # row
    model.add_all_different([x[r][i] for r in range(9)])        # column
# ... the nine 3x3 boxes ...
for total, cells in cages:
    cage = [x[r][c] for r, c in cells]
    model.add(sum(cage) == total)
    model.add_all_different(cage)
```

### 3.2 Solving

The model is solved with OR-Tools CP-SAT. A CP solver does not try all values: every constraint removes values from the domains that cannot be part of a solution (propagation, e.g. a cage of two cells with sum 3 can only hold 1 and 2), and only when nothing more can be removed the solver picks a variable, tries a value and backtracks if a domain becomes empty.

A puzzle file has one cage per line: the sum and then the cells as row-column digits (`3 11 12` is a cage with sum 3 on the first two cells of row 1). `puzzles/wikipedia.txt` is the example puzzle of the Wikipedia article on Killer sudoku; the other three were made with `generate.py`.

```
$ python killer_sudoku.py
puzzles/wikipedia.txt: 29 cages, sizes 2-4
2 1 5 | 6 4 7 | 3 9 8
3 6 8 | 9 5 2 | 1 7 4
7 9 4 | 3 8 1 | 6 5 2
------+-------+------
5 8 6 | 2 7 4 | 9 3 1
1 4 2 | 5 9 3 | 8 6 7
9 7 3 | 8 1 6 | 4 2 5
------+-------+------
8 2 1 | 7 3 9 | 5 4 6
6 5 9 | 4 2 8 | 7 1 3
4 3 7 | 1 6 5 | 2 8 9

valid     : True
time      : 0.012 s
branches  : 0
conflicts : 0
```

| Puzzle | Cages | Cage sizes | Branches | Conflicts | Time | Unique |
|---|---|---|---|---|---|---|
| wikipedia.txt | 29 | 2-4 | 0 | 0 | 0.01 s | yes |
| easy.txt | 45 | 1-3 | 0 | 0 | 0.01 s | yes |
| medium.txt | 30 | 2-5 | 551 | 39 | 0.05 s | yes |
| hard.txt | 24 | 2-6 | 9987 | 705 | 0.08 s | yes |

The first two are solved by propagation alone (0 branches). The solver runs several search workers in parallel, so the number of branches changes a little from run to run. `--unique` asks the solver for a second solution to check that the puzzle has exactly one.

### 3.3 Generator

`generate.py` takes a solved grid (the base pattern with shuffled rows, columns and digits), grows random cages on it (a cage never contains the same digit twice), and keeps the puzzle only if the CP model has exactly one solution. The level sets the cage sizes the generator aims for: easy 1-3 cells, medium 2-4, hard 2-5 (a leftover cell can make a cage one cell bigger). Bigger cages give less information, so the solver has to search more.

## 4. Torso Decompositions – metaheuristics

Challenge 1 of SpOC 3 (ESA, GECCO 2024). Given is an undirected graph with n vertices. A solution is a decision vector `[p1, ..., pn, t]`: a permutation of the vertices and a threshold t.

- The permutation orients every edge from the earlier to the later vertex. Going left to right, whenever a vertex has two later neighbours that are not connected, an edge between them is added (fill-in).
- The last n − t vertices are the torso. Its **size** is n − t, its **width** is the largest number of later neighbours (out-degree) of a torso vertex, counting the added edges.
- Two objectives: size as large as possible (t small) and width as small as possible. Up to 20 decision vectors are submitted and scored by the hypervolume of their (t, width) points. If an out-degree anywhere in the permutation is above 500, the challenge scores the vector with width 501; here such permutations are simply rejected.

The three graphs of the challenge are in `data/`:

| Graph | Vertices | Edges | Max degree |
|---|---|---|---|
| easy.gr | 1357 | 2280 | 7 |
| medium.gr | 1399 | 13 799 | 92 |
| hard.gr | 2426 | 253 895 | 538 |

### 4.1 Representation and evaluation function

**Solution.** A permutation of the vertices (a Python list). The threshold t is not searched: one permutation is evaluated for all t at once.

**Evaluation.** `degrees(perm, adj)` in `torso.py` does the fill-in exactly as described above and returns the out-degree of every position. The graph is stored as one bitmask per vertex, so "connect all later neighbours of u" is one OR per neighbour. For the example of the challenge page (`data/example.gr`, permutation 0 1 2 4 5 3 6 8 9 7) it returns 2 2 2 3 2 2 2 2 1 0, so t = 6 gives width 2 as stated there.

For a threshold t the width is max(deg[t:]). Going from t = 0 to n − 1 this gives the whole front of a permutation, e.g. (0,3) (4,2) (8,1) (9,0) for the example. The value of a permutation is the hypervolume of this front with respect to the reference point (n, n):

```
score(perm) = n·n − Σ over t of max(deg[t:])            (larger is better)
```

The challenge text does not give the reference point; (n, n) is the worst value of both objectives and is what public re-implementations of the evaluation use. The challenge score is the negative hypervolume of the best 20 points; `best_points` picks them with dynamic programming.

### 4.2 Initial solutions

Three greedy orderings are used as starting points (`starting_solutions` in `search.py`):

- **min-degree**: always eliminate a vertex that has the fewest neighbours left. This is the classic heuristic for elimination orderings; it aims at a small width for the whole graph (t = 0).
- **min-fill**: among the 8 vertices with the smallest degree, eliminate the one whose elimination adds the fewest new edges (fill-in). The first run is deterministic, two more break ties at random; the best of the three is kept (`--fill-runs`).
- **reverse BFS**: breadth-first search from a root, then the order is reversed, so the vertices far from the root come first. 30 random roots are tried and the best is kept.

**Reordering.** After the fill-in every vertex has a parent: its first later neighbour. Any order in which every vertex still comes before its parent creates exactly the same edges and the same out-degrees. `reorder` uses this freedom: it rebuilds the permutation from the back and always takes the available vertex with the smallest out-degree. Small out-degrees end up at the back (in the torso), large ones at the front, and for a fixed fill-in this is the best possible front. Every solution, also every neighbour in the search, is put into this order before it is scored.

| Graph | min-degree | min-fill | reverse BFS |
|---|---:|---:|---:|
| easy | 1 814 524 (width 20) | 1 814 622 (width 20) | **1 829 419** (width 16) |
| medium | 1 601 757 (width 285) | 1 625 538 (width 279) | **1 633 484** (width 341) |
| hard | 4 833 252 | **5 446 065** | 4 817 114 |

(hypervolume of the whole front of one ordering, width = width for t = 0). Min-fill is the best start on hard by a large margin; reverse BFS is best on easy and medium.

### 4.3 Neighbourhood

A neighbour is made by moving one vertex to another position (`move`, `neighbour`):

- 50 %: a vertex that decides the width for some t (a corner of the front) is moved to the very front,
- 25 %: such a vertex is moved to a random earlier position,
- 25 %: a random vertex is moved to a random position.

A vertex at the front is eliminated before all others, so it is outside the torso for every t > 0. Moves that create an out-degree above 500 are rejected.

### 4.4 Simulated annealing

`simulated_annealing` is the algorithm from the lecture:

```
current = initial solution, T = T_start
repeat for the given number of iterations:
    new = random neighbour of current
    delta = score(new) − score(current)
    if delta ≥ 0:   current = new
    else:           current = new with probability e^(delta / T)
    T = r · T
return the best solution seen
```

| Question from the lecture | Answer here |
|---|---|
| What is a solution? | a permutation of the vertices (in the best order for its fill-in) |
| What are the neighbours? | one vertex moved to another position |
| What is the cost? | hypervolume of the whole front, n·n − Σ max(deg[t:]) |
| Initial solution | min-degree, min-fill and reverse BFS (one run from each) |
| Initial temperature | T_start = n / 20 (a loss of n is one unit of width over the whole range of t) |
| Cooling | geometric, T = r·T after every iteration, r chosen so that T ends at T_end = 1 |
| Termination | fixed number of iterations |

The points of the three final fronts are put together and the best 20 are written as decision vectors (each point with the permutation it came from). `--method hc` (or `--hill-climbing`) sets the temperature practically to 0, so only moves that are not worse are accepted.

### 4.5 Tabu search

`tabu_search` (`--method tabu`) follows the procedure of the lecture:

```
current = initial solution, best = current
repeat for the given number of iterations:
    look at K candidate moves of current (sampled with move())
    take the best one that is not tabu – also if it is worse than current
    a tabu move is allowed only if it gives a new best solution (aspiration criterion)
    the moved vertex becomes tabu for the next `tenure` iterations
    if the new current is better than best: best = current
return best
```

| Question from the lecture | Answer here |
|---|---|
| Neighbourhood | the whole neighbourhood has n·n moves, so K = 20 random moves are looked at per iteration (candidate list) |
| Memory | recency-based: the vertex that was just moved may not be moved again for 10 iterations (`--tenure`) |
| Aspiration | a tabu move is accepted if it is better than the best solution so far |
| Termination | fixed number of iterations |

Because every iteration evaluates K = 20 neighbours, 50 tabu iterations cost the same as 1000 iterations of simulated annealing; the results below use this equal budget.

### 4.6 Neuroevolution

This metaheuristic does not change the permutation directly. It evolves a small **neural network** that decides the order, and the weights of the network are found with an **evolutionary algorithm** (neuroevolution, `neuroevolution.py`). The idea is the same as in the best entries of the challenge leaderboard: search the space of ordering rules instead of the space of orderings.

**Features.** For every vertex v, `features()` computes 9 numbers, each standardised to mean 0 and standard deviation 1:

| Feature | Meaning |
|---|---|
| degree | number of neighbours |
| neighbour degree | average degree of the neighbours |
| core number | largest k so that v is in the k-core (vertices left after repeatedly removing vertices with degree < k) |
| clustering | share of pairs of neighbours that are connected |
| distance | BFS distance from a vertex at the border of the graph |
| fiedler | value of v in the second eigenvector of the graph Laplacian (spectral position) |
| min-degree rank | position of v in the min-degree ordering |
| min-fill rank | position of v in the min-fill ordering |
| reverse BFS rank | position of v in the best reverse BFS ordering |

**Network.** `priority(v) = x·a + tanh(x·W1 + b1)·w2`: a linear part plus one hidden layer with 8 neurons, 97 weights in total. The vertices are eliminated in order of increasing priority, the ordering is reordered (4.2) and scored with the hypervolume. Ties are broken by vertex number, so a network always gives the same ordering.

**Evolution strategy** (`evolve`), a (μ + λ) scheme:

```
population = [min-degree network, min-fill network, reverse BFS network, 17 random networks]
repeat for G generations:
    evaluate every network (hypervolume of its ordering, -1 if the width limit is broken)
    parents = the 5 best (they also survive to the next generation)
    15 children: uniform crossover of two random parents + Gaussian mutation N(0, sigma)
    sigma = 0.97 * sigma
```

| Question from the lecture | Answer here |
|---|---|
| What is a solution? | the 97 weights of the network (the ordering is computed from them) |
| How are new solutions made? | crossover of two parents and mutation of every weight |
| What is the fitness? | hypervolume of the whole front of the ordering, as in 4.1 |
| Initial population | three networks that reproduce the greedy orderings exactly (weight 1 on their rank feature, all other weights 0), the rest random N(0, 0.5) |
| Selection | the 5 best of parents and children together (elitism, so the best never gets worse) |
| Termination | fixed number of generations (default 40) |

Seeding with the greedy orderings means the evolution can only get better than them. The fronts of all evaluated networks are collected.

**Hybrid** (`--polish N`): the best ordering of the network is the starting solution of N iterations of simulated annealing (4.4). The two methods complement each other: the network finds a good overall structure ("which kind of vertex goes first"), simulated annealing then fixes single vertices. On hard the network improves the min-fill seed from 5 446 065 to 5 462 031, the following 1000 iterations of simulated annealing to 5 470 828.

### 4.7 SMS-EMOA (multi-objective evolutionary algorithm)

The problem has two objectives and is scored by hypervolume, so a multi-objective evolutionary algorithm that selects by hypervolume fits it directly. `moea.py` implements SMS-EMOA (Beume, Naujoks, Emmerich 2007), adapted to this problem:

- An individual is a permutation. One permutation already gives a whole front, width(t) for every t, so the population is judged by the **union** of all fronts: at every t the best width of all individuals counts. Its hypervolume is n·n − Σ over t of min over individuals of width(t).
- The **contribution** of an individual is the hypervolume that would be lost without it: the sum over the t where it alone has the best width of (second best width − its width).

```
population = min-degree, min-fill and 18 more min-fill / reverse BFS orderings
repeat for E evaluations (steady state, one child per step):
    choose parents by binary tournament on the contribution
    child = order crossover (OX) of two parents      (probability 0.5)
          or one move (4.3) of one parent             (otherwise)
    add the child, remove the individual with the smallest contribution
    (on a tie the child is removed, so it has to add something to stay)
return the best 20 points of all fronts that were accepted
```

**Order crossover (OX)**: a random slice of the first parent stays at its positions, the remaining vertices are filled in in the order of the second parent, so the child is again a permutation.

NSGA-II would be the other standard choice. It ranks single (t, width) points by non-domination and crowding distance; here one permutation already gives all points, so selecting by hypervolume contribution (SMS-EMOA) is the better fit and optimises the score of the challenge directly.

### 4.8 Results

Every method was run with seed 1 and about the same number of evaluated orderings:

| Method | Command | Evaluations | Time on hard |
|---|---|---:|---:|
| Simulated annealing | `python search.py data/<g>.gr --iterations 1000` | 3 × 1000 | 251 s |
| Hill climbing | `python search.py data/<g>.gr --iterations 1000 --method hc` | 3 × 1000 | 234 s |
| Tabu search | `python search.py data/<g>.gr --iterations 50 --method tabu` | 3 × 50 × 20 | 236 s |
| Neuroevolution + SA | `python neuroevolution.py data/<g>.gr --polish 1000` | 620 + 1000 | 128 s |
| SMS-EMOA | `python moea.py data/<g>.gr --evaluations 2000` | 2000 | 164 s |

On easy every run takes about 10 s, on medium 50-100 s (fast desktop; on a laptop expect 2-4x more).

Final answer, hypervolume of the best 20 points (larger is better; the challenge score is the negative of this number):

| Method | easy | medium | hard |
|---|---:|---:|---:|
| best greedy start alone | 1 829 419 | 1 633 484 | 5 446 065 |
| Simulated annealing | 1 829 419 | 1 672 129 | 5 444 961 |
| Hill climbing | 1 829 419 | 1 672 151 | 5 444 831 |
| Tabu search | 1 829 419 | 1 676 076 | 5 433 054 |
| Neuroevolution + SA (hybrid) | 1 829 419 | 1 681 993 | **5 459 509** |
| SMS-EMOA | 1 829 419 | **1 689 565** | 5 453 045 |
| upper bound (4.9) | 1 841 446 | 1 956 441 | 5 754 421 |

(The "best greedy start" row is the whole front of one ordering; the other rows combine several fronts, which is why on easy and medium they are above the start even where the search itself gained little.)

Before min-fill was added, the best results were 1 672 290 on medium and 5 417 598 on hard (neuroevolution). With min-fill as a start and the new methods: medium **1 689 565** (+17 275), hard **5 459 509** (+41 911).

Per start (hypervolume of one front after the search, same runs):

| Graph | Start | Initial | SA | HC | Tabu |
|---|---|---:|---:|---:|---:|
| medium | min-degree | 1 601 757 | 1 603 877 | 1 605 291 | 1 604 069 |
| | min-fill | 1 625 538 | 1 625 897 | 1 625 907 | 1 629 652 |
| | reverse BFS | 1 633 484 | 1 635 725 | 1 635 745 | 1 635 640 |
| hard | min-degree | 4 833 252 | 5 351 603 | 5 339 707 | 4 929 552 |
| | min-fill | 5 446 065 | 5 456 059 | 5 457 549 | 5 449 416 |
| | reverse BFS | 4 817 114 | 5 128 870 | 5 131 908 | 4 881 645 |

```
$ python moea.py data/medium.gr --evaluations 2000
...
evaluation  population HV  accepted
         0        1673645         0
       200        1677539         4
      1000        1691495        61
      2000        1692764       106

population hypervolume 1673645 -> 1692764, time 80.9 s
hypervolume = 1689565  (86.33% of n*n), challenge score = -1689565
```

What the results show:

- **Min-fill** is the most useful change. On hard it is better than everything we had before, even without any search (5 446 065 against 5 417 598 for the old best). On medium it gives the best width for t = 0 (279; tabu search from min-fill reaches 270).
- **easy**: every method ends at 1 829 419, the reverse BFS ordering. It is 0.65 % below the upper bound, and no move of a single vertex improves it.
- **medium**: the methods that work with several solutions are clearly best: SMS-EMOA (+17 000 over simulated annealing), then neuroevolution + SA. The three starts are good for different t (min-fill for small t, reverse BFS for large t), and the population methods combine these strengths.
- **hard**: the hybrid neuroevolution + simulated annealing is best. Simulated annealing and hill climbing are close (the min-fill start is already very good). Tabu search is weaker here with the same budget: it spends 20 evaluations per step and makes only 50 steps from each start, while simulated annealing makes 1000 – on hard, where many small improving moves exist, more steps are worth more than a careful choice of each step.
- **Simulated annealing against hill climbing**: almost the same on all graphs. Accepting worse moves only helps where the search gets stuck immediately (easy, min-degree start: +224 against +10).
- **The 20-point limit** costs something: the population of SMS-EMOA covers 5 470 216 on hard, but the best 20 points of it only 5 453 045.

### 4.9 Upper bound

To know how far the results are from the optimum, the hypervolume is bounded from above. The width of an ordering for t = 0 is at least the treewidth tw(G) of the graph, and leaving t vertices out of the torso lowers the treewidth by at most t, so width(t) ≥ tw(G) − t. Treewidth is NP-hard to compute, but the degeneracy L (the largest core number) is a lower bound for it. The best possible front is then (t, max(L − t, 0)), and the best 20 points of it give the upper bound:

| Graph | n·n | L | Upper bound | Best result | Gap |
|---|---:|---:|---:|---:|---:|
| easy | 1 841 449 | 2 | 1 841 446 | 1 829 419 | 0.65 % |
| medium | 1 957 201 | 38 | 1 956 441 | 1 689 565 | 13.6 % |
| hard | 5 885 476 | 499 | 5 754 421 | 5 459 509 | 5.1 % |

On hard the graph contains a clique of 500 vertices, so tw ≥ 499 is tight and the gap of 5.1 % is real room for improvement. On medium the bound is weak (L = 38, while every ordering found has a width of 270 or more for t = 0), so most of the 13.6 % is probably the bound and not the solution.

`--output file.json` writes the decision vectors in the submission format of the challenge (all three programs).

## Files

```
01_blocked_queens/
    blocked_queens.py     A*, the heuristics, comparison and admissibility check
    make_instance.py      random instances
    instances/            the example of the benchmark page and generated boards
02_sat_seating/
    seating_sat.py        builds the CNF formula, DIMACS output, PySAT solver, check
    check_encoding.py     test of the at-most-k encoding
    make_instance.py      random instance
    guests.txt            example instance (satisfiable)
    guests_unsat.txt      the same with a contradiction
03_killer_sudoku/
    killer_sudoku.py      CP-SAT model and solver
    generate.py           puzzle generator
    puzzles/              Wikipedia example and three generated puzzles
04_torso_decompositions/
    torso.py              graph, fill-in, front, hypervolume, submission file
    search.py             initial solutions (min-degree, min-fill, reverse BFS), reordering,
                          simulated annealing, hill climbing, tabu search
    neuroevolution.py     vertex features, neural network, evolution strategy, hybrid with SA
    moea.py               SMS-EMOA: hypervolume contribution, order crossover
    data/                 the three graphs of the challenge and the small example
requirements.txt
```

## Literature

- S. Russell, P. Norvig: *Artificial Intelligence: A Modern Approach*, chapters 3 (A\*, heuristics, relaxed problems), 4 (local search), 6 (CSP), 7 (SAT).
- Lecture slides *Problem Solving and Search in Artificial Intelligence* (N. Musliu, TU Wien): informed search, constraint satisfaction, simulated annealing, tabu search.
- Blocked N-Queens: benchmark description of the ASP competition (G. Namasivayam, M. Truszczyński), https://dtai.cs.kuleuven.be/events/ASP-competition/Benchmarks/BlockedQueens.shtml and CSPLib problem 080, https://www.csplib.org/Problems/prob080
- C. Sinz: *Towards an Optimal CNF Encoding of Boolean Cardinality Constraints*, CP 2005 (sequential counter).
- PySAT, https://pysathq.github.io – OR-Tools CP-SAT, https://developers.google.com/optimization/cp
- Killer Sudoku rules: https://sudoku.com/killer and https://en.wikipedia.org/wiki/Killer_sudoku
- Torso Decompositions: https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About and https://github.com/esa/SpOC3 (problem text and the graphs in `data/`, GPL-3.0).
- Z. Michalewicz, D. Fogel: *How to Solve It: Modern Heuristics* (simulated annealing, evolutionary algorithms).
- N. Beume, B. Naujoks, M. Emmerich: *SMS-EMOA: Multiobjective selection based on dominated hypervolume*, European Journal of Operational Research 181(3), 2007.
- K. Deb et al.: *A fast and elitist multiobjective genetic algorithm: NSGA-II*, IEEE Transactions on Evolutionary Computation 6(2), 2002.
- F. Glover: *Tabu Search – Part I*, ORSA Journal on Computing 1(3), 1989.
- K. O. Stanley, J. Clune, J. Lehman, R. Miikkulainen: *Designing neural networks through neuroevolution*, Nature Machine Intelligence 1, 2019.
