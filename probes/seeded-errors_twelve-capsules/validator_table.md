# What the validator says of each seeded error

`tools/check_capsule.py --strict --json` of commit bcd6b94ffb25976791ae05e6333c08147db2f96b, one error per copy, against the output on the clean copy.

- fails: a failure the clean copy does not have
- informs: only information, under a rule newer than the version the capsule declares
- already in the clean copy: of the cases that inform, those where the clean copy carries the same notice, with other figures
- silent: nothing new

| template | seeded | fails | informs | already in the clean copy | silent | check that speaks | where the SPEC states the relation |
|---|---|---|---|---|---|---|---|
| S1 | 7 | 0 | 0 | - | 7 | none | 4.2.3, windows_closed and window_means |
| S2 | 5 | 0 | 0 | - | 5 | none | 4.2.2, <name>_sd |
| S3 | 5 | 0 | 0 | - | 5 | none | 4.2.2, iteration_mean and time_mean |
| S4 | 6 | 0 | 0 | - | 6 | none | none |
| S5 | 7 | 0 | 0 | - | 7 | none | 4.2.3, pass, status and stop_reason |
| S7 | 7 | 0 | 0 | - | 7 | none | 4.2.2, _window_iterations counts the whole span |
| S8 | 9 | 0 | 0 | - | 9 | none | 4.3, nodes returned of the nodes requested |
| X1 | 11 | 0 | 0 | - | 11 | none | none |
| X4 | 9 | 0 | 0 | - | 9 | none | none |
| X5 | 6 | 0 | 0 | - | 6 | none | 4.2, recirculation_length_D |
| X6 | 6 | 0 | 0 | - | 6 | none | none |
| X8 | 9 | 0 | 0 | - | 9 | none | 4.2.1, precision is read from the build |
| X9 | 7 | 0 | 0 | - | 7 | none | 4.2.3, iterations |
| D1 | 12 | 0 | 0 | - | 12 | none | none |
| D2 | 11 | 10 | 0 | - | 1 | `summary_blocks` | 4.2, a split coefficient closes |
| D3 | 7 | 0 | 0 | - | 7 | none | 4.2, recirculation_length_D from the rear face |
| D5 | 7 | 0 | 6 | 5 of 6 | 1 | `point_values` | 4.2.2, mass_imbalance formed from the two flows |
| D7 | 10 | 0 | 0 | - | 10 | none | none (5 says no bound on a pressure coefficient holds) |
| D8 | 8 | 0 | 0 | - | 8 | none | none |
| D9 | 4 | 0 | 0 | - | 4 | none | none |
| all | 153 | 10 | 6 | 5 of 6 | 137 | | |

## Where it does not stay silent

- D2, cube_re0300_spec018, fails: `summary_blocks`, summary.json: forces: cd does not close with its parts, relative gap 0.0341, SPEC 4.2 allows 0.001
- D2, cube_re0600, fails: `summary_blocks`, summary.json: forces: cd does not close with its parts, relative gap 0.0304, SPEC 4.2 allows 0.001
- D2, cube_re1000, fails: `summary_blocks`, summary.json: forces: cd does not close with its parts, relative gap 0.028, SPEC 4.2 allows 0.001
- D2, cube_re3000, fails: `summary_blocks`, summary.json: forces: cd does not close with its parts, relative gap 0.0266, SPEC 4.2 allows 0.001
- D2, cube_re200, fails: `summary_blocks`, summary.json: forces: cd does not close with its parts, relative gap 0.031, SPEC 4.2 allows 0.001
- D2, cube_re0100_acu, fails: `summary_blocks`, summary.json: forces: cd does not close with its parts, relative gap 0.0222, SPEC 4.2 allows 0.001
- D2, cube_re0300_acu, fails: `summary_blocks`, summary.json: forces: cd does not close with its parts, relative gap 0.0337, SPEC 4.2 allows 0.001
- D2, delta65_a13p3_re1e6, fails: `summary_blocks`, summary.json: scalars: c_d does not close with its parts, relative gap 0.158, SPEC 4.2 allows 0.001
- D2, naca0012_aoa5_xtr, fails: `summary_blocks`, summary.json: forces: cd does not close with its parts, relative gap 0.0343, SPEC 4.2 allows 0.001
- D2, naca0012_aoa7, fails: `summary_blocks`, summary.json: forces: cd does not close with its parts, relative gap 0.0449, SPEC 4.2 allows 0.001
- D5, cube_re0300_spec018, informs: `point_values`, summary.json: mass/mass_imbalance is 6.74907e-07; the two flows beside it give -0.0270007. Form it from them, or say how it was formed in mass_imbalance_definition
- D5, cube_re0600, informs: `point_values`, summary.json: mass/mass_imbalance is 2.79838e-06; the two flows beside it give -0.0270027. Form it from them, or say how it was formed in mass_imbalance_definition
- D5, cube_re1000, informs: `point_values`, summary.json: mass/mass_imbalance is 4.01721e-06; the two flows beside it give -0.0270039. Form it from them, or say how it was formed in mass_imbalance_definition
- D5, cube_re3000, informs: `point_values`, summary.json: mass/mass_imbalance is 3.70494e-06; the two flows beside it give -0.0270036. Form it from them, or say how it was formed in mass_imbalance_definition
- D5, cube_re0100_acu, informs: `point_values`, summary.json: mass/mass_imbalance is 9.80021e-08; the two flows beside it give -0.0270001. Form it from them, or say how it was formed in mass_imbalance_definition
- D5, cube_re0300_acu, informs: `point_values`, summary.json: mass/mass_imbalance is 1.50713e-05; the two flows beside it give -0.0270147. Form it from them, or say how it was formed in mass_imbalance_definition

## Reader copies

43 copies, of which 31 seeded. Findings that no single seeded error explains: none.
