# Навигация по документации проекта

## Статус проекта
- [PROJECT_STATUS.md](PROJECT_STATUS.md) — текущая стадия, ближайшие задачи и блокировки.

## Спецификации
- [PRODUCT_SPEC.md](spec/PRODUCT_SPEC.md) — требования ко всему Collector.
- [MAFILE_VAULT_SPEC.md](spec/MAFILE_VAULT_SPEC.md) — требования к защищённому хранилищу Steam-данных.

## Архитектура
- [ARCHITECTURE.md](architecture/ARCHITECTURE.md) — компоненты, потоки данных и принципы проектирования.
- [ADR-0001: Область проекта и безопасная автоматизация](architecture/adr/ADR-0001-project-scope.md).
- [ADR-0002: Изоляция аккаунтов](architecture/adr/ADR-0002-account-isolation.md).
- [ADR-0003: Управление ключами Vault](architecture/adr/ADR-0003-vault-key-management.md).
- [ADR-0004: Резервирование и сроки хранения](architecture/adr/ADR-0004-backup-retention.md).
- [ADR-0005: Работа только через GitHub](architecture/adr/ADR-0005-github-only-workflow.md).
- [ADR-0006: Выбор среды и CI отложен](architecture/adr/ADR-0006-runtime-and-ci-deferred.md).
- [ADR-0007: Русский язык документации](architecture/adr/ADR-0007-documentation-language.md).\n- [ADR-0008: Учёт конфиденциального разрешения личной автоматизации](architecture/adr/ADR-0008-confidential-support-scope.md).

## Исследования
- [GIVEE_RESEARCH.md](research/GIVEE_RESEARCH.md) — наблюдения и неизвестные аспекты Givee.
- [GIVEAWAY_COMPANION_REVIEW.md](research/GIVEAWAY_COMPANION_REVIEW.md) — обзор стороннего проекта.
- [SOURCE_EVIDENCE_AND_TERMS.md](research/SOURCE_EVIDENCE_AND_TERMS.md) — исходные материалы, метки достоверности и терминология.

## Эксплуатация
- [ACCOUNT_ONBOARDING.md](operations/ACCOUNT_ONBOARDING.md) — подготовка Givee-аккаунтов.
- [NEBULAAUTH_IMPORT_RUNBOOK.md](operations/NEBULAAUTH_IMPORT_RUNBOOK.md) — подготовка и импорт MaFile из NebulaAuth.
- [ENVIRONMENT_STATUS.md](operations/ENVIRONMENT_STATUS.md) — известные сведения об окружении.
- [GITHUB_WORKFLOW.md](operations/GITHUB_WORKFLOW.md) — работа с проектом только через GitHub.

## Безопасность
- [THREAT_MODEL.md](security/THREAT_MODEL.md) — активы, угрозы и меры защиты.

## Тестирование
- [TEST_PLAN.md](testing/TEST_PLAN.md) — план тестирования.
- [ACCEPTANCE_CRITERIA.md](testing/ACCEPTANCE_CRITERIA.md) — критерии приёмки.
- [REQUIREMENTS_TRACEABILITY.md](testing/REQUIREMENTS_TRACEABILITY.md) — связь требований с проверками.

## Дорожная карта
- [IMPLEMENTATION_ROADMAP.md](roadmap/IMPLEMENTATION_ROADMAP.md) — исходный план из этапов 0–27 и дополнительные направления.

## Правила ведения документации

Изменения требований проходят через Pull Request. Исторические наблюдения не выдаются за подтверждение текущего поведения. Неизвестные вопросы фиксируются явно.