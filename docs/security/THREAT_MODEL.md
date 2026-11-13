# Threat Model

## Assets
Givee/Steam identity, MaFile, shared_secret, access_token, refresh_token, cookies, browser profiles, CAPTCHA API key, master password, VRK/DEK, DPAPI key, deletion ledger, backups, audit history.

## Trust boundaries
1. GitHub — code/docs only.
2. Collector runtime — доступ к account data по правилам приложения.
3. Vault — encrypted secrets.
4. DPAPI maintenance — service metadata only.
5. Givee/Steam — external systems; state must be verified.
6. D: — encrypted snapshots на том же физическом SSD.

## Threats
- Secret accidentally committed: .gitignore, PR review, sanitized fixtures.
- Plaintext MaFile leak: minimal export, protected staging, no Git/chat/email.
- Account mix-up: unique SteamID64, separate objects/sessions/profiles and locks.
- Ciphertext tampering: AEAD, fail closed.
- Lost master password: no recovery key; possible reimport only from accessible NebulaAuth original.
- DPAPI key loss: stop maintenance; no automatic regeneration.
- Same-user malware: DPAPI CurrentUser is not isolation from malware in same user context.
- Ledger rollback: HMAC does not prevent restore of older valid Windows profile.
- SSD failure: Vault and D: may fail together.
- Partial rotation: transaction journal and PENDING.
- Inconsistent snapshot: immutable revisions, generation index, pins and commit marker.
- Unknown task: safe stop/NEEDS_USER_ACTION.

## Residual risks
- physical SSD cell erasure not guaranteed;
- external copies outside Collector control;
- CAPTCHA permission user-reported, not independently verified;
- Givee/Steam behavior can change.

При невозможности проверить integrity, identity или deletion state — остановиться, не создавать ключи и не активировать аккаунты автоматически.