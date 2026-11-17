# Этап 10 — Filter Engine

## Цель

Создать минимальный настраиваемый фильтр для отбора событий Givee без выполнения действий на внешних сайтах.

## Минимальный критерий

Steam AND Trading Cards.

## Контракт

- подтверждённый AppID обязателен, если require_steam=True;
- отсутствие AppID даёт SKIPPED;
- cards=None при require_trading_cards=True даёт SKIPPED;
- has_trading_cards=False даёт SKIPPED;
- has_trading_cards=None даёт SKIPPED;
- has_trading_cards=True подтверждает критерий;
- если все включённые критерии подтверждены, результат SELECTED;
- если все критерии отключены, результат UNKNOWN.

Решение содержит reasons, чтобы следующий pipeline мог объяснить выбор или пропуск.

## Реализация

Добавлены:
- src/givee_collector/filter_engine.py;
- FilterCriteria;
- FilterDecision;
- GiveeFilterEngine;
- tests/test_filter_engine.py.

## Проверка CI

Первый CI run №121 завершился с 23 прошедшими и 2 упавшими тестами. Ошибки были в ожидаемом поведении тестов, а не в установке или запуске проекта.

После анализа исправлены:
- ранний выход при отсутствующем AppID;
- выбор при отключённом критерии Trading Cards;
- объяснение подтверждённых критериев.

CI run №129 после исправлений завершился успешно.

## Стоп-критерий

- unit-тесты зелёные;
- критерий Steam AND Trading Cards реализован;
- решение объяснимо;
- UNKNOWN не приводит к SELECTED;
- компонент не выполняет внешних действий.

**Stage 10 завершён 17.11.2026. PR #40 смержен в main.**

## Следующий этап

Stage 11 — первый полный read-only discovery pipeline:

Givee → Discovery → Event Analyzer → AppID Resolver → Cards Checker → Filter Engine

Контрольная точка Stage 11: система показывает, какие реальные события подходят, а какие пропущены, и объясняет почему.
