# GitHub API fixtures (OPR.0.3.0.5)

Synthetic responses for `github_api`, written from the public REST docs' shapes. Every id, name and
text is invented; none holds a token, an `Authorization` header or real repository content.
The naming rule is the one in `../README.md`.

| File (repo `octo/demo`) | Serves |
|---|---|
| `GET__repos_octo_demo_issues__per_page=100&state=all.json` | issues and PRs, page 1, with `ETag` and a `Link: rel="next"` |
| `GET__repos_octo_demo_issues__page=2&per_page=100&state=all.json` | page 2: the last page |
| `GET__repos_octo_demo_issues_comments__per_page=100.json` | issue comments (first run) |
| `GET__repos_octo_demo_pulls_comments__per_page=100.json` | PR review comments (first run) |
| `…__since=…` variants | the second run: the cursor is the newest `updated_at` minus five minutes. Issues and review comments answer 304; the issue comments return one edited comment |
