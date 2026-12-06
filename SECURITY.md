# Security

## Reporting a problem

Please report security problems privately, not in a public issue: use **Report a vulnerability** on the repository's [Security tab](https://github.com/ThiliX/RiftPanel/security/advisories/new). Include what you found, how to reproduce it, and the RiftPanel version.

You'll get a reply as soon as possible. Fixes go into a new release, and the report is credited unless you'd rather not be named.

## Supported versions

Only the latest release gets security fixes.

## What RiftPanel protects

- **Comic files are untrusted.** Archives are checked for unsafe paths, encrypted entries, oversized and "zip bomb" contents before anything is read. Only JPG, PNG and WEBP pages are decoded, with a pixel limit. XML with entity tricks is refused.
- **The internet is off until turned on.** RiftPanel can only reach an approved list of sites (or the exact servers you add), checks every redirect, uses Windows' own secure connections, and never sends a key or password to another host.
- **Keys and passwords** are locked with Windows data protection, including server addresses that carry a key.
- **Nothing is collected.** See [PRIVACY.md](PRIVACY.md).

Every change runs the tests on Windows and is scanned for known vulnerabilities in its libraries (pip-audit), risky code (CodeQL) and committed secrets (gitleaks); the scans also run weekly.

Release builds use the exact library versions in [packaging/constraints.txt](packaging/constraints.txt). Each release lists the SHA-256 checksums of its files, so you can check a download is genuine.
