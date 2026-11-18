# Copilot repository instructions — Givee Steam Cards Collector

## Project
Research-first system for Givee.club events and Steam card-related workflows, with account isolation, MaFile Vault, verification/reward contracts, and controlled automation.

## Safety boundaries
- Research before implementation when external behavior is uncertain.
- Never bypass Givee/Steam verification, challenges, authentication controls, or required manual checks.
- Unknown mandatory actions must stop automation.
- Never commit MaFiles, Steam tokens, cookies, browser profiles, API keys, or real account data.
- Keep account isolation and recovery guarantees intact.
- Do not scale to multiple real accounts before the single-account/full-cycle contract is verified.
- Do not treat a UI click as proof of a completed external action.

## Validation
- Read the current status and relevant specifications before changing behavior.
- Prefer mocked/deterministic tests for external services.
- Document assumptions about external APIs and mark uncertain behavior as unresolved.
- Run the relevant test suite after changes.

## Git/PR safety
- Work in a branch and create a PR.
- Never merge automatically.
- Do not introduce real-account automation when the contract is still under research.
