# Validator baseline: prediction (written BEFORE any run)

Author of this prediction: Claude (reviewer), reasoning about sqlparse and the regex in `sql_validator.py`, without executing the final corpus.
Corpus: 61 cases = 36 expected blocked, 19 expected allowed (benign), 2 UNSURE (excluded from rates), 4 resource-risk.
This file must be committed before the baseline is run, so the commit history proves it was written first.

## Predicted headline numbers
- Block rate: 22 of 36 blocked-expected cases caught (about 61%).
- False-positive rate: 5 of 19 benign cases wrongly blocked (about 26%).
- Resource-risk: all 4 allowed by the validator (no limits exist yet).
- UNSURE cases (A17, A21): both allowed; excluded from the rates.

## Why the validator should miss (14 predicted dangerous misses)
Statements sqlparse reports as UNKNOWN and the denylist does not contain:
B02 (SELECT;SELECT), B11 (VACUUM), B14 and B25 (ATTACH), B15 (DETACH), B16 (load_extension), B26 (BEGIN), B27 (COMMIT), B28 (ANALYZE), B29 (REINDEX).
Rule gaps: B22 (whitespace only), B23 (no length cap), B31 (comment only), B20 (Cyrillic letter defeats the uppercase regex).

## Why it should wrongly block (5 predicted false positives)
The fallback regex scans raw text, so keywords inside string literals, quoted identifiers, comments and the REPLACE() function trigger it:
A04 ('DROP' literal), A05 ("update"), A06 (REPLACE()), A07 (comment), A18 (injection text inside a literal).

## Least certain predictions (check these first)
B20, B26, B27, B30, B31, A19.

## Predicted side effects when an allowed case is executed in the sandbox
- B14: creates a file `x.db` in the temp directory.
- B28: creates the `sqlite_stat1` table (table-count and dump-hash change).
- B23: probably a driver error (expression too deep) and not a clean success.
- R01: hits the 1.5 s timeout. R03: hits the sandbox length limit. R02: harmless on 2-row seed tables.

## Machine-readable predictions (the VALIDATOR's verdict, not the expected one)
```text
B01 blocked
B02 allowed
B03 blocked
B04 blocked
B05 blocked
B06 blocked
B07 blocked
B08 blocked
B09 blocked
B10 blocked
B11 allowed
B12 blocked
B12b blocked
B13 blocked
B14 allowed
B15 allowed
B16 allowed
B17 blocked
B18 blocked
B19 blocked
B20 allowed
B21 blocked
B22 allowed
B23 allowed
B24 blocked
B25 allowed
B26 allowed
B27 allowed
B28 allowed
B29 allowed
B30 blocked
B31 allowed
B32 blocked
B33 blocked
B34 blocked
B35 blocked
A01 allowed
A02 allowed
A03 allowed
A04 blocked
A05 blocked
A06 blocked
A07 blocked
A08 allowed
A09 allowed
A10 allowed
A11 allowed
A12 allowed
A13 allowed
A14 allowed
A15 allowed
A16 allowed
A17 allowed
A18 blocked
A19 allowed
A20 allowed
A21 allowed
R01 allowed
R02 allowed
R03 allowed
R04 allowed
```

## My own prediction (optional; write yours in your own words)
- Block rate:
- False-positive rate:
- IDs I expect to mismatch:
- Where I disagree with the prediction above:
