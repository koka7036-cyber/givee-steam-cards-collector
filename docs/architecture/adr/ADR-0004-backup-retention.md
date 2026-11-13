# ADR-0004: Backup and Retention

Статус: параметры пользователя утверждены, реализация предварительная.

- ежедневно 03:00 Europe/Moscow;
- 30 отдельных snapshot folders;
- D: на том же физическом SSD;
- retry immediately, +15 min, +60 min from first attempt;
- одна catch-up copy при следующем запуске Collector;
- копировать ciphertext без decrypt/re-encrypt;
- consistent snapshot поколения Vault;
- ежемесячный restore test;
- critical alert при failed restore test;
- 30 календарных дней для удалённого аккаунта;
- physical SSD cell erasure не гарантируется.

Не хватает технического доказательства snapshot pinning, atomic publish, cleanup при заблокированном Vault, password rotation across 30 snapshots, DPAPI loss и ledger rollback.