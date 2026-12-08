# Contributing

This repository publishes the eligibility list for SnapSoft's cost reporter. It is public so that customers'
deployments can download the releases; it does not take outside contributions. Only the maintainers can merge and
release.

## Working agreement

GitHub enforces these with repository rulesets:

- No direct pushes to `main`, for anyone. Every change goes through a pull request, squash-merged.
- No merge until the `CI` check has passed on the pull request's up-to-date commit and every review conversation is
  resolved. No one can skip this.
- A pull request needs one maintainer's approval. Maintainers may merge their own pull requests without it, because
  GitHub does not let authors approve their own; they review their own diff instead.
- Workflows on pull requests from outside contributors only run after a maintainer approves them.
- Releases are immutable: a published version never changes.

Kept by the maintainers:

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
