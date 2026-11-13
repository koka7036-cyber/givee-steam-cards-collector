# Product Requirements Specification — Givee Steam Cards Collector

Версия 1.0. Статус: пользовательские требования собраны; внешнее поведение требует повторной проверки перед реализацией.

## 1. Назначение
Система обнаруживает, анализирует и контролируемо обрабатывает интересующие пользователя события Givee.club. Главный приоритет — Steam games со Steam Trading Cards.

Требования:
1. обнаруживать Promo и Raffle;
2. извлекать сведения о событии, игре, награде и заданиях;
3. проверять Steam AppID и наличие Trading Cards;
4. применять конфигурируемые фильтры;
5. анализировать динамический список заданий;
6. выбирать поддерживаемые обработчики;
7. выполнять только допустимые действия;
8. проверять результат на стороне Givee;
9. получать доступную награду;
10. сохранять историю и причины решений;
11. поддерживать несколько заранее подготовленных аккаунтов;
12. восстанавливаться после ошибок.

Главный принцип: сначала один аккаунт и один полный цикл.

## 2. Границы и безопасность
Запрещены подделка выполнения заданий, обход антибот-защиты, обход SMS/phone verification, обход Steam Guard, кража/перехват аккаунтов, использование чужих cookies/session и обход обязательных ручных подтверждений.

Если требуется участие человека, действие получает NEEDS_USER_ACTION и автоматический процесс останавливается.

## 3. Типы событий
Поддерживаются Promo и Raffle. У них отдельные reward flows. Для каждого события сохраняются ID, URL, type, status, platform, game, AppID, reward, tasks, requirements, timestamps и evidence.

Исторические примеры:
- Raffle #1510 Mossmingle: наблюдались 9 задач, включая email confirmation, Steam Level 1, три wishlist цели, curator follows, group joins; AppID 5495900; Cards marker. Wishlist AppIDs: 4589000, 5425060, 5326850.
- Promo #1508 Stickman Killing Zombie: наблюдались 11 задач, включая email, Steam Level, playtime, demo, wishlist, Steam follow, Discord, curator и group.

Это примеры исследования, не фиксированный каталог задач.

## 4. Event Pipeline
Discovery → Event Analyzer → Steam AppID Resolver → Steam Cards Checker → Filter Engine → Event Candidate.

Discovery не выполняет задания. Event Analyzer нормализует исходные сведения и сохраняет unknown значения как UNKNOWN.

## 5. Steam AppID Resolver
Определяет AppID по URL/игре и проверяет, что он соответствует исходной игре. Одного совпадения названия недостаточно.

## 6. Steam Trading Cards Checker
Результаты YES, NO, UNKNOWN. UNKNOWN не равен NO. В строгом фильтре UNKNOWN не проходит автоматически; нужен повторный или ручной review.

## 7. Filter Engine
Начальный интерес:
- Steam;
- Trading Cards = YES;
- Promo и Raffle;
- доступная награда;
- поддерживаемые обязательные задания.

Каждое решение объясняется: SELECTED, SKIPPED или NEEDS_REVIEW с reason code.

## 8. Task Parser
Количество и тип заданий не фиксированы. Модель Task содержит task_id, event_id, type, target, parameters, required, source_description, verification_method, status. Parser анализирует, но не выполняет.

## 9. Capability Registry
Состояния:
- SUPPORTED;
- PARTIALLY_SUPPORTED;
- NEEDS_USER_ACTION;
- UNSUPPORTED;
- DISABLED.

Неизвестная обязательная задача блокирует reward flow.

## 10. Task Engine
Перед действием проверяется текущее состояние и preconditions. Handler выполняет только поддерживаемую задачу. После внешнего действия результат проверяется через Givee.

Бизнес-результаты: SUCCESS, SKIPPED, FAILED, NEEDS_USER_ACTION. Процессные состояния: PENDING, RUNNING, WAITING_VERIFICATION, RETRY_PENDING. SUCCESS возможен только после фактической проверки.

## 11. CAPTCHA
Пользователь сообщил, что Givee разрешила внешний CAPTCHA solver. Это USER_REPORTED, не independently verified. Рассматриваемый provider — 2Captcha. До интеграции перепроверить актуальные правила Givee для конкретного сценария.

