"""WEB4-005. Full-feedback routing of fixed binary predictions."""
import csv
from itertools import combinations
from pathlib import Path

import numpy as np

PAIRS = np.array(list(combinations(range(4), 2)))
TRAIN, TEST, SEEDS = 256, 512, 40
SCENARIOS = ("stable", "switch", "independent", "offline")
METHODS = ("fixed_pair", "frozen_graph", "individual", "graph", "all_available")


def generate(seed, scenario):
    """Freeze the task stream and predictions before selecting any pair."""
    if scenario not in SCENARIOS:
        raise ValueError(scenario)
    rng = np.random.default_rng(seed)
    n = TRAIN + TEST
    context = rng.integers(0, 2, n)
    truth = rng.integers(0, 2, n)
    shared = rng.random((n, 1))
    noise = rng.random((n, 4))
    use_shared = rng.random((n, 4)) < 0.85
    specialist = 2 + context
    if scenario == "switch":
        specialist[TRAIN:] = 5 - specialist[TRAIN:]
    use_shared[np.arange(n), specialist] = False
    if scenario == "independent":
        use_shared[:] = False
    errors = np.where(use_shared, shared, noise) < [0.20, 0.20, 0.23, 0.23]
    predictions = np.logical_xor(errors, truth[:, None]).astype(float)
    if scenario == "offline":
        predictions[TRAIN:, 0] = np.nan
    for a in (context, predictions, truth):
        a.setflags(write=False)
    return context, predictions, truth


def losses(predictions, truth):
    return ((predictions - truth[:, None]) ** 2,
            (predictions[:, PAIRS].mean(axis=2) - truth[:, None]) ** 2)


def prior_costs(costs, context, decay=0.95):
    """Only verified losses from earlier rows in the same context are visible."""
    before = np.empty_like(costs, dtype=float)
    for label in np.unique(context):
        state = np.full(costs.shape[1], 0.25)
        for t in np.flatnonzero(context == label):
            before[t] = state
            known = np.isfinite(costs[t])
            state[known] += (1 - decay) * (costs[t, known] - state[known])
    return before


def choose(costs, available):
    valid = available[:, PAIRS].all(axis=2)
    if not valid.any(axis=1).all():
        raise ValueError("two available models required")
    return np.where(valid, costs, np.inf).argmin(axis=1)


def route(context, predictions, truth):
    nodes, edges = losses(predictions, truth)
    available = np.isfinite(predictions)
    fixed = edges[:TRAIN].mean(axis=0)
    frozen = np.stack([edges[:TRAIN][context[:TRAIN] == k].mean(axis=0)
                       for k in (0, 1)])
    routes = {
        "fixed_pair": choose(fixed, available),
        "frozen_graph": choose(frozen[context], available),
        "individual": choose(prior_costs(nodes, context)[:, PAIRS].mean(axis=2), available),
        "graph": choose(prior_costs(edges, context), available),
    }
    return {name: index[TRAIN:] for name, index in routes.items()}


def evaluate(seed, scenario):
    context, pred, truth = generate(seed, scenario)
    routes = route(context, pred, truth)
    test = np.arange(TRAIN, TRAIN + TEST)
    costs = losses(pred, truth)[1]
    result = {name: costs[test, pair].mean() for name, pair in routes.items()}
    result["all_available"] = ((np.nanmean(pred[test], axis=1) - truth[test]) ** 2).mean()
    chosen = costs[test, routes["graph"]]
    result["first64"] = chosen[:64].mean()
    result["last64"] = chosen[-64:].mean()
    return result


def report(path):
    columns = (*METHODS, "first64", "last64")
    with Path(path).open("w", newline="", encoding="utf-8") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow(["scenario", "seed", *columns])
        for scenario in SCENARIOS:
            rows = []
            for seed in range(SEEDS):
                result = evaluate(seed, scenario)
                row = [result[m] for m in columns]
                rows.append(row)
                out.writerow([scenario, seed, *(f"{x:.9f}" for x in row)])
            values = np.array(rows)
            print(scenario, dict(zip(columns, values.mean(axis=0).round(6).tolist())))
            for i, method in enumerate(METHODS):
                if method == "graph":
                    continue
                delta = values[:, i] - values[:, METHODS.index("graph")]
                half = 2.023 * delta.std(ddof=1) / np.sqrt(SEEDS)
                print(f"  {method}: {delta.mean():+.5f} +/- {half:.5f}")


if __name__ == "__main__":
    report(Path(__file__).with_name("results.csv"))
