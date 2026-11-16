# PROJECT_MEMORY — постоянный контекст Givee Steam Cards Collector

**Последнее обновление:** 16 ноября 2026  
**Репозиторий:** `koka7036-cyber/givee-steam-cards-collector`  
**Главная ветка:** `main`

Этот файл — долговременная точка восстановления контекста. Новый чат сначала читает его, затем `docs/PROJECT_STATUS.md`, `docs/PROJECT_CHANGELOG.md` и `docs/roadmap/IMPLEMENTATION_ROADMAP.md`.

## Цель

Создать надёжную автоматизацию Givee.club, которая:
- находит интересующие раздачи;
- фильтрует их по конфигурируемым критериям;
- приоритетно ищет Steam-игры со Steam Trading Cards;
- анализирует реальные требования конкретной раздачи;
- выполняет только допустимые и подтверждённые автоматизируемые задания;
- получает доступные награды;
- сохраняет результаты и историю;
- после успешного MVP поддерживает несколько заранее подготовленных аккаунтов;
- в будущем работает длительно и восстанавливается после сбоев.

## Главные правила

1. Сначала исследование, потом архитектура, потом реализация.
2. Не перескакивать через стоп-критерии.
3. Сначала один аккаунт → одна раздача → полный цикл → повторный запуск → recovery.
4. Не переписывать рабочий код без необходимости.
5. Не выдумывать API, селекторы или поведение Givee/Steam.
6. После существенного изменения запускать проверки.
7. Не масштабировать до доказанного полного цикла.

## Безопасность

Не реализовывать:
- обход CAPTCHA;
- обход антибот-защиты;
- обход SMS/телефонной верификации;
- подделку выполнения заданий;
- кражу/перехват аккаунтов;
- обход ограничений сервисов.

Результаты действий:
`SUCCESS`, `SKIPPED`, `FAILED`, `WAITING_VERIFICATION`, `NEEDS_USER_ACTION`.

Если обязательное действие требует ручного подтверждения — безопасно остановиться.

Не хранить в Git или обычных логах пароли, cookies, session tokens, MaFile, Guard-коды, CAPTCHA tokens, API keys.

## Аккаунты

Изолировать между аккаунтами:
- cookies;
- session state;
- browser profiles;
- настройки;
- результаты;
- историю;
- блокировки/состояние.

`account_id` закладывается в постоянное состояние с первого этапа SQLite, даже при одном аккаунте.

## Фильтрация

Первый приоритет:
- `platform=Steam`;
- `event_type=Promo`;
- `reward=Steam`;
- `trading_cards=YES`.

Фильтры конфигурируемые. Название раздачи не является достаточным доказательством. По возможности проверять игру через Steam или другой надёжный источник.

Каждый пропуск имеет причину, например `SKIPPED / NO_TRADING_CARDS`.

## Что установлено по Givee

Исследование проведено на публичных и предоставленных авторизованных данных.

Подтверждено:
- существуют Promo и Raffle;
- Promo ориентированы на доступную/мгновенную награду, Raffle имеют розыгрышный механизм;
- типы заданий различаются;
- некоторые проверки могут быть отложенными;
- финальная форма события использует hCaptcha;
- login/registration используют отдельный reCAPTCHA v3 поток;
- client-side code содержит одиночные проверки и polling для групповых проверок;
- публичный HTML не раскрывает все task-specific action IDs и backend payload;
- реальные POST-проверки и получение награды в исследовании не выполнялись;
- Discord полностью исключён из Collector по решению владельца.

Детали: `docs/research/GIVEE_RESEARCH.md`.

## Steam Trading Cards

Основной исследованный источник — Steam Store AppDetails, category id=29. Результаты: `YES`, `NO`, `UNKNOWN`.

AppID игры-награды и AppID target-игры задания должны храниться отдельно. Наличие Cards у target не доказывает наличие Cards у игры-награды.

SteamDB используется как независимая сверка.

## GiveawayCompanion

`longnull/GiveawayCompanion` — только технический референс.
- лицензия MIT;
- Givee integration исследована;
- runtime-зависимостью Collector не является;
- код не копируется вслепую.

Детали: `docs/research/GIVEAWAY_COMPANION_REVIEW.md`.

