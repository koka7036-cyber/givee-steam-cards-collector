# Текущий статус проекта

**Проект:** Givee Steam Cards Collector  
**Обновлено:** 16 ноября 2026  
**Главная ветка:** `main`

## Главные документы

1. [PROJECT_MEMORY.md](PROJECT_MEMORY.md) — долговременный контекст.
2. [PROJECT_PLAN.md](PROJECT_PLAN.md) — контрольная карта этапов.
3. [PROJECT_CHANGELOG.md](PROJECT_CHANGELOG.md) — журнал изменений.
4. [roadmap/IMPLEMENTATION_ROADMAP.md](roadmap/IMPLEMENTATION_ROADMAP.md) — подробный план.
5. [architecture/ARCHITECTURE.md](architecture/ARCHITECTURE.md) — архитектура.
6. [research/GIVEE_RESEARCH.md](research/GIVEE_RESEARCH.md) — исследование Givee.

## Текущая стадия

**Stage 4 — минимальный каркас проекта.**

Каркас, entry point и smoke tests подготовлены. Stop criterion Stage 4 ещё НЕ выполнен.

### Причина блокировки

GitHub Actions не запускает workflow. При ручном запуске GitHub показывает:

> GitHub Actions workflows can't be executed on this repository.

> Your account's billing is currently locked. Please update your payment information.

До этого несколько запусков завершались `startup_failure` до создания job.

Проверены:
- Actions permissions — Allow all actions;
- Actions policies — ограничений нет;
- Workflow permissions — Read repository contents and packages;
- self-hosted runners — не настроены, что нормально для `ubuntu-latest`;
- Actions usage/storage — явного исчерпания лимитов не обнаружено.

**Вывод:** это внешний блокер GitHub billing. Код Python/pytest из-за него менять не нужно.

## Текущие PR

- **PR #27** — основной Stage 4: минимальный каркас и CI.
- **PR #29** — диагностический: добавляет только `workflow_dispatch`, чтобы проверить ручной запуск после снятия billing lock.

PR #29 пока не мерджить.

## Что уже завершено

- Stage 1 — основное исследование Givee, включая публичную механику, Steam Cards и client-side verification; backend action IDs/payload/reward flow остаются UNKNOWN.
- Stage 2 — GiveawayCompanion исследован; MIT; только технический reference.
- Stage 3 — стек зафиксирован.
- Документационная система проекта расширена постоянными файлами контекста.

## Следующее действие

1. Снять billing lock GitHub.
2. Запустить CI вручную.
3. Проверить создание `smoke` job.
4. Проверить два pytest smoke tests.
5. Только после зелёного CI закрыть Stage 4.
6. Затем начать Stage 5 — минимальный Givee Client.

## Правило

Не переходить к Stage 5, пока Stage 4 не выполнен по stop criterion. Не ставить «Готово» без проверяемого результата.
