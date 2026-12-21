# WEB4-008 · Two calls per task

Using seeds 3000–3099, test the hybrid against all available models in
each WEB4-005 scenario. The exploratory tolerance is 5% relative excess
Brier loss. Require the upper end of a two-sided 95% paired Student
interval for hybrid loss minus 1.05 times ensemble loss to be at most zero
in every scenario. No tuning on this set. Measure recovery by the fraction
of chosen pairs including the independent specialist in the first and last
64 scored switch tasks. Also report error in both windows.

Every two-call policy pays for calibration. Only the chosen pair is observed.
Use short 4/16 windows for sparse feedback and a 0.25 disagreement change
threshold. Compare to the same selection policy with constant rate 0.05,
a frozen contextual ranking after round-robin calibration, and random pairs.

## Protocol and results

Run `python -m unittest discover -s graph` and `python graph/budget.py`
using the [graph environment](README.md). See [paired results](budget.csv).
All predictions are synthetic and precomputed for identical replay. The
router sees context and availability, queries only two nodes, then receives
the label. Unit costs count simulated calls. This does not measure API
spending or latency. All policies use an unweighted mean of binary answers.

Hybrid and constant select the lowest prior pair loss minus
0.15 / sqrt(1 + visits), visiting unseen edges first. Keep sample means
for 20 visits per context and pair. Hybrid then uses WEB4-007 peer support
with the last observed alarm of each available peer. Dormant peers can
therefore supply stale information. Constant updates at 0.05. Only the
chosen edge learns. Random uses a separate deterministic RNG.

| Scenario | Hybrid | Constant | Frozen | Random | All available | Hybrid excess |
|---|---:|---:|---:|---:|---:|---:|
| Stable | .14053 | .13948 | .14827 | .15902 | .13117 | 7.13% |
| Switch | .15473 | .14795 | .16905 | .15987 | .13114 | 17.99% |
| Independent | .12875 | .12953 | .13033 | .12975 | .08835 | 45.72% |
| Offline | .14031 | .13912 | .14503 | .15211 | .13026 | 7.72% |

No scenario meets the tolerance. Each two-call policy uses 153,600 calls
per scenario including calibration, versus 307,200 for all available
(256,000 offline). Offline savings are 40% overall and one third during scoring.
After switching, hybrid specialist selection rises from 42.52% to 78.75%.
Constant reaches 84.70%. Window averages describe adaptation, not time to convergence.

Post-run analytical check: for independent errors with rates a and b,
the expected Brier loss of the pair mean is (a + b + 2ab)/4. The best
pair has a = b = 0.20, giving 0.12. Past observations and context cannot
predict the independent current errors. The four-node mean has expected
loss ((sum p)^2 + sum p(1-p))/16 = 0.0883625. Even perfect selection by
known rates cannot meet the tolerance in expectation under this averaging
rule. Other aggregation rules are outside this bound.
