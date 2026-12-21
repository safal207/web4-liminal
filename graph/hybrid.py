"""WEB4-007: local acceleration with corroboration from other edges."""
import csv
from pathlib import Path

import numpy as np

from experiment import PAIRS, SCENARIOS, TRAIN, TEST, generate, losses, choose
import plasticity

SEEDS = range(2000, 2100)
METHODS = ("hybrid", *plasticity.METHODS)


def combine(local, available):
    """Continuous support from available peers, excluding the edge itself."""
    fast = (local > .01) & available
    others = available.sum(axis=1, keepdims=True) - available.astype(int)
    votes = fast.sum(axis=1, keepdims=True) - fast.astype(int)
    support = votes / np.maximum(others, 1)
    return np.where(available, .01 + .14 * fast * support, 0.)


def hybrid_scores(context, pred, truth):
    costs = losses(pred, truth)[1]
    gap = abs(pred[:, PAIRS[:, 0]] - pred[:, PAIRS[:, 1]])
    prior = np.empty_like(costs)
    for k in np.unique(context):
        times = np.flatnonzero(context == k)
        local = plasticity.rates(gap[times])
        alpha = combine(local, np.isfinite(gap[times]))
        memory = np.full(len(PAIRS), .25)
        observed = np.where(np.isfinite(costs[times]), costs[times], 0.)
        for t, rate, loss in zip(times, alpha, observed, strict=True):
            prior[t] = memory
            memory += rate * (loss - memory)
    return prior


def evaluate(seed, scenario):
    ctx, pred, truth = generate(seed, scenario)
    prior = hybrid_scores(ctx, pred, truth)
    pair = choose(prior, np.isfinite(pred))
    loss = losses(pred, truth)[1][np.arange(len(pair)), pair]
    return np.r_[loss[TRAIN:].mean(), plasticity.evaluate(seed, scenario)]


def report():
    path = Path(__file__).with_name("hybrid.csv")
    with path.open("w", newline="", encoding="utf-8") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow(["scenario", "method", "brier", "relative_gain", "low", "high", "wins"])
        for scenario in SCENARIOS:
            rows = np.stack([evaluate(s, scenario) for s in SEEDS])
            assert rows.shape == (100, len(METHODS)) and np.isfinite(rows).all()
            for i, method in enumerate(METHODS):
                delta = rows[:, i] - rows[:, 0]
                radius = 1.984217 * delta.std(ddof=1) / np.sqrt(len(SEEDS))
                mean = rows[:, i].mean()
                numbers = (mean, delta.mean() / mean, delta.mean() - radius, delta.mean() + radius)
                out.writerow([scenario, method, *(f"{v:.8f}" for v in numbers), int((delta > 0).sum())])


if __name__ == "__main__":
    report()
