# Acceptance Criteria

## Product
- [ ] Promo and Raffle distinguished.
- [ ] Event ID/URL normalized.
- [ ] AppID matches actual game.
- [ ] Cards status YES/NO/UNKNOWN.
- [ ] Filter reason recorded.
- [ ] Dynamic tasks parsed.
- [ ] Unknown required task blocks reward.
- [ ] SUCCESS requires external verification.
- [ ] Reward claim idempotent.
- [ ] State survives restart.
- [ ] Logs contain no secrets.

## Account onboarding
- [ ] Email confirmed.
- [ ] Correct Steam identity linked.
- [ ] Adult preference «Показывать».
- [ ] Setting read-back verified.
- [ ] READY gate enforced.

## Vault
- [ ] One MaFile imported.
- [ ] Secrets encrypted at rest.
- [ ] Wrong master password denied.
- [ ] Account key isolation passes.
- [ ] Guard/session paths tested as applicable.
- [ ] Password rotation survives interruption.
- [ ] Backup snapshot is consistent.
- [ ] Restore test passes.
- [ ] Tombstone retention prevents reactivation.
- [ ] DPAPI loss fails closed.

## Multi-account
- [ ] Cookies/profile/session isolated.
- [ ] Same Steam account operations serialized.
- [ ] Different accounts parallel within configured limit.
- [ ] One account failure does not corrupt another.

## GitHub
- [ ] Meaningful changes use branch + PR.
- [ ] Requirements docs updated.
- [ ] Evidence/tests linked.
- [ ] No secrets or real account fixtures committed.

Milestone complete only after evidence is reviewed and PR merged.