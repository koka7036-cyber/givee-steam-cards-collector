# Test Plan

Статус: план. Тесты ещё не реализованы и не запускались.

## Unit
- event normalization/duplicates;
- AppID resolution and matching;
- Cards YES/NO/UNKNOWN;
- filters/reason codes;
- task parser and required flags;
- capability registry;
- idempotency;
- reward state transitions;
- MaFile schema validation;
- crypto wrong password/tampering/key separation/rotation;
- transaction journal.

## Integration
- Givee discovery;
- Promo/Raffle parsing;
- Steam AppID and Cards source;
- Givee task verification;
- account onboarding read-back;
- NebulaAuth test export;
- Steam Guard/session test path on a user-controlled test account;
- CAPTCHA mock/provider timeout;
- SQLite persistence;
- backup/restore;
- DPAPI CurrentUser on Windows.

## End-to-end
- discovery to filtered candidate;
- one Promo full cycle;
- Raffle when flow understood;
- unknown required task safe-stop;
- verification delay;
- repeat run without duplicate reward;
- crash/restart;
- no cross-account data leakage.

## Fault injection
Wrong password, damaged envelope/ciphertext, wrong Vault ID, damaged index, missing DPAPI key, unavailable D:, disk full, interrupted snapshot/rotation, restore of old snapshot with tombstone.

## Evidence
Test ID, runtime, fixture version, expected/actual, PASS/FAIL/SKIPPED, sanitized evidence. No secrets in logs/artifacts.

## CI
GitHub Actions deferred until runtime and dependencies chosen. Windows DPAPI tests require Windows runner.