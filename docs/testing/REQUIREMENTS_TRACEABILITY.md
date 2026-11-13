# Requirements Traceability Matrix

Статус: базовая матрица; ссылки на код и тесты добавляются по мере реализации.

| ID | Требование | Спецификация | Проверка | Статус |
|---|---|---|---|---|
| GSC-001 | Обнаружение Promo/Raffle | PRODUCT_SPEC §3-4 | discovery integration | Требует реализации |
| GSC-002 | AppID match | PRODUCT_SPEC §5 | resolver tests | Требует исследования |
| GSC-003 | Cards YES/NO/UNKNOWN | PRODUCT_SPEC §6 | cards checker tests | Требует исследования |
| GSC-004 | Configurable filters | PRODUCT_SPEC §7 | filter unit tests | Требует реализации |
| GSC-005 | Dynamic task parsing | PRODUCT_SPEC §8 | parser fixtures | Требует исследования |
| GSC-006 | Unknown required task safe stop | PRODUCT_SPEC §9-10 | task engine tests | Требует реализации |
| GSC-007 | Verify before SUCCESS | PRODUCT_SPEC §10-12 | integration tests | Требует исследования |
| GSC-008 | Promo/Raffle reward separation | PRODUCT_SPEC §13 | reward integration | Требует исследования |
| GSC-009 | Givee account onboarding | PRODUCT_SPEC §14 | onboarding E2E | Требует реализации |
| GSC-010 | Adult preference Показывать | PRODUCT_SPEC §14 | setting read-back | Требует исследования |
| GSC-011 | Account isolation | PRODUCT_SPEC §16 | isolation tests | Требует реализации |
| VAULT-001 | Master password, no recovery key | MAFILE_VAULT_SPEC §7 | crypto tests | Требует реализации |
| VAULT-002 | Per-account encrypted objects | MAFILE_VAULT_SPEC §8-9 | crypto/storage tests | Требует реализации |
| VAULT-003 | Guard and session support | MAFILE_VAULT_SPEC §3 | test MaFile | Schema unknown |
| VAULT-004 | DPAPI maintenance key | MAFILE_VAULT_SPEC §11 | Windows integration | Требует прототип |
| VAULT-005 | Password rotation | MAFILE_VAULT_SPEC §10 | fault injection | Не доказано |
| VAULT-006 | 30-day retention/tombstone | MAFILE_VAULT_SPEC §12-13 | restore/retention tests | Не доказано |
| VAULT-007 | Daily 30 snapshots | MAFILE_VAULT_SPEC §14-16 | backup tests | Требует реализации |
| VAULT-008 | Monthly restore test | MAFILE_VAULT_SPEC §17 | restore integration | Требует реализации |
| GIT-001 | GitHub-only work process | ADR-0005 | PR workflow check | Принято |
| GIT-002 | No secrets in repository | SECURITY.md | PR review/secret scan | Обязательное |

Правило: не помечать требование VERIFIED/COMPLETE без ссылки на проверяемый test result или evidence.