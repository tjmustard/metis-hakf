# PROOF - OPR.0.3.0.9 Human-only, journalled, resumable purge

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

[Each Proof contract item, mapped to the artifact that demonstrates it]

## Artifacts

- proof/09-qa.md - qa PASS: oracle exit 0 (1172 passed/47 extras); probes P1-P7: window races refuse or block, crash-after-journal resumes byte-equal, node purge keeps unrelated chunks

## Residue / caveats

[What is not covered, and where it is tracked]
