# MaFile Vault — Technical Requirements Specification

Версия 1.0. Пользовательские решения согласованы; техническая архитектура предварительная, реализация и испытания не выполнены.

## 1. Назначение
Отдельное зашифрованное хранилище Steam Guard и сохранённых Steam sessions для Collector. Поддерживает Guard и session modes, NebulaAuth import, аккаунтную изоляцию, master password, backup/restore, archive/delete и retention.

## 2. NebulaAuth
Источник: NebulaAuth 2.0.0. По скриншотам пользователя внутреннее шифрование включено, мастер-пароль запрашивается при запуске. Save Steam passwords toggle включён, счётчик сохранённых паролей показывал 0. UI показывал 41 аккаунт, пользователь ранее оценил количество как 40; фактическое число — количество уникальных SteamID64 после импорта.

Выбрана Hybrid модель:
- NebulaAuth остаётся отдельным desktop helper;
- Collector владеет собственным Vault;
- импорт только через явный export/import;
- continuous/bidirectional sync отсутствует;
- NebulaAuth не является runtime dependency.

Поддержка: стандартный .maFile JSON и ZIP. Внутренний .mafile.encrypted NebulaAuth v1 напрямую не читается.

Экспортированные стандартные MaFile могут быть plaintext даже при включённом внутреннем шифровании NebulaAuth.

## 3. Поля
- shared_secret — Steam Guard codes;
- account_name — account identity;
- steamid — Steam ID;
- access_token — session data, если присутствует;
- refresh_token — renewal data, если присутствует.

Фактическую вложенность session tokens проверить по test export. Нельзя выдумывать схему. Отсутствие session не должно блокировать доступный Guard path; отсутствие shared_secret должно быть явно отражено. identity_secret, device_id, revocation_code не обязательны в v1.

## 4. Import Pipeline
Protected staging → format/schema validation → SteamID64 normalization → shared_secret validation without logging → session data parsing → duplicate detection → compare with existing object → encrypt → save object → transactional manifest/index update → import report → remove plaintext staging within OS capabilities.

Results: IMPORTED, DUPLICATE, INVALID, MISSING_SESSION, NEEDS_REVIEW, FAILED. Ошибка одного файла не останавливает остальные. Первый тест — один account. Изменённые secret/tokens не перезаписывать автоматически.

## 5. Account Isolation
Primary key: SteamID64. У каждого account случайный Object ID, не раскрывающий SteamID64/login. Givee Account ID ↔ SteamID64 — однозначная связь. Один SteamID64 — не более одной конфликтующей auth operation одновременно.

## 6. Lifecycle
ACTIVE, DISABLED, ARCHIVED, DELETION_PENDING, DELETED. При удалении всегда спросить: archive или окончательно удалить. Для окончательного удаления — второе подтверждение. Archive исключает аккаунт из работы, сохраняет secrets encrypted и допускает восстановление. History хранится отдельно. Удаление локальных данных не отзывает Steam sessions на стороне Steam.

## 7. Master Password
- один мастер-пароль для Vault и backups;
- recovery key отсутствует;
- пароль при каждом запуске Collector;
- пароль не сохраняется и не логируется;
- auto-lock через 15 минут пользовательского бездействия;
- закрытие Collector блокирует Vault;
- повторный доступ требует пароль.

Потеря пароля означает невозможность открыть Vault и backups. Обход/восстановление не предусматривается.

## 8. Key Architecture
Проектная схема: Master Password → Argon2id → KEK → encrypted root-key envelope → VRK → HKDF-SHA256 purpose separation → per-account DEK → AES-256-GCM account object.

KEK защищает VRK. VRK не шифрует MaFile напрямую. Manifest имеет отдельный derived key. Account DEK случайный и хранится только wrapped. Для каждого назначения — отдельный derived key.

Кандидаты: Argon2id, HKDF-SHA256, AES-256-GCM, HMAC-SHA256, Windows DPAPI CurrentUser. Библиотеки/версии и параметры фиксируются только после compatibility и security testing.

AES-GCM: 96-bit nonce, 128-bit tag, nonce uniqueness per key, AAD includes Vault ID, Object ID, revision, purpose and format version.

## 9. Storage
Логические компоненты:
- vault.config — non-secret version/id/generation;
- key-envelope — KDF parameters and wrapped VRK;
- manifest.enc — encrypted Steam/Givee mappings and states;
- objects — immutable encrypted account revisions;
- transaction journal;
- maintenance index — opaque Object ID/revision/path/size/hash/generation with HMAC.

File names do not contain SteamID64 or login. Index contains no MaFile/token/decoded manifest, but may reveal object count, size and update pattern.

## 10. Password Rotation
Смена мастер-пароля должна переупаковывать VRK, а не перешифровывать account payloads.

- verify old password;
- accept new password twice;
- derive new KEK;
- create new Key Slot for same VRK;
- journal transaction state;
- update Key Slot in every managed snapshot folder;
- verify each copy;
- update main Vault;
- remove old slots only after verification;
- close transaction.

