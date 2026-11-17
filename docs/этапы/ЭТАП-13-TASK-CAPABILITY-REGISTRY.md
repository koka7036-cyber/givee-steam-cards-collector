# Этап 13 — Task Capability Registry

## Статус

**Завершён 17 ноября 2026.**

PR #43 смержен в main. CI №206 завершился успешно.

## Результат

Добавлен консервативный TaskCapabilityRegistry.

Registry содержит capability для всех текущих TaskType:
- EMAIL_CONFIRMATION;
- STEAM_LEVEL;
- STEAM_PLAYTIME;
- STEAM_DEMO_PLAYTIME;
- STEAM_WISHLIST;
- STEAM_FOLLOW_GAME;
- STEAM_FOLLOW_CURATOR;
- STEAM_GROUP;
- DISCORD;
- UNKNOWN.

До появления подтверждённых Task Handler все возможности имеют статус UNSUPPORTED.

Это намеренное безопасное состояние: parser определяет тип задания, но не доказывает возможность его выполнения.

UNKNOWN также блокируется.

SUPPORTED не используется без реального handler-а и метода фактической проверки.

## Тесты

Проверено:
- полный состав текущих TaskType;
- консервативный статус до появления handler-ов;
- блокировка обязательного неподдерживаемого задания;
- блокировка UNKNOWN;
- отсутствие состояния SUPPORTED без handler-а.

## Стоп-критерий

- registry содержит все текущие TaskType — выполнено;
- для каждого типа определён capability/status — выполнено;
- неизвестные типы блокируются — выполнено;
- registry покрыт unit-тестами — выполнено;
- SUPPORTED не используется без реального handler-а — выполнено;
- внешние действия отсутствуют — выполнено.

**Stage 13 закрыт.**

Следующий этап: Stage 14 — CAPTCHA и MaFile Vault Foundation.
