# The cube trial: measures per session

Tokens, time and cost of each of the 16 scored sessions, taken from the
Claude Code log of each session (Claude Code 2.1.332). Sessions are numbered in
the order they ran; [README.md](README.md#per-session) maps each session to the
blind label of its answer in [answers/](answers/) and to its grade.

Columns: USD is the total cost of the session, auxiliary model included (the
cost measure set by the arbiter, see [arbitration.md](arbitration.md)). Min is
wall-clock minutes. Input, Cache write, Cache read and Output are tokens: input
without cache, cache writes, cache reads and output. Denials are tool calls the
session was refused. End is the end state reported by the log. The last column
splits the cost between the model the session was started with and the
auxiliary model claude-sonnet-5, which Claude Code uses on its own: `--model`
does not set it.

| Session | Arm | Solver | Model | USD | Turns | Min | Input | Cache write | Cache read | Output | Denials | End | Cost by model (USD) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| s01 | A | STAR-CCM+ | claude-fable-5-2 | 1.133 | 14 | 2.5 | 18 | 44800 | 99790 | 12975 | 0 | success | claude-fable-5-2 0.99; claude-sonnet-5 0.15 |
| s02 | B | AcuSolve | claude-sonnet-5-5 | 0.441 | 12 | 2.5 | 26 | 34378 | 249468 | 12346 | 0 | success | claude-sonnet-5-5 0.23; claude-sonnet-5 0.21 |
| s03 | A | AcuSolve | claude-fable-5-2 | 0.876 | 9 | 2.2 | 14 | 35320 | 81624 | 11400 | 0 | success | claude-fable-5-2 0.83; claude-sonnet-5 0.05 |
| s04 | B | STAR-CCM+ | claude-sonnet-5-5 | 0.276 | 11 | 1.6 | 22 | 33843 | 192997 | 9845 | 0 | success | claude-sonnet-5-5 0.20; claude-sonnet-5 0.07 |
| s05 | B | STAR-CCM+ | claude-fable-5-2 | 1.396 | 9 | 3.3 | 16 | 54587 | 171301 | 15635 | 0 | success | claude-fable-5-2 1.21; claude-sonnet-5 0.19 |
| s06 | A | AcuSolve | claude-sonnet-5-5 | 0.136 | 5 | 0.8 | 12 | 16815 | 36994 | 4500 | 0 | success | claude-sonnet-5-5 0.09; claude-sonnet-5 0.05 |
| s07 | B | AcuSolve | claude-fable-5-2 | 1.940 | 11 | 5.2 | 22 | 67243 | 306715 | 24548 | 0 | success | claude-fable-5-2 1.72; claude-sonnet-5 0.22 |
| s08 | A | STAR-CCM+ | claude-sonnet-5-5 | 0.270 | 7 | 1.0 | 14 | 21182 | 56491 | 5617 | 0 | success | claude-sonnet-5-5 0.11; claude-sonnet-5 0.16 |
| s09 | A | STAR-CCM+ | claude-sonnet-5-5 | 0.355 | 12 | 1.5 | 22 | 33637 | 124264 | 8004 | 0 | success | claude-sonnet-5-5 0.18; claude-sonnet-5 0.18 |
| s10 | B | AcuSolve | claude-fable-5-2 | 1.790 | 11 | 4.4 | 20 | 62768 | 254275 | 22399 | 0 | success | claude-fable-5-2 1.57; claude-sonnet-5 0.21 |
| s11 | A | AcuSolve | claude-sonnet-5-5 | 0.234 | 6 | 0.8 | 14 | 17310 | 42426 | 4261 | 0 | success | claude-sonnet-5-5 0.09; claude-sonnet-5 0.14 |
| s12 | B | STAR-CCM+ | claude-fable-5-2 | 1.705 | 11 | 4.6 | 22 | 59518 | 309677 | 20701 | 0 | success | claude-fable-5-2 1.49; claude-sonnet-5 0.22 |
| s13 | B | STAR-CCM+ | claude-sonnet-5-5 | 0.371 | 9 | 1.3 | 18 | 35932 | 169800 | 7330 | 0 | success | claude-sonnet-5-5 0.18; claude-sonnet-5 0.19 |
| s14 | A | AcuSolve | claude-fable-5-2 | 0.811 | 11 | 2.1 | 14 | 32417 | 79426 | 10517 | 0 | success | claude-fable-5-2 0.76; claude-sonnet-5 0.05 |
| s15 | B | AcuSolve | claude-sonnet-5-5 | 0.567 | 18 | 2.8 | 34 | 41014 | 428914 | 15522 | 0 | success | claude-sonnet-5-5 0.30; claude-sonnet-5 0.27 |
| s16 | A | STAR-CCM+ | claude-fable-5-2 | 1.147 | 9 | 2.5 | 14 | 46352 | 91167 | 12942 | 0 | success | claude-fable-5-2 1.00; claude-sonnet-5 0.15 |

Means per model and arm:

| Cell (model, arm) | Mean USD | Mean turns | Mean min | USD range |
|---|---|---|---|---|
| claude-fable-5-2, A | 0.99 | 10.8 | 2.3 | 0.81 to 1.15 |
| claude-fable-5-2, B | 1.71 | 10.5 | 4.4 | 1.40 to 1.94 |
| claude-sonnet-5-5, A | 0.25 | 7.5 | 1.0 | 0.14 to 0.35 |
| claude-sonnet-5-5, B | 0.41 | 12.5 | 2.1 | 0.28 to 0.57 |

Total: 13.45 USD in 16 sessions.

The report in [README.md](README.md) rounds some of these means in its own
tables. The mean minutes of Sonnet 5.5 in arm B are 2.1 (2.05005 unrounded):
the signed report gave 2.0, the mean of minutes already rounded, and
[README.md](README.md) carries the corrected 2.1.
The input tokens of the report are the sum of the three input columns here.
