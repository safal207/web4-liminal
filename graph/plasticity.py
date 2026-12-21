"""WEB4-006: per-edge change detection using only earlier observations."""
import csv
from pathlib import Path

import numpy as np

from experiment import PAIRS, SCENARIOS, TRAIN, TEST, generate, losses

GROUPS = {"original": range(40), "fresh": range(1000, 1080)}
METHODS = ("local", "shared", "slow", "web4_005", "frozen", "all_available")


def rates(disagreement):
    """Rows are chronological within a context. Columns are independent edges."""
    n, width = disagreement.shape
    result = np.full((n, width), .01)
    for j in range(width):
        seen = np.flatnonzero(np.isfinite(disagreement[:, j]))
        if len(seen) <= 80:
            continue
        sums = np.r_[0., disagreement[seen, j].cumsum()]
        recent = (sums[80:-1] - sums[64:-17]) / 16
        earlier = (sums[64:-17] - sums[:-81]) / 64
        result[seen[80:], j] = np.where(abs(recent - earlier) >= .20, .15, .01)
    return result


def scores(context, pred, truth):
    """Return scores before each update. All six pairs receive full feedback."""
    costs = losses(pred, truth)[1]
    gap = abs(pred[:, PAIRS[:, 0]] - pred[:, PAIRS[:, 1]])
    prior = np.empty((len(pred), 4, len(PAIRS)))
    for k in np.unique(context):
        times = np.flatnonzero(context == k)
        speed = rates(gap[times])
        memory = np.full((4, len(PAIRS)), .25)
        for t, local in zip(times, speed):
            prior[t] = memory
            valid = np.isfinite(costs[t])
            if not valid.any():
                continue
            alpha = np.full_like(memory, .01)
            alpha[0] = local
            alpha[1] = local[valid].mean()
            alpha[3] = 1 - .95
            memory[:, valid] += alpha[:, valid] * (costs[t, valid] - memory[:, valid])
    return prior


def evaluate(seed, scenario):
    ctx, pred, truth = generate(seed, scenario)
    costs = losses(pred, truth)[1]
    frozen = np.stack([costs[:TRAIN][ctx[:TRAIN] == k].mean(0) for k in (0, 1)])
    prior = scores(ctx, pred, truth)[TRAIN:]
    candidates = np.concatenate([prior, frozen[ctx[TRAIN:], None, :]], axis=1)
    valid = np.isfinite(pred[TRAIN:, PAIRS]).all(axis=2)
    if not valid.any(axis=1).all():
        raise ValueError("two models required")
    choices = np.where(valid[:, None, :], candidates, np.inf).argmin(axis=2)
    selected = costs[TRAIN:][np.arange(TEST)[:, None], choices]
    ensemble = (np.nanmean(pred[TRAIN:], axis=1) - truth[TRAIN:]) ** 2
    return np.r_[selected.mean(axis=0), ensemble.mean()]


def report():
    path = Path(__file__).with_name("plasticity.csv")
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["group", "scenario", "method", "brier", "gain_vs_method",
                         "delta_low", "delta_high", "wins", "seeds"])
        for group, seeds in GROUPS.items():
            for scenario in SCENARIOS:
                rows = np.stack([evaluate(s, scenario) for s in seeds])
                for i, method in enumerate(METHODS):
                    delta = rows[:, i] - rows[:, 0]
                    critical = 2.023 if len(seeds) == 40 else 1.991
                    radius = critical * delta.std(ddof=1) / np.sqrt(len(seeds))
                    mean = rows[:, i].mean()
                    values = (mean, delta.mean() / mean, delta.mean() - radius,
                              delta.mean() + radius)
                    writer.writerow([group, scenario, method, *(f"{v:.8f}" for v in values),
                                     int((delta > 0).sum()), len(seeds)])




def activation(scenario):
    """Exploratory diagnostic on four edges whose correlations can switch."""
    fractions = []
    for seed in GROUPS["fresh"]:
        ctx, pred, _ = generate(seed, scenario)
        gap = abs(pred[:, PAIRS[:, 0]] - pred[:, PAIRS[:, 1]])
        for label in (0, 1):
            start = (ctx[:TRAIN] == label).sum()
            window = rates(gap[ctx == label])[start:start + 32, [1, 2, 3, 4]]
            fractions.append((window == .15).mean())
    return np.mean(fractions)

if __name__ == "__main__":
    report()
    for scenario in ("stable", "switch"):
        print(scenario, "early high-rate fraction", activation(scenario))
