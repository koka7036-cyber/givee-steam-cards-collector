# Givee Steam Cards Collector

Система для обнаружения, анализа и контролируемой обработки Promo и Raffle на Givee.club. Главный приоритет — Steam-игры со Steam Trading Cards.

## Статус
Требования и предварительное архитектурное проектирование. Реализация приложения ещё не начата.

## Принципы
- Исследовать фактическое поведение Givee и Steam до реализации.
- Promo и Raffle обрабатывать раздельно.
- Не считать список заданий фиксированным.
- Проверять Steam AppID и наличие Trading Cards.
- Не объявлять действие успешным без внешней проверки.
- Не обходить антибот-защиту, SMS/phone verification или обязательные ручные подтверждения.
- Начинать с одного аккаунта и одного полного цикла.
- Не хранить секреты в GitHub, коде, логах или SQLite.

## Документация
- [Индекс](docs/README.md)
- [Product Spec](docs/spec/PRODUCT_SPEC.md)
- [MaFile Vault Spec](docs/spec/MAFILE_VAULT_SPEC.md)
- [Архитектура](docs/architecture/ARCHITECTURE.md)
- [Исследование Givee](docs/research/GIVEE_RESEARCH.md)
- [GiveawayCompanion Review](docs/research/GIVEAWAY_COMPANION_REVIEW.md)
- [Account Onboarding](docs/operations/ACCOUNT_ONBOARDING.md)
- [Environment Status](docs/operations/ENVIRONMENT_STATUS.md)
- [Roadmap](docs/roadmap/IMPLEMENTATION_ROADMAP.md)
- [Threat Model](docs/security/THREAT_MODEL.md)
- [Test Plan](docs/testing/TEST_PLAN.md)
- [Acceptance Criteria](docs/testing/ACCEPTANCE_CRITERIA.md)

## Работа только через GitHub
Пользователь выбрал GitHub Repository website как единственное рабочее место. Изменения документов и кода выполняются в GitHub через ветки и Pull Requests. Локальное редактирование через VS Code, PowerShell и локальные Git-команды не является рабочим процессом проекта.

Изменения идут через отдельные ветки и PR. Напрямую main не редактируется.

## Безопасность
Не добавлять реальные MaFile, Vault, Steam tokens, cookies, API keys, browser profiles, базы с реальными аккаунтами или неочищенные логи. Private repository не является хранилищем секретов. См. CONTRIBUTING.md и SECURITY.md.

## Лицензия
Лицензия пока не выбрана. Не добавлять license file без отдельного решения владельца.