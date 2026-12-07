# Security Policy

## Privacy & Architecture Security Controls

- **Strict RAM-Only Camera Processing:** Webcam frames are held in memory only for landmark inference and are never rendered on screen, written to disk, or uploaded over a network.
- **Fail-Closed Authentication Coordinator:** When `SECURITY_REQUIRED = True` in `config.py`, `SecurityManager` denies interaction until face recognition, anti-spoofing liveness (`FailClosedLiveness` by default), and salted `scrypt` key verification (`KeyManager`) all succeed. Failed key attempts trigger timed lockout, and `security_logger.py` strips control characters to prevent log injection.
- **Strict External URL Allowlist:** All external links opened from the Settings / About UI validate against `external_links.is_allowed_external_url`, permitting only `https://` URLs on exact trusted hosts (`github.com`, `www.github.com`, `linkedin.com`, `www.linkedin.com`) and rejecting non-HTTPS schemes, embedded credentials, backslashes, custom ports, and lookalike domains.
- **Resilient Error Handling:** Browser-launch failures and untrusted URLs are logged cleanly and surfaced via localized fallback dialogs so users always know what happened without silent failure or secret leakage.

## Reporting a Vulnerability

If you discover a security or privacy issue, please report it privately via GitHub Security Advisories (Private Vulnerability Reporting) or contact the maintainer (`@moein1213`) before public disclosure.
