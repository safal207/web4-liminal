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
