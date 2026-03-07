# Security Test Scripts

This directory contains manual and CI-optional security probes for launch hardening.

## Scripts

- `tests/security/pentest_http.py`
  - Payload sanitization probes
  - Basic auth bypass attempts
  - Rate-limit stress check
- `tests/security/k6_abuse_profile.js`
  - k6 workload for API abuse and high-frequency request patterns

## Usage

```bash
pytest tests/security -q
python tests/security/pentest_http.py --base-url http://localhost:8000
k6 run tests/security/k6_abuse_profile.js
```

`pytest` covers deterministic security regression scenarios in CI/local runs.
The script-based checks are non-destructive and intended for staging environments.
