# Contributing

Contributions should advance a demonstrated compatibility need and include
reproducible tests. Read the [architecture decisions](docs/architecture.md)
and [compatibility matrix](COMPATIBILITY.md) first.

## Local development

Run `make test` for native checks. With Clang, lld-link and Wine installed,
run `make integration-test` and `make integration-v2`. The latter checks
real Windows clients and Linux dispatch records. See [GUI.md](GUI.md) for
graphics prerequisites and manual hardware testing.

Keep changes focused. Prefer Wine's existing implementations for general
Windows behavior. Add a Windows test for a new bridge API and verify the
Linux handler receives the call. Update the matrix with the tested scope.

## Pull requests and reports

Describe the problem, reproduction, expected behavior, actual results and
commands run. Include relevant versions and sanitized excerpts only. Never
commit credentials, private paths, full personal logs, Wine prefixes,
proprietary binaries or downloaded dependency packages.

Do not modify Roblox binaries or bypass, disable or interfere with
Hyperion or other protections. Report uncertain startup causes as unknown.

The source license is pending. Discuss licensing before contributing code
that requires redistribution rights. Identify the license and origin of any
third-party material.
