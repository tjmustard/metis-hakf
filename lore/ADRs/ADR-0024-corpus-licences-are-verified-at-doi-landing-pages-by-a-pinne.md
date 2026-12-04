## Decision
A corpus paper's licence is verified at its DOI landing page by one pinned procedure, used only under a
TJ grant: `curl` of `https://doi.org/<doi>` with redirects (max 10, 30 s), a scratch cookie jar, a
generic User-Agent, at most 2 attempts at least 2 s apart, no robots.txt, PDF, supplement or dataset.
The licence comes only from article-level metadata or the article's licence block, its version from
the CC URL path; the landing page's title and first author must match the local PDF. Outcomes:
`verified`; `refused` (403/429, challenge page, loop, ambiguity; routed to TJ's hand check); `mismatch`
(drops the paper by a replan). Records say `pending TJ review` until TJ reviews them. A CC BY-NC-ND
denylist and a corpus allowlist, checked by a hermetic test with no PDF anywhere in git, guard what may
enter the repo.

## Why
TJ OQ-TE3 B grants reads of the 10 landing pages only; an unpinned match rule could give a false
`verified` from a footer or a false `mismatch` from a dataset badge, and three PDFs are Accepted
Manuscripts (RT31-09, RT31-10, RT31-15, RT31-23).

## Source
Mission release-0.3.1 SPEC §5.0 R31-09, R31-10, R31-15, R31-23; §5.7; TJ OQ-TE3 B
(qitem-20261125195609-c6adba7f9c277407).
