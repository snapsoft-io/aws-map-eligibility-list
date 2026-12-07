"""Checks for the AWS MAP eligibility rules in ``map_eligibility.json``.

The rules file is what this repository publishes; this package only validates, formats and versions it. It is used
by the tests (every pull request) and by the weekly AWS list check, so both apply the same checks.
"""
