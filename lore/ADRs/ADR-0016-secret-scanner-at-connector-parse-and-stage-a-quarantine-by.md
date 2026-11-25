**Context.** Live connectors bring remote text that may hold credentials. The red team found leaks before Stage A (pydantic errors, library debug logs; RT-308), false negatives (RT-307) and a contradiction about hashes (RT-321).

**Decision.** A pure, bounded, versioned scanner runs in each connector's parse step and again in Stage A on text, section path, path, source id and meta, before anything is written. A hit quarantines the chunk by hash with a content-free flag; the match is never written, nor a hash of the match alone. A sha256 over a whole chunk or message (with its context) is allowed and documented as pseudonymous. Re-admission is a scanner-table change with a `scanner_version` bump; there is no allow verb.

**Consequences.** False positives are recoverable; `hakf scan-secrets` and purge handle false negatives.
