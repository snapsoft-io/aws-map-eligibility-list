# AWS MAP eligibility list

The AWS [MAP Included Services list](https://s3-us-west-2.amazonaws.com/map-2.0-customer-documentation/included-services/MAP_Included_Services_List.pdf)
as machine-readable rules, keyed by the service names AWS Cost Explorer reports and refined by usage type.

This is not an AWS publication. The AWS list is the authority; check it before relying on these rules.

## Use

Each release carries two assets:

- `map_eligibility.json`: the rules.
- `map_eligibility.json.sha256`: its SHA-256 (`sha256sum` format), to verify a download.

The newest release is always at
`https://github.com/snapsoft-io/aws-map-eligibility-list/releases/latest/download/map_eligibility.json`.

## Versions

- `source_version`: the "Last Updated" date of the AWS list the rules follow.
- `version`: the release, equal to its tag. The first release for an AWS list is that list's date (`2026-12-02`);
  a fix to the rules for the same list adds a revision (`2026-12-02.1`, `2026-12-02.2`, ...).
- Compare versions as (date, revision), not as text: as text, `2026-12-02.10` sorts before `2026-12-02.2`.
- Releases are immutable: a published version never changes. A fix is a new version.

Release `2026-10-26` predates the `version` field; read `source_version` when `version` is missing.

## The rules

A usage line is eligible when its service is listed under `services`, it matches the service's `include_usage`
(if given), and it matches neither the service's `exclude_usage` nor `global_exclude_usage`. Patterns are Python
regular expressions, matched anywhere in the usage type. Services in neither `services` nor `ineligible_services` are
unclassified and should be added.

`schema/map_eligibility.schema.json` describes the file. `tests/known_cases.json` lists usage lines with the result
the rules must give.

### Source

Only the "AWS Migrations Included Services" table of the AWS list is used, not "Included Services for DB&A" or
"SAP and Oracle Applications". The list names services by product code; the rules map them to the service names
Cost Explorer reports, which can differ (for example `AmazonEC2` is billed under both "Amazon Elastic Compute Cloud -
Compute" and "EC2 - Other").

### Approximations

Cost Explorer cannot separate these charges, so the rules approximate:

- KMS cross-account requests count as eligible.
- The "eligible after <date>" entries of the AWS list are not applied.
- **Amazon Bedrock:** every charge under "Amazon Bedrock" counts as eligible, while the AWS list makes only its listed
  foundation models eligible. Models that AWS bills through AWS Marketplace appear in Cost Explorer under their own
  service names (for example "... (Amazon Bedrock Edition)"); the rules do not list them, so they are reported as
  unclassified. Refining this needs real Bedrock usage data.

## Changes

Changes go through pull requests; see [CONTRIBUTING.md](CONTRIBUTING.md). [CHANGELOG.md](CHANGELOG.md) has one
entry per release, which becomes the release notes.