Архитектура: Task Handler → CaptchaService → Provider Adapter → External Service.

Имя переменной: CAPTCHA_API_KEY. Секрет хранится только в backend/runtime secret store, не в Git, client code или логах. Реализация: timeout, polling, bounded retries, rate limits, provider disable switch. Язык доступа к env выбирается после выбора runtime: Node process.env, Python os.environ. CAPTCHA integration не должна обходить другие anti-bot controls.

## 12. Givee Verification
Состояния VERIFIED, NOT_VERIFIED, WAITING, UNKNOWN, NEEDS_USER_ACTION. Клик, POST или переход страницы сами по себе не являются SUCCESS.

## 13. Reward Engine
Promo и Raffle используют раздельные процедуры. Перед claim проверяются доступность события, обязательные задания, подтверждение каждого обязательного задания, отсутствие неизвестных обязательных tasks и пригодность аккаунта.

Reward states: NOT_AVAILABLE, AVAILABLE, PENDING, CLAIMED, FAILED, UNKNOWN. Claim должен быть idempotent; CLAIMED только после подтверждения Givee.

## 14. Givee Account Onboarding
Каждый новый Givee account:
1. отдельный mailbox;
2. получить письмо подтверждения;
3. проверить sender, purpose, domain и URL;
4. переходить только по проверенной ссылке;
5. проверить фактическое email state в Givee;
6. использовать официальный Steam linking flow Givee/Steam;
7. получить и проверить фактический SteamID64;
8. установить adult-content preference = «Показывать»;
9. сохранить и перечитать настройку;
10. READY только после подтверждения всех условий.

Почтовый провайдер пока не выбран. Outlook/Hotmail/Live ранее сообщались как проблемные по доставке, поэтому не считаются проверенным вариантом до теста. Mandatory Steam Guard, SMS и ручные проверки не обходятся.

## 15. Steam Linking
Не называть flow OAuth/OpenID до исследования фактического механизма. Проверить правильный Steam account перед потенциально необратимой привязкой. После linking проверить SteamID64 и состояние связи в Givee.

## 16. Account Isolation
Для каждого аккаунта отдельно: cookies, browser profile, session state, Steam identity, Vault object reference, settings, history, results и operation locks. Один SteamID64 не выполняет конфликтующие auth operations параллельно. Разные аккаунты могут обрабатываться параллельно с настраиваемым лимитом.

## 17. MaFile Vault
Подробности: MAFILE_VAULT_SPEC.md. Vault отдельно от SQLite. SQLite хранит ссылки/состояния, но не MaFile, Guard secrets, Steam tokens или пароли.

## 18. Persistence and Idempotency
SQLite — кандидат для accounts, events, event_accounts, tasks, task_attempts, rewards, verification_attempts, audit_log. Секреты не хранятся в БД.

Ключи идемпотентности:
- event_id + account_id;
- event_id + account_id + task_id;
- event_id + account_id + reward_id.

При неопределённом результате сначала read-before-retry.

## 19. Logging
Поля: timestamp, level, component, account_id, event_id, task_id, action, result, error_code. Запрещены пароли, MaFile, shared_secret, Guard codes, tokens, cookies, CAPTCHA tokens, API keys и private confirmation URLs.

## 20. Definition of Done
Требование, исследование внешнего поведения, минимальная реализация, unit tests, необходимые integration tests, error handling, safe logs, обновлённая документация, GitHub PR и подтверждённая проверка.

## 21. Исследовательская дисциплина
Метки: OBSERVED, DOCUMENTED, USER_REPORTED, INFERRED, UNKNOWN, REVALIDATION_REQUIRED. Клиентский JavaScript не доказывает backend validation. Нельзя превращать предположение в факт.

## 22. MVP
Discovery, Promo/Raffle classification, AppID resolution, Cards YES/NO/UNKNOWN, filter reasons, dynamic task parsing, safe stop for unknown required tasks, one confirmed handler, Givee verification, Promo reward, persisted state, restart safety, no duplicate claim, crash recovery.

## 23. Roadmap
Исходный 27-stage plan сохранён в docs/roadmap/IMPLEMENTATION_ROADMAP.md. Дополнительные workstreams onboarding, Vault, multi-account и long-running operation не заменяют базовый план.