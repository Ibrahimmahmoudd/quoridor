# Tournament results

Each pairing played 50 games with alternating sides. Hard had 2.0 seconds per move. Base seed: 472. Games still in progress after 200 moves counted as draws.

| First agent (A) | Other agent (B) | Games | A wins | B wins | Draws | A win rate | B win rate | Mean moves |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Easy | Medium | 50 | 0 | 50 | 0 | 0% | 100% | 27.5 |
| Easy | Hard | 50 | 0 | 50 | 0 | 0% | 100% | 24.1 |
| Medium | Hard | 50 | 4 | 46 | 0 | 8% | 92% | 56.5 |
| Random | Hard | 50 | 0 | 50 | 0 | 0% | 100% | 25.7 |

Easy uses the greedy shortest-path policy. The assignment targets are 70% for Hard against Easy and 90% for Hard against Random. Win rates include draws in the denominator. Each game uses the standard opening. Deterministic agents can repeat identical games when sides repeat.
