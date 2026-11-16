# Навигация по документации проекта

## Постоянный контекст — читать первым

- [PROJECT_MEMORY.md](PROJECT_MEMORY.md) — **главный долговременный контекст**: цель, правила, решения, ограничения, текущий блокер и порядок восстановления после окончания чата.
- [PROJECT_PLAN.md](PROJECT_PLAN.md) — **единая контрольная карта плана** этапов 0–32.
- [PROJECT_CHANGELOG.md](PROJECT_CHANGELOG.md) — **журнал изменений для восстановления контекста**.

## Текущий статус

- [PROJECT_STATUS.md](PROJECT_STATUS.md) — текущая стадия, ближайшие задачи и блокировки.

## Спецификации

- [PRODUCT_SPEC.md](spec/PRODUCT_SPEC.md) — требования ко всему Collector.
- [MAFILE_VAULT_SPEC.md](spec/MAFILE_VAULT_SPEC.md) — требования к защищённому хранилищу Steam-данных.

## Архитектура

- [ARCHITECTURE.md](architecture/ARCHITECTURE.md) — компоненты, потоки данных и принципы проектирования.
- [ADR](architecture/adr/) — отдельные архитектурные решения.

## Исследования

- [GIVEE_RESEARCH.md](research/GIVEE_RESEARCH.md) — наблюдения и неизвестные аспекты Givee.
- [GIVEAWAY_COMPANION_REVIEW.md](research/GIVEAWAY_COMPANION_REVIEW.md) — обзор стороннего проекта.
- [SOURCE_EVIDENCE_AND_TERMS.md](research/SOURCE_EVIDENCE_AND_TERMS.md) — источники, метки достоверности и терминология.
- [TASK_CAPABILITY_MATRIX.md](research/TASK_CAPABILITY_MATRIX.md) — матрица типов заданий и статусов поддержки.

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

- [IMPLEMENTATION_ROADMAP.md](roadmap/IMPLEMENTATION_ROADMAP.md) — подробный план этапов 0–32.

## Правило ведения документации

После каждого существенного изменения обновляются PROJECT_STATUS, PROJECT_MEMORY и PROJECT_CHANGELOG. Если меняется план — обновляется roadmap. Если меняется архитектурное решение — оформляется ADR.

Изменения требований и документов проходят через Pull Request. Исторические наблюдения не выдаются за подтверждение текущего поведения. Неизвестные вопросы фиксируются явно.
