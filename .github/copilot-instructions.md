# Copilot instructions — Givee Steam Cards Collector

## Project goal

Build a reliable, controlled automation system for Givee.club giveaways, with primary interest in Steam games that have Steam Trading Cards.

The project is research-first. Do not choose an implementation architecture before the current Givee mechanics and constraints are evidenced.

## Read first

Before changing code, read:
1. `docs/ПАМЯТЬ-ПРОЕКТА.md`
2. `docs/ТЕКУЩИЙ_СТАТУС.md`
3. `docs/ЖУРНАЛ-ИЗМЕНЕНИЙ-ПРОЕКТА.md`
4. `docs/ПЛАН-ПРОЕКТА.md`
5. the relevant specification/architecture/research documents
6. existing source and tests related to the requested change

Do not replace repository evidence with assumptions.

## Current Stage 16 reality

The current Givee verification implementation is browser-first.

Confirmed DOM flow:
`.event-action-buttons .glyphicon-refresh`
→ normal DOM click
→ `.event-action-checking .glyphicon-refresh`
→ wait for the Givee checking state to finish.

Current adapter:
`src/givee_collector/givee_verification.py`

Current statuses:
- `SUCCESS`
- `FAILED`
- `SKIPPED`
- `NEEDS_USER_ACTION`

The adapter deliberately does NOT implement a guessed Givee HTTP verification API.

Do not revive the historical `/action/check/{action.id}` flow as a current backend contract unless new evidence proves it.

Current observed Givee routes such as `/ru/event/check`, `/ru/event/submit/event_action`, and `/ru/event/claim_reward` are observations only. Their request bodies and response schemas remain UNKNOWN unless verified from current runtime evidence.

## Givee verification rules

- Do not invent selectors, endpoints, payloads, IDs, response schemas, or task semantics.
- A click is not proof of successful completion.
- Prefer Givee's normal UI/browser flow when the backend contract is unknown.
- If authentication or mandatory manual confirmation is required, return/propagate `NEEDS_USER_ACTION`.
- Do not bypass anti-bot protection, authentication, SMS/phone verification, or other access controls.
- CAPTCHA handling is permitted through the project's explicitly approved 2Captcha provider when configured and when the normal service flow presents a supported challenge. This means solving the presented challenge, not skipping it, forging success, fabricating a token, or circumventing anti-bot controls. If the provider is unavailable or the challenge is unsupported, stop safely and return/propagate `NEEDS_USER_ACTION`.
- Never fake task completion.
- Never claim reward success without external confirmation.
- Do not automate reward claiming until the exact safe flow is proven separately from verification.

## Account and secret isolation

Never put real:
- passwords
- Steam Guard secrets/codes
- MaFiles
- cookies
- browser profiles
- session tokens
- API keys
- personal account databases
- unredacted logs

into source control, tests, fixtures, or ordinary logs.

Keep account-specific state isolated. Do not mix cookies, session state, profiles, configuration, history, or results between accounts.

## Coding rules

- Make the smallest safe change.
- Preserve working code.
- Prefer existing abstractions over new architecture.
- Do not rewrite modules without evidence that it is necessary.
- Use explicit types and small functions.
- Add or update tests for every substantial behavior change.
- Fix root causes, not symptoms.
- Keep backward compatibility where practical.
- Do not add a dependency unless it is necessary and its license/support are checked.

## Testing

For substantial changes, test at least:
- filtering behavior
- Steam Trading Cards detection
- reward classification
- duplicate prevention
- account isolation
- error handling
- result/history persistence

For browser automation:
- keep unit tests independent from real accounts;
- use mocked/fake browser objects where practical;
- separate live E2E tests from ordinary CI tests;
- never put real credentials into fixtures.

## Documentation

After every substantial project change update the relevant documentation.

At minimum, keep these synchronized when the change affects project state:
- `docs/ТЕКУЩИЙ_СТАТУС.md`
- `docs/ЖУРНАЛ-ИЗМЕНЕНИЙ-ПРОЕКТА.md`
- `docs/ПАМЯТЬ-ПРОЕКТА.md`

If architecture changes, update the relevant architecture decision document.

Record UNKNOWN items explicitly. Historical observations must not be presented as current verified behavior.

## GitHub workflow

Use a dedicated branch for changes and a Pull Request into `main`.

PR description should state:
- goal
- changed files
- tests/checks performed
- known limitations
- security/secret review

Do not silently modify `main` for normal development work.

## Working style

Before coding:
1. inspect the relevant existing implementation;
2. identify what is proven versus unknown;
3. choose the smallest change that advances the current stage;
4. implement;
5. add tests;
6. run available checks;
7. update documentation;
8. report exactly what is proven, what remains blocked, and the next step.

Do not optimize for producing a large diff. Optimize for a reliable, reproducible project.