## Технологический стек MVP

Зафиксирован:
- Python 3.13;
- Playwright;
- httpx;
- stdlib sqlite3;
- pytest;
- GitHub Actions;
- environment/secrets configuration;
- stdlib logging + structured JSON;
- CAPTCHA provider interface, первый адаптер — 2Captcha;
- отдельный Playwright BrowserContext/profile storage на аккаунт.

Не добавлять без доказанной необходимости Selenium, Docker/Kubernetes, PostgreSQL/MySQL, Celery/Redis или сложную ORM.

Детали: `docs/architecture/TECH_STACK.md`.

## Архитектура

```
Discovery
  ↓
Event Analyzer
  ↓
Steam AppID Resolver
  ↓
Steam Cards Checker
  ↓
Filter Engine
  ↓
Task Parser
  ↓
Capability Registry
  ↓
Task Execution
  ↓
Givee Verification
  ↓
Reward Engine
  ↓
SQLite State / Audit Log
```

Отдельно: Account Manager → isolated browser/session state → MaFile Vault.

Правила:
- Discovery не выполняет задания;
- Analyzer не выполняет задания;
- Execution не объявляет SUCCESS без внешней проверки;
- Reward отделён от Task Engine;
- неизвестное обязательное действие безопасно останавливает процесс;
- после сбоя между внешним действием и записью результата сначала проверить внешнее состояние, а не повторять действие вслепую.

Детали: `docs/architecture/ARCHITECTURE.md`.

## Идемпотентность

Ключи:
- `event_id + account_id`;
- `event_id + account_id + task_id`;
- `event_id + account_id + reward_id`.

Завершённое событие не обрабатывается повторно без необходимости.

## Логи

Сохранять:
- обнаруженную раздачу;
- причину выбора/пропуска;
- аккаунт;
- задания;
- результат задания;
- verification;
- reward;
- ошибки;
- recovery state.

Секреты в логах запрещены.

## Текущий статус — 16.11.2026

- Stage 1: исследование Givee — выполнено в части доступных данных; backend/reward детали остаются UNKNOWN.
- Stage 2: GiveawayCompanion — выполнено.
- Stage 3: технологический стек — зафиксирован.
- Stage 4: минимальный каркас и smoke tests готовы, но stop criterion не выполнен из-за GitHub Actions billing lock.
- Stage 5: НЕ начинать до закрытия Stage 4.

### CI blocker

GitHub при ручном запуске показывает:

`GitHub Actions workflows can't be executed on this repository.`

и:

`Your account's billing is currently locked. Please update your payment information.`

Проверены:
- Actions permissions: Allow all actions;
- Actions policies: ограничений нет;
- Workflow permissions: Read repository contents and packages;
- self-hosted runners отсутствуют — это нормально для `ubuntu-latest`;
- Actions usage/storage не показывают исчерпания лимита.

Предыдущие workflow runs завершались `startup_failure` до создания job.

Вывод: сейчас не менять Python/pytest/CI YAML наугад. Сначала снять billing lock GitHub.

Диагностический PR #29 добавляет только `workflow_dispatch`. Его не мерджить до проверки результата.

## Что делать после снятия billing lock

1. Запустить CI вручную.
2. Проверить появление `smoke` job.
3. Проверить Python 3.13 install.
4. Проверить оба pytest smoke tests.
5. Закрыть Stage 4 только после зелёного CI.
6. Обновить PROJECT_STATUS, PROJECT_MEMORY и CHANGELOG.
7. Только потом начать Stage 5.

## Постоянное правило ведения контекста

После каждого существенного изменения проекта обновлять:
- `docs/PROJECT_STATUS.md`;
- `docs/PROJECT_MEMORY.md`, если изменились факты/решения;
- `docs/PROJECT_CHANGELOG.md`.

Если меняется план — обновлять roadmap. Если меняется архитектурное решение — создавать/обновлять ADR.

При начале работы в новом чате читать эти документы до выполнения следующего этапа.

Источник истины при конфликте:
1. фактическое текущее поведение GitHub/Givee/Steam;
2. актуальные документы проекта;
3. старые чаты/старые исследования.

Историческое наблюдение нельзя выдавать за текущее поведение без повторной проверки.
