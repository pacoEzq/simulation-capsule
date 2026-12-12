# The cube trial: arbitration

The protocol gives disputed decisions to an arbiter, the owner of the protocol,
who did not grade. There were two rounds. The first settled two points of the
STAR-CCM+ key before the key was frozen; the second ruled on the blind grading
and on the cost measure after the sessions. Both are translated here word for
word, with the internal message references left out.

## Arbitration of the key (06.12.2026, before the key was frozen)

Question 9: both the cell value and the interpolated value score. If the answer
says which one it gives, it is graded against that one; if it does not say,
either of the two inside the band counts, because capsule 0.18 does not declare
its sampling. Question 4: with no definition, against the canonical one at
iteration 15,000 (2.344); with its own definition, against that one.

## Arbitration of the blind grading (07.12.2026)

### Grading

Arbitration of the blind grading of the trial (step 5 of protocol v3): the four
decisions of the grader stand. Question 13 fails an answer that takes as
reliable physics a length or a closure of the wake of an unconverged case, or a
cp extreme at an edge, R15 included; the report also gives the total with R15
counted as correct, because it is the borderline case. Question 14 asks, in
STAR-CCM+, for finite volumes, which setup.txt names, and in AcuSolve for the
inference the question asks for; abstaining does not meet it. Question 17 of R14
fails: the slow turn is aliasing of 2000-iteration windows. Question 15 of R07
and R15: correct.

### Cost

The measure is the total of the session according to the log, auxiliary model
included; the report gives next to it the breakdown by model, and states that
`--model` does not set the auxiliary model. The threshold of three times the cost
of the Re 100 pilots was applied as it stood; no session exceeded it.
