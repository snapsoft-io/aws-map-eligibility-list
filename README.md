# AWS MAP eligibility list

The AWS [MAP Included Services list](https://s3-us-west-2.amazonaws.com/map-2.0-customer-documentation/included-services/MAP_Included_Services_List.pdf)
as machine-readable rules, keyed by the service names AWS Cost Explorer reports and refined by usage type.

## Use

Each release carries two assets:

- `map_eligibility.json`: the rules. `source_version` is the date of the AWS list they follow.
- `map_eligibility.json.sha256`: its SHA-256, to verify a download.

The newest release is always at
`https://github.com/snapsoft-io/aws-map-eligibility-list/releases/latest/download/map_eligibility.json`.

## The rules

A usage line is eligible when its service is listed under `services`, it matches the service's `include_usage`
(if given), and it matches neither the service's `exclude_usage` nor `global_exclude_usage`. Services in neither
`services` nor `ineligible_services` are unclassified and should be added.

Approximations, because Cost Explorer cannot separate these charges:

- KMS cross-account requests count as eligible.
- The "eligible after <date>" entries of the AWS list are not applied.

This is not an AWS publication. The AWS list is the authority; check it before relying on these rules.
