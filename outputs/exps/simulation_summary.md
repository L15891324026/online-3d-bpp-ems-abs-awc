# Simulation summary (AWC vs fixed, K=3, 7 p x 10 shuffles)

## Static stacking (items set static after the stability check)

| Algorithm | Passed | Max sink (mean) |
|---|---|---|
| AWC | 70/70 | 0.00062 m |
| Fixed | 70/70 | 0.00071 m |

McNemar: both 70, AWC-only 0, fixed-only 0; p = 1.0.
Static stacking provides lateral wall support and does not separate the two arms.

## Dynamic stacking (items stay dynamic; whole stack simulated)

| Algorithm | Passed | Failed |
|---|---|---|
| AWC | 69/70 | 1 |
| Fixed | 56/70 | 14 |

Paired over 70 plans: both 55, AWC-only 14, fixed-only 1, neither 0.
McNemar exact p = 0.00098.

- AWC failure: p=0.05, shuffle 6, bin 1, item 81, sink 0.061 m.
- Fixed failures: all in shuffles 3 and 8, at every p level.
- Criterion: vertical sink > 5 cm after 10 simulation steps.
- Limitation: vertical drop only; does not cover lateral instability,
  whole-stack toppling or robot-arm collision.
