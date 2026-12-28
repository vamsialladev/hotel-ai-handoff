# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/). Versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- README in the portfolio order: value line, demo video slot, "Try it live" with the wake note, At a glance, the
  problem, Business value, Design at scale, Limitations and roadmap, Skills demonstrated.
- `scripts/record_demo.py` records a captioned screen recording with no AI voice.

### Added

- `scripts/demo_check.py`: asks each of the five live demos one question in a browser and tells a model's answer from
  a fallback, which the daily health check can't. $0.50 cap, held before a question is sent; a dry run opens the pages
  and sends nothing. Started by hand only. Run on 2026-12-27: 5 of 5 answered. Read against each app's own data, three
  answers are right, one left out an exception, and the web research brief wasn't checked line by line
  (`reports/demo-check/CHECKED.md`).
- gitleaks (CI and pre-commit), pip-audit in CI, `.env.example`, a Dockerfile for the health check, OWASP LLM Top 10
  mapping in SECURITY.md.

## [1.0.0] - 2026-10-15

### Added

- Handoff package for the simulated hotel group's three AI systems: README, architecture, decision index, eight
  runbooks, SLOs and budgets, staff guides for both apps, an admin guide, a security and privacy summary, a readiness
  checklist with evidence links and a 30/60/90-day plan.
- Daily health check (GitHub Action) that tells "asleep" (free hosting) from "down" and opens one `health-alert`
  issue when an app needs a person; optional 24-hour error-rate check from the log database.
- CI: markdown lint, link check, health-check tests.
