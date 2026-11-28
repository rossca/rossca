# Security and privacy policy

## Reporting a vulnerability

Please report vulnerabilities privately with GitHub's **"Report a vulnerability"**
(Security Advisories) on this repository. Do not open a public issue. We aim
to acknowledge reports within 7 days.

## Privacy guarantees of the current build (v0.1.0)

* All processing is local. The application makes **no network requests**.
* No account and no telemetry.
* Camera frames stay in memory. Nothing is written to disk except settings and text logs; logs never contain image data.
* No continuous recording exists, and snapshots are disabled.
* The microphone is never accessed.
* A camera indicator is visible on every page while the camera is open, and the device is released on stop and on exit.

## Planned safeguards

* Model downloads (Phase 3): opt-in only, HTTPS, pinned SHA-256 checksums.
* Plugins (Phase 9): declared permissions, out-of-process execution. A Python subprocess is **not** a complete security sandbox; plugins must still be trusted code.
* Automations (Phase 8): allow-listed actions only, no shell execution, and confirmation before any sensitive Windows permission.
* Dependency auditing (`pip-audit`) in CI (Phase 11).
