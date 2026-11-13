# ADR-0003: MaFile Vault Key Management

Статус: решения пользователя приняты; crypto implementation предварительная.

## Решения пользователя
- один master password;
- recovery key отсутствует;
- пароль при каждом запуске;
- auto-lock 15 минут;
- закрытие Collector блокирует Vault;
- Guard и sessions поддерживаются;
- отдельные account objects;
- DPAPI CurrentUser maintenance key разрешён;
- служебный ключ не расшифровывает Vault или backups.

## Проектная модель
Master Password → Argon2id → KEK → encrypted VRK envelope → VRK → HKDF purpose separation → account DEKs → AES-256-GCM objects.

Смена пароля переупаковывает VRK, не перешифровывает account payload.

## Открытые вопросы
Runtime/library compatibility, rotation при недоступном D:, crash recovery, nonce management, rollback protection, DPAPI loss.