# Judge cassettes (committed fixtures)

This directory holds the judge verdicts that TJ has reviewed and promoted. The offline replay test
`tests/integration/test_cassette_replay.py` reads them. The commands are in the repository README,
"Judge cassettes".

## What may be committed

Only these two, and only by TJ's review step (R2):

- **Promoted cassettes:** `<judge_slug>/<cassette_id>.json`, copied from one record run under
  `tests/candidate_outputs/v0.3.2/<run_id>/cassettes/`.
- **`MANIFEST.json`:** written by `python -m evals.cassette manifest` over those files. It binds the
  promoting run, its git sha, the digest of the golden inputs and the sha256 of every cassette.

This `README.md` is the only other file. **A seat writes here only to carry out TJ's explicit promote**, as in
`aba9fd2`: no agent records, copies, edits or promotes a cassette on its own judgment, and no agent writes
`MANIFEST.json` except as part of that promote.

## Threat model (R32-01)

The manifest catches **accidental edits and unreviewed commits**: a changed, missing or extra file
makes the whole directory invalid for replay, and the manifest diff is what TJ reviews in the commit.
It does **not** stop a hostile writer, who can rewrite a cassette and the manifest together. A
signature would need a key in the repository or in every seat's environment.

## Host-path and secret checks (R32-03, R32-04, R32-05)

- **At record time** each cassette is staged outside the repository and scanned. A text holding a host
  path (the instance root, the repository, the home or temp directory, `/home/…` or `/Users/…`) or a
  secret (a scanner pattern, a secret-named environment value, or the instance HMAC key) is refused
  and never written. The refusal names the cassette and the reason or pattern, never the value.
- **In every offline run** `tests/unit/test_cassette.py` repeats both checks on each committed
  cassette. On a machine without the key or the instance HMAC key, that test can only apply the
  scanner patterns and the host-path check, so TJ's reading of the files is the other safeguard.
