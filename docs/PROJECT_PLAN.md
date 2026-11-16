# PROJECT_PLAN — единый контрольный план

Подробный пошаговый план остаётся в `docs/roadmap/IMPLEMENTATION_ROADMAP.md`. Этот файл — короткая контрольная карта.

## MVP: этапы 0–27

0. Подготовка среды — воспроизводимый runtime, зависимости, тесты, secrets.
1. Реальное исследование Givee — один аккаунт, одна подходящая раздача, полный lifecycle.
2. GiveawayCompanion — лицензия, поведение, handlers, verification; только reference.
3. Технологический стек — зафиксировать после исследований.
4. Минимальный каркас + CI smoke.
5. Givee Client.
6. Discovery.
7. Event Analyzer.
8. Steam AppID Resolver.
9. Steam Trading Cards Checker.
10. Filter Engine.
11. Первый полный discovery pipeline.
12. Task Parser.
13. Task Capability Registry.
14. CaptchaService + основа MaFile Vault.
15. Первый подтверждённый task handler.
16. Givee Verification.
17. Следующие Steam handlers.
18. Task Engine.
19. Reward Engine.
20. SQLite State.
21. Idempotency.
22. Error Handling.
23. Structured Logging.
24. Полный вертикальный тест.
25. Повторный запуск без дубля.
26. Crash recovery.
27. MVP acceptance.

## После MVP: этапы 28–32

28. Подготовка Givee-аккаунта.
29. MaFile Vault integration.
30. Несколько аккаунтов.
31. Backup/restore.
32. Long-running operation and monitoring.

## Стоп-критерий MVP

Нельзя переходить к multi-account и массовой обработке, пока не доказан:

```
1 account
  ↓
1 giveaway
  ↓
tasks
  ↓
verification
  ↓
reward
  ↓
persistent state
  ↓
repeat run without duplicate
  ↓
recovery after failure
```

## Формат каждого рабочего этапа

Каждый этап сопровождается:
1. целью;
2. входными условиями;
3. тем, что установить/скачать;
4. точными путями файлов;
5. изменениями;
6. пошаговыми действиями;
7. ожидаемым результатом;
8. тестом;
9. стоп-критерием;
10. рисками;
11. Issue/PR.

## Текущая точка

**Stage 4 — заблокирован внешним GitHub billing lock.**  
**Stage 5 — не начинать.**
