# Contributing

## Working agreement

- No direct pushes to `main`; GitHub enforces this. Every change goes through a pull request.
- No merge until the `CI` check has passed on the pull request's latest commit; GitHub enforces this too.
- Every pull request is reviewed by a maintainer before it merges. GitHub does not require an approval, because
  authors cannot approve their own pull requests and the repository has few maintainers.
- A change to the rules is checked against the [AWS list](README.md#source) by a second maintainer.
- Commits are GPG-signed.

## Checks

`mise run ci` runs what the `CI` workflow runs: every pre-commit hook on all files (file hygiene, gitleaks, ruff,
pyright, lock check) and pytest. Install the hook once with `mise run pre-commit-install`. The tests validate
`map_eligibility.json` against `schema/map_eligibility.schema.json`, check that every pattern compiles, that
`version` belongs to `source_version`, that no service is both eligible and ineligible, that every case in
`tests/known_cases.json` gives its expected result, and that the file is in its canonical layout. They need no
network and no credentials.

When a rule changes on purpose, add or update a known case that shows it.

## Maintainers

- Viktor Vereckei (`@vverecke-snapsoft`)
- Csaba Szegedi (`@sazecis`)
