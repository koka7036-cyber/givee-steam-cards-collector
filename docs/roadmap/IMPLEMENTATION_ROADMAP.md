# Implementation Roadmap

Статус: базовый 27-этапный план перенесён из исходного исследовательского документа. Дополнительные workstreams не заменяют его.

## Этап 0. Подготовка окружения
Получить воспроизводимое окружение; выбрать и зафиксировать runtime, package manager, browser/engine, SQLite, Git, secret config и test framework. Конкретные версии и установку определить после исследования. Stop: окружение запускается и тестовый проект работает.

## Этап 1. Изучение реального Givee
Исследовать текущий UI на тестовом аккаунте и одной реальной раздаче. Получить URL, ID, type, reward, game, tasks, verification, CAPTCHA. Не угадывать selectors/API. Stop: понятен полный жизненный цикл.

## Этап 2. Исследование GiveawayCompanion
Проверить лицензию, integration, handlers, Steam, selectors, verification, CAPTCHA. Не копировать без проверки. Stop: карта task types/UI mechanics.

## Этап 3. Фиксация технологии
После 1 и 2 выбрать language, browser automation, HTTP client, SQLite, tests, logging, config и CAPTCHA integration. Stop: стек подтверждён исследованием и тестовой установкой.

## Этап 4. Каркас проекта
Минимальная структура и запуск, без сложной реализации.

## Этап 5. Givee Client
Открыть Givee, проверить авторизацию, получить список events и открыть конкретное событие.

## Этап 6. Discovery
Получить EventCandidate. Проверить несколько events, duplicates, unavailable и malformed event.

## Этап 7. Event Analyzer
Нормализовать Promo/Raffle, Steam, reward, game и tasks. Не выполнять задания.

## Этап 8. Steam AppID Resolver
Получить AppID и проверить соответствие игре.

## Этап 9. Steam Trading Cards Checker
Реализовать YES/NO/UNKNOWN и протестировать отдельно.

## Этап 10. Filter Engine
Конфигурируемые фильтры, объяснение выбора/пропуска.

## Этап 11. Discovery Pipeline
Соединить Givee, Discovery, Analyzer, AppID, Cards и Filter. Объяснять, какие раздачи подходят и почему.

## Этап 12. Task Parser
Открыть выбранную раздачу и нормализовать реальные tasks. Не выполнять.

## Этап 13. Task Capability Registry
Определить supported/partial/unsupported/manual. Unknown required task блокирует reward.

## Этап 14. CaptchaService
Отдельный CAPTCHA layer и provider adapter. Разрешение Givee сообщено пользователем — USER_REPORTED до проверки. Секрет только в backend/runtime secret storage. Timeout, polling, bounded retries, error handling.

## Этап 15. Первый Task Handler
Выбрать один исследованный допустимый Steam task. Сначала проверить состояние, затем выполнить и проверить.

## Этап 16. Givee Verification
Подтвердить результат. Клик не SUCCESS. При задержке WAITING_VERIFICATION.

## Этап 17. Следующие Steam handlers
Добавлять по одному: Wishlist, Follow, Group. Для каждого test, verification, integration test.

## Этап 18. Task Engine
Объединить handlers и последовательность. Required tasks подтверждены.

## Этап 19. Reward Engine
Сначала доступная Promo-награда. Raffle отдельно после изучения flow.

## Этап 20. SQLite State
Сохранить accounts, events, event_accounts, tasks, task_attempts, rewards. Без секретов.

## Этап 21. Idempotency
Защита от повторной обработки по event_id + account_id.

## Этап 22. Error Handling
Ограниченные retries, FAILED, SKIPPED, WAITING_VERIFICATION, NEEDS_USER_ACTION и классификация ошибок.

## Этап 23. Logging
Структурированные безопасные логи.

## Этап 24. Полный вертикальный тест
Одна подходящая раздача: discovery, filter, AppID, Cards, tasks, permitted actions, verification, reward, SQLite, COMPLETED.

## Этап 25. Повторный запуск
Второй запуск не получает reward повторно.

## Этап 26. Recovery Test
Аварийно завершить процесс после части задач и продолжить из сохранённого состояния.

## Этап 27. MVP Acceptance
Проверить happy path, допустимый CAPTCHA flow, already completed, unknown task, Givee error, verification delay и crash recovery.

## Дополнительные workstreams
- Givee Account Onboarding: mailbox, email, Steam linking, adult preference.
- MaFile Vault: Crypto Core, importer, backup/restore, retention.
- Связь Givee Account ID ↔ SteamID64.
- Один account end-to-end с Vault.
- Multi-account.
- Long-running operation, monitoring и recovery.
- GitHub Actions после фиксации runtime/dependencies.

Переход к массовой обработке только после одного полного цикла на одном тестовом account. Каждый этап имеет GitHub Issue, branch и PR.