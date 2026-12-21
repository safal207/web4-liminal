"""Partial-feedback pair selection. Batch axis represents independent worlds."""
import csv
from pathlib import Path

import numpy as np

from experiment import PAIRS, TRAIN, TEST, SCENARIOS, generate
from hybrid import combine

SEEDS = range(3000, 3100)
POLICIES = ("hybrid", "constant", "frozen", "random")


class Router:
    def __init__(self, mode, size):
        if mode not in POLICIES:
            raise ValueError(mode)
        self.mode = mode
        self.rows = np.arange(size)
        shape = (size, 2, len(PAIRS))
        self.count = np.zeros(shape, dtype=int)
        self.cost = np.full(shape, .25)
        self.alarm = np.zeros(shape, dtype=bool)
        self.history = np.zeros((*shape, 20))
        self.rng = np.random.default_rng(42)

    def select(self, ctx, online):
        valid = online[:, PAIRS].all(axis=2)
        if not valid.any(axis=1).all():
            raise ValueError("two models required")
        idx = self.rows, ctx
        n = self.count[idx]
        if self.mode == "random":
            score = self.rng.random(n.shape)
        elif self.mode == "frozen":
            score = self.cost[idx] if self.frozen else n
        else:
            score = self.cost[idx] - .15 / np.sqrt(n + 1)
            score = np.where(n == 0, -1., score)
        return np.where(valid, score, np.inf).argmin(axis=1)

    frozen = False

    def observe(self, ctx, online, pair, answers, truth):
        loss = (answers.mean(axis=1) - truth) ** 2
        if self.frozen or self.mode == "random":
            return loss
        idx = self.rows, ctx, pair
        n = self.count[idx]
        if self.mode == "hybrid":
            local = np.where(self.alarm[self.rows, ctx], .15, .01)
            rate = combine(local, online[:, PAIRS].all(axis=2))[self.rows, pair]
            h = np.roll(self.history[idx], -1, axis=1)
            h[:, -1] = answers[:, 0] != answers[:, 1]
            self.history[idx] = h
            gap = h[:, -4:].mean(1) - h[:, :-4].mean(1)
            self.alarm[idx] = (n >= 19) & (abs(gap) >= .25)
        else:
            rate = .05
        # Exact mean during the first 20 observations, and throughout frozen calibration.
        rate = np.where((n < 20) | (self.mode == "frozen"), 1 / (n + 1), rate)
        self.cost[idx] += rate * (loss - self.cost[idx])
        self.count[idx] += 1
        return loss


def simulate(mode, contexts, online, query, labels):
    size, steps = contexts.shape
    router = Router(mode, size)
    losses = np.empty((size, steps))
    choices = np.empty((size, steps), dtype=int)
    for t in range(steps):
        ctx, live = contexts[:, t], online[:, t]
        router.frozen = mode == "frozen" and t >= TRAIN
        pair = router.select(ctx, live)
        answers = query(t, PAIRS[pair])
        if answers.shape != (size, 2) or not np.isfinite(answers).all():
            raise ValueError("two finite answers required")
        losses[:, t] = router.observe(ctx, live, pair, answers, labels[:, t])
        choices[:, t] = pair
    return losses[:, TRAIN:], choices[:, TRAIN:]


def evaluate(scenario):
    ctx, pred, labels = map(np.stack, zip(*(generate(s, scenario) for s in SEEDS)))
    online = np.isfinite(pred)
    reference = (np.nanmean(pred[:, TRAIN:], axis=2) - labels[:, TRAIN:]) ** 2
    for name in POLICIES:
        calls = 0

        def query(t, nodes):
            nonlocal calls
            calls += nodes.size
            return pred[np.arange(len(SEEDS))[:, None], t, nodes]

        loss, choices = simulate(name, ctx, online, query, labels)
        assert calls == 2 * len(SEEDS) * (TRAIN + TEST)
        delta = (loss - 1.05 * reference).mean(axis=1)
        high = delta.mean() + 1.984217 * delta.std(ddof=1) / np.sqrt(len(SEEDS))
        stats = [loss.mean(), reference.mean(), loss.mean() / reference.mean() - 1,
                 high, loss[:, :64].mean(), loss[:, -64:].mean()]
        if scenario == "switch":
            hit = (PAIRS[choices] == (3 - ctx[:, TRAIN:])[:, :, None]).any(axis=2)
            stats.extend([hit[:, :64].mean(), hit[:, -64:].mean()])
        yield [scenario, name, calls, online.sum(), *(f"{x:.8f}" for x in stats),
               *(["", ""] if scenario != "switch" else [])]


if __name__ == "__main__":
    with Path(__file__).with_name("budget.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["scenario", "policy", "calls_total", "reference_total", "brier",
                         "reference", "excess", "margin_upper", "first64", "last64",
                         "specialist_first64", "specialist_last64"])
        for scenario in SCENARIOS:
            writer.writerows(evaluate(scenario))
