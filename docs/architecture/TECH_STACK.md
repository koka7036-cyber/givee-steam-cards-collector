# Технологический стек — решение этапа 3

**Дата:** 14 ноября 2026
**Статус:** предложен по результатам Stage 1 + Stage 2; до реализации должен быть подтверждён минимальным CI smoke test.

## 1. Решение

| Область | Выбор | Причина |
|---|---|---|
| Язык | Python | Подходит для orchestration, HTTP, SQLite, тестов и Windows runtime |
| Runtime | Python 3.13 | Консервативная версия с широкой ecosystem compatibility; не привязываемся к локально сообщённому Python 3.15 |
| Browser automation | Playwright | Givee использует авторизованный браузерный интерфейс, динамические task controls и client-side verification |
| HTTP | httpx | Для read-only/public HTTP и отдельных API-like запросов, где браузер не нужен |
| SQLite | stdlib sqlite3 | Минимум зависимостей, локальное state storage |
| Tests | pytest | Unit + integration-style tests, хорошо подходит для CI |
| Config | environment variables + typed application config | Секреты не в репозитории; runtime settings отделены от кода |
| Logging | stdlib logging + structured JSON formatter на уровне приложения | Без секретов, пригодно для audit/history |
| CAPTCHA | отдельный provider interface; первый адаптер — 2Captcha | Не смешивать CAPTCHA provider с Givee client/task handlers |
| Persistence | SQLite | Операционное состояние и история; секреты/сессии туда не помещать |
| Browser account isolation | отдельный Playwright BrowserContext/profile storage per account | Не смешивать cookies/session state между аккаунтами |
| CI | GitHub Actions | Воспроизводимые unit/smoke tests; реальные аккаунты и MaFile не используются |

## 2. Почему Playwright

Выбор сделан не заранее, а после исследования.

Givee:
- требует авторизованного интерфейса для task actions;
- использует динамическую клиентскую проверку;
- имеет task-specific controls, которые не раскрываются полностью в анонимном HTML;
- использует финальную HTML form и CAPTCHA widget;
- содержит delayed verification/pending states.

Поэтому HTTP-only клиент недостаточен как единственный механизм для полного жизненного цикла.

При этом HTTP client остаётся отдельным инструментом для публичного чтения и тех запросов, где браузер не нужен.

Selenium не выбирается для MVP: исследование не выявило требования, для которого Selenium даёт преимущество перед Playwright.

## 3. Почему Python 3.13

Не использовать исторически сообщённую локальную версию Python 3.15 как архитектурное требование.

Для MVP важнее предсказуемая совместимость библиотек и GitHub Actions. Python 3.13 выбран как консервативная baseline. Если CI или нужная библиотека покажет объективную необходимость другой версии, решение пересматривается отдельным ADR.

## 4. Почему SQLite

На MVP не нужен внешний database server.

SQLite подходит для:
- accounts;
- events;
- event_accounts;
- tasks;
- task_attempts;
- verification_attempts;
- rewards;
- audit_log.

Для секретов SQLite запрещён.

## 5. CAPTCHA

Collector получает интерфейс CaptchaProvider и первый адаптер TwoCaptchaProvider.

Givee-specific logic не должна знать детали API 2Captcha.

Ключ 2Captcha хранится только во внешней конфигурации/secret storage и не попадает в logs, SQLite, fixtures или commits.

Использование CAPTCHA ограничивается разрешённым пользовательским сценарием. Обход CAPTCHA, anti-bot, SMS/phone verification и иных обязательных защит не реализуется.

## 6. Browser/account isolation

Один аккаунт = отдельный browser context/storage state.

Не смешивать:
- cookies;
- localStorage/session state;
- browser profile;
- Givee account state;
- Steam account state;
- task history.

Для CI используются только synthetic fixtures.

## 7. Что НЕ выбираем

- Selenium — без выявленной необходимости.
- Docker/Kubernetes — преждевременно для single-account MVP.
- PostgreSQL/MySQL — преждевременно для локального operational state.
- Celery/Redis — преждевременно до доказанного long-running workload.
- сложный ORM — не нужен на первом вертикальном цикле; stdlib sqlite3 проще и прозрачнее.
- прямое копирование GiveawayCompanion — запрещено решением Stage 2.

## 8. Минимальные зависимости MVP

Планируемый runtime:
- playwright;
- httpx;
- pytest.

Остальные зависимости добавлять только при конкретной необходимости.

## 9. Проверка этапа 3

Следующий CI smoke test должен:
1. создать Python 3.13 environment;
2. установить зафиксированные зависимости;
3. импортировать application package;
4. выполнить простой pytest;
5. проверить sqlite3;
6. не использовать реальные Givee/Steam credentials.

**Стоп-критерий Stage 3:** выбранный стек воспроизводимо устанавливается и проходит smoke test в GitHub Actions.

## 10. Риски

- Givee может изменить DOM/client-side flow → selectors должны быть изолированы и покрыты tests/fixtures.
- Playwright browser binaries увеличат CI time → browser tests не запускать на каждом unit-test job без необходимости.
- Steam/Givee могут ограничивать частоту → rate limits и retries проектировать отдельно.
- 2Captcha может иметь свои API/errors → provider adapter и explicit failure states.
- Python ecosystem может изменить совместимость → версии фиксируются после smoke test.

## 11. Следующий этап

После принятия этого документа:
1. создать минимальный application skeleton;
2. создать CI smoke test;
3. зафиксировать зависимости;
4. только затем переходить к Givee Client.

До этого реальные Givee/Steam действия не выполняются.