# WEB4-007 · Does agreement between edges help?

Primary scenario: switch. The hypothesis requires a lower mean Brier loss
than both local and shared WEB4-006 routing, with both paired 95% intervals
for comparator minus hybrid above zero. Other contrasts are exploratory.
Use 100 new seeds (2000–2099) per scenario, identical tasks for all methods,
256 calibration and 512 scored cases. No parameter search.

For each context, use WEB4-006's local alarm based on the previous 16 and
64 disagreements. The learning rate is 0.01 plus 0.14 times the local alarm
times the fraction of other available edges in alarm. A lone alarm cannot
accelerate learning. No peers means zero support. Unavailable edges retain
their memory. Votes share nodes and may be correlated. Support measures
agreement, not a calibrated probability. Choose by prior loss before using
the current label. Full feedback includes every available pair.

## Results

Use Python 3.12 and NumPy 2.3.5 from the [graph setup](README.md).
Run `python -m unittest discover -s graph` and `python graph/hybrid.py`.
The [summary](hybrid.csv) records the mean Brier score, relative gain
(comparator minus hybrid divided by comparator), approximate 95% paired
Student intervals for the absolute difference across seeds, and the number
of seeds with strictly lower hybrid loss. No multiplicity adjustment.

| Scenario | Hybrid | Local | Shared | Slow | All available |
|---|---:|---:|---:|---:|---:|
| Stable | .13189 | .13732 | .13521 | .13079 | .12929 |
| Switch | .14046 | .14313 | .13995 | .14178 | .12891 |
| Independent | .12787 | .13000 | .12746 | .12616 | .08837 |
| Offline | .13320 | .13787 | .13584 | .13132 | .12926 |

The primary criterion failed. After the switch, local minus hybrid loss
was +0.00267 (interval +0.00125 to +0.00408), while shared minus hybrid
was -0.00052 (interval -0.00153 to +0.00050). There is no clear advantage
over shared adaptation in this scenario. Hybrid improved on local in all
four settings. Slow updates beat hybrid in three. A future control should
match the average update rate to isolate the value of agreement.

Averaging all available predictions still has the lowest mean loss across
all scenarios. These synthetic full-feedback results establish neither
LLM performance nor cost savings.