Если D: недоступен или хотя бы одна managed copy не обновлена — PASSWORD_ROTATION_PENDING. Старый пароль сохраняется до завершения всей операции. External copies outside Collector control не обновляются.

Нужны interruption tests: power loss, disk full, damaged folder, failed old-slot removal.

## 11. DPAPI Maintenance Key
Пользователь разрешил внутренний служебный ключ Windows DPAPI. Использовать CurrentUser; не использовать LocalMachine. Ключ случайный, независимый, не включать в Vault backups.

Не может расшифровать VRK, manifest, MaFile или session tokens. Используется для HMAC ledger/index и maintenance.

Worker может проверять индекс, получать opaque Object ID, копировать/удалять encrypted objects и вести cleanup state. Не может открыть Vault.

DPAPI CurrentUser не изолирует от malware в том же Windows user context. Административный сброс пароля Windows может сделать DPAPI material недоступным. При потере ключа maintenance останавливается, новый ключ автоматически не создаётся поверх старого состояния.

## 12. Tombstone Ledger
Отдельный от backup folders ledger:
- Vault ID;
- Object ID;
- deleted_at_utc;
- retention_until_utc;
- sequence;
- previous MAC;
- current MAC.

Никаких SteamID64, login или secrets. HMAC-SHA256 обеспечивает authenticity/integrity, но не предотвращает rollback всего Windows profile/system state. Для сильной rollback resistance нужен внешний trusted monotonic anchor, пока не выбран. Tombstones сохраняются на жизнь Vault.

## 13. Retention
30 календарных дней с подтверждения окончательного удаления.
- объект сразу удаляется из working Vault;
- новые snapshots его не содержат;
- старые snapshots сохраняют его до срока;
- после срока удалить все его revisions из всех managed backup folders;
- при недоступности D: — DELETION_PENDING и уведомление;
- после восстановления доступа очистку повторить;
- tombstone сохраняется;
- восстановление старого snapshot не возвращает удалённый объект в ACTIVE.

Гарантируется logical deletion из managed files, не physical SSD cell erasure. Внешние пользовательские копии вне контроля Collector.

## 14. Backup
- ежедневно, 03:00, Europe/Moscow;
- 30 папок/snapshots;
- D: на том же физическом SSD;
- копировать уже encrypted objects без decrypt/re-encrypt;
- encrypted manifest как opaque file;
- key-envelope в каждом snapshot;
- snapshot index с Object ID, revisions и hashes.

Retries от первой попытки: immediately, +15 min, +60 min. После трёх ошибок — notification, error record, retain last successful snapshot. Parallel backups запрещены.

Если компьютер выключен — одна missed copy при следующем запуске Collector, не отдельная копия за каждый пропущенный день.

Фоновое резервирование независимо от окна Collector, пока текущий Windows user logged in. При Windows logoff worker не гарантирован.

## 15. Consistent Snapshot
Immutable revisions и generation number:
1. capture generation и список Object ID/revision из authenticated maintenance index;
2. pin selected revisions against deletion;
3. copy ciphertext;
4. verify sizes/hashes;
5. publish completed snapshot with commit marker;
6. release pins.

Технологию atomic publish и snapshot pinning доказать тестами. Простое copy без generation consistency запрещено.

## 16. Disk Full
Не создавать неполный snapshot; не удалять последнюю успешную копию; не удалять неистёкшие данные ради места; разрешена штатная очистка истёкших данных; уведомлять; применять retry schedule.

## 17. Restore
Ежемесячный isolated restore test после ввода мастер-пароля:
- выбрать last successful copy;
- восстановить во временную область;
- проверить envelope, manifest, object AEAD;
- проверить index и актуальный tombstone ledger;
- исключить tombstoned objects до activation;
- без Steam login и account activation;
- удалить тестовую область.

Results: RESTORE_TEST_SUCCESS, RESTORE_TEST_FAILED, RESTORE_TEST_PENDING. При fail — critical alert, last successful copy retained, повтор после устранения причины. Ежедневная дополнительная проверка backups не выполняется.

## 18. Windows Worker
Используется интерактивный контекст текущего пользователя. Locked screen допустим, если user остаётся logged in. При logoff worker не гарантируется. S4U не выбирать без доказательства требуемого доступа к DPAPI и файлам.

## 19. Tests
- correct/wrong password;
- tampered envelope/ciphertext;
- wrong Vault ID;
- key separation;
- password rotation;
- Guard-only/session-present import;
- duplicates/changed secret;
- snapshot generation consistency;
- backup retries/disk full;
- DPAPI key loss;
- tombstone retention;
- restore old snapshot;
- restart/crash recovery;
- no secrets in logs.

## 20. Open Risks
Совместимость криптобиблиотеки/runtime, transactional rotation across 30 snapshots, ledger rollback, DPAPI profile reset/migration, locked screen worker behavior, NTFS snapshot/publish behavior, actual NebulaAuth session shape, Steam session refresh semantics, all-revision retention cleanup и потеря SSD остаются непроверенными.

Конец спецификации.