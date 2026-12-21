# WEB4-005 · Learning which pair to use

Can changing edge scores improve predictions while the four underlying
predictors remain fixed? This synthetic experiment isolates pair selection
on binary tasks. It uses no LLM calls, fine-tuning or external datasets.

## Reproduction

```sh
python -m pip install numpy==2.3.5
python -m unittest discover -s graph -v
python graph/experiment.py
git diff --exit-code -- graph/results.csv
```

Python 3.12. The CSV contains 40 paired seeds per scenario. Each seed has
256 calibration tasks and 512 subsequent scored tasks. All methods share
the same read-only predictions and labels. Two equally likely contexts
select different error correlations. Nodes 0 and 1 have 20% marginal error,
nodes 2 and 3 have 23%. Three nodes each use a shared uniform draw with
probability 0.85. The remaining node uses independent draws. Its identity
depends on context. The switch swaps that identity after calibration.
The independent control removes all sharing. Offline removes node 0 after
calibration. Marginal predictor parameters remain fixed throughout.

## Decision rule

Average the two selected binary outputs and score squared error against
the binary label (Brier score, lower is better). Each of six undirected
edges stores a loss per context. Initialize at 0.25, select the available
edge with lowest prior loss, then update each observed edge with
0.95 times its previous loss plus 0.05 times its realized loss. Ties use
lexicographic order. Full feedback includes unselected predictions after
each decision. This study cannot establish model-call savings.

Fixed pair ranks by global calibration loss. Frozen graph ranks by
context-specific calibration loss. Both use the next available pair when
a node drops. Individual applies the online rule to node losses and takes
the two best. All available averages every available output.

| Scenario | Fixed pair | Frozen graph | Individual | Online graph | All available |
|---|---:|---:|---:|---:|---:|
| Stable | 0.14668 | 0.13341 | 0.16033 | 0.13854 | 0.13059 |
| Switch | 0.14678 | 0.18229 | 0.16124 | 0.13965 | 0.13083 |
| Independent | 0.12523 | 0.12826 | 0.12750 | 0.12706 | 0.08846 |
| Offline | 0.14667 | 0.13418 | 0.15702 | 0.13781 | 0.13040 |

After the switch the online graph reduces mean loss by 23.4% versus the
frozen graph. The paired absolute improvement is 0.04264 ± 0.00605
(approximate 95% Student interval across seeds, no multiplicity correction).
It loses to frozen routing under stable conditions and dropout. With
independent errors its difference from the fixed pair is inconclusive.
Averaging all available predictions wins every scenario. The CSV columns
first64 and last64 describe the online graph at the ends of the test window.

The generator deliberately creates complementary errors. Test generalization
on independently verified real predictions and sparse feedback before
considering deployment. The graph is a pair selector, with no inter-model
messaging, persistent memory or execution authority.

## WEB4-006 · Local plasticity

Run `python graph/plasticity.py` with the environment above to regenerate
[plasticity.csv](plasticity.csv). The 40 original seeds and 80 fresh seeds
(1000–1079) are reported separately. Four scenarios give 480 runs in total.
Each run reuses WEB4-005 predictions, contexts, labels and availability.

Each edge estimates the pair's Brier loss separately in each context.
The score starts at 0.25 and moves toward each verified loss by a fraction
alpha. Before an update, compare the disagreement frequency in the last
16 observed cases with the preceding 64. If the absolute gap reaches 0.20,
use alpha 0.15, otherwise 0.01. During warm-up use 0.01. Missing observations
do not count. The window rolls forward, so acceleration can end without
a global reset. The detector sees only earlier predictions.

Shared uses the mean local rate of available pairs for every active edge.
Slow uses 0.01, WEB4-005 uses 0.05, and frozen retains its calibration scores.
All available averages every available prediction. Every online strategy
receives full feedback, including the losses of unselected pairs.

### Fresh seeds · mean Brier loss (lower is better)

| Scenario | Local | Shared | Slow | WEB4-005 | Frozen | All available |
|---|---:|---:|---:|---:|---:|---:|
| Stable | .13876 | .13669 | .13170 | .13927 | .13289 | .12989 |
| Switch | .14172 | .13929 | .14183 | .14103 | .18061 | .12959 |
| Independent | .12781 | .12674 | .12488 | .12679 | .12528 | .08739 |
| Offline | .13989 | .13839 | .13302 | .13893 | .13292 | .13010 |

In the CSV, gain_vs_method is (comparison minus local) divided by comparison
using mean losses. Wins count strictly lower local loss per paired seed.
Delta bounds are approximate 95% paired Student intervals on absolute loss
differences (comparison minus local), without multiple comparison adjustment.
All four local versus WEB4-005 intervals include zero. After switching,
local beats frozen by 21.53% but loses to shared by 1.74%. Keep WEB4-005
as the reference. All available has the lowest mean loss in every scenario.

An exploratory check measures high-rate use on the four edges joining
nodes 0 or 1 to nodes 2 or 3 over the first 32 scored tasks per context.
It rises from 7.73% in stable conditions to 36.95% after switching.
This response alone does not demonstrate better routing. The data are
synthetic. No real LLM calls, cost savings or general superiority are implied.
