# Pre-registration: the camera-free separation test (attribution sign class)

Written 2026-12-06T23:49Z (pippi clock), commit that adds this file. The field it judges already exists
(`d793c39`: `drawn_orange_delta`, `them_key_delta`, `rel_record_delta`, `rel_screen_delta`, `rel_ratio`,
`rel_consistent`, `rel_why`). The registered verdict (`consistent`, `invalid:actor-attribution`) is not
touched by any of this and remains the label.

**The 7 rows I had already looked at are consumed.** They are exploratory, they are not part of the test,
and no p-value computed on them counts. The confirmatory set is fixed here, before another row is read:

    ep.ts > 1796600983          (2026-12-06T23:49:43Z pippi, this declaration)

Every judged row (`rel_why == "judged"`, in any run dir, file order) after that epoch, in every run, until
N = 60 is reached. Not a chosen subset: the first 60 that appear.

## 1. Statistic, and what is permuted

**T = the number of judged rows in which `sign(rel_record_delta) == sign(rel_screen_delta)`.** Judged means
`rel_why == "judged"`: both separations exceeded the 3.0 px noise bound, so the row can speak. Rows at
`separation-below-tol` / `screen-separation-below-tol` / `missing-input` are excluded and counted, never
assumed to be passes.

**What is permuted: the row correspondence between the two separations, and nothing else.** Take the vector
of `rel_screen_delta` over the N judged rows, permute it at random among those rows, hold the vector of
`rel_record_delta` fixed, recompute T. One-sided p = (1 + number of permutations with T_perm >= T_obs) /
(1 + number of permutations). Exact enumeration over all N! orders when N <= 8; otherwise 20,000 Monte Carlo
draws, seed 7.

Not permuted: the signs (a sign flip is a different null - it asks whether the agreement rate is 50%,
not whether the pairing carries information), and not the pairing inside a row (that pairing *is* the
hypothesis). The shuffle must destroy the agreement for the field to carry information: this is the
statistic a lucky pairing cannot pass.

Why the permutation and not the agreement count: the two are not the same test. The 7 exploratory rows give
7 of 7 and a binomial sign test would call that p = 0.016. The permutation test calls it **p = 0.14**, because
the observed sign composition there was one positive and six negative record deltas, and 6!/7! = 0.143 of
all shuffles put every screen separation on a row of matching sign. The agreement count ignores the margins;
the permutation test does not.

## 2. Alpha

**alpha = 0.01, one-sided, decided now.** Rejection needs T >= a threshold fixed by alpha alone; at N = 60
that threshold is **T >= 40 of 60**.

## 3. Attainability, stated before the data

Because the null is the permutation distribution conditional on the sign composition, the smallest p the
test can return is p_min = n_+! n_-! / N! for the realised counts of positive and negative record deltas.
At N = 60:

| composition (one sign / the other) | p_min |
|---|---|
| 0 / 60 | 1.000 - untestable |
| 1 / 59 | 0.0167 - untestable, above alpha |
| 2 / 58 | 0.00056 - reachable |
| 3 / 57 | 0.00003 - reachable |

So the test needs at least two judged rows of each sign by N = 60. If the composition lands at 0 or 1 of a
sign, **the finding is that the check is untestable in this design**, and that goes in the record as the
result - not a p-value, and not a widening of the window to manufacture signs.

## 4. Power

Exact binomial power against the alpha = 0.01 one-sided threshold (the permutation null is close to it at
these N; the difference is stated, not hidden).

Smallest N reaching 80% power, by the true agreement rate theta:

| theta | N for 80% power | threshold there |
|---|---|---|
| 0.70 | 64 | 42 of 64 |
| 0.75 | 40 | 28 of 40 |
| 0.80 | 27 | 20 of 27 |
| **0.85** | **19** | **15 of 19** |
| 0.90 | 14 | 12 of 14 |

At the pre-registered N = 60: power is 0.762 at theta = 0.70, 0.995 at theta = 0.80, 1.000 at theta = 0.85.

**The number asked for, plainly:** the 7 exploratory rows suggest theta near 0.85 (7 of 7, shrunk for the
small sample), and 80% power against theta = 0.85 arrives at **N = 19**. **N = 60 is the conservative
choice**: it carries 80% power down to theta = 0.705, which the 7 rows cannot rule out. The binding risk is
a weaker true effect, not a stronger one, so 60 is kept rather than 19.

**When 60 arrives.** The current run wrote 13 rows in 59 minutes (0.22 rows/min; the first seven were all
judged, the rest I have not looked at, which is the point). At that rate 60 judged rows arrive about 4.5 hours
after this declaration, near 04:20Z pippi, provided the loop keeps running. The loop does keep running; if a
run dir dies the next one continues the same count.

## 5. No peeking

The statistic is computed **once**, when the confirmatory set reaches N = 60 judged rows, by
`code_pau/tools/rel_permutation.py`, which **refuses to compute anything before that** (it prints how many
rows exist and exits non-zero) so that reading it early is not possible by accident. No interim p-value, no
"it crossed" early stop, no re-running at a larger N because the first one was disappointing. A permutation
test read repeatedly stops being a test. Row counts and the cross-tab may be reported meanwhile; the
statistic may not.

If the count is still short when the work stops for the night, that is reported as "N of 60 judged, test not
run", never as a provisional p.
