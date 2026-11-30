# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `1.0.x` | Yes |
| `< 1.0.0` | No |

## Reporting a Vulnerability

Please report any security issues responsibly to the repository maintainer via GitHub Security Advisories (`subki72/ecommerce-cohort-retention-analysis`) rather than opening public issues with exploit payloads.

## Hardening Controls

- `.env` and credential keys (`*.pem`, `*.key`) are strictly excluded via `.gitignore`.
- Container images run as non-root `appuser` (`UID 10001`) on `python:3.11-slim`.
- Automated dependency updates (Dependabot), Semgrep SAST, and Trivy container scans execute in CI.
