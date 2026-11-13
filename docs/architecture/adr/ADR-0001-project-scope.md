# ADR-0001: Project Scope and Safe Automation

Статус: принято как принцип.

## Контекст
Promo и Raffle могут иметь разные flows; task set динамический; часть действий требует ручного участия.

## Решение
- Поддерживать Promo и Raffle раздельно.
- Исследовать реальное поведение до реализации.
- Использовать Task Parser и Capability Registry.
- Неизвестная обязательная задача блокирует автоматическое получение награды.
- SUCCESS только после Givee verification.
- Не обходить anti-bot, SMS, phone, Steam Guard или обязательное ручное подтверждение.
- CAPTCHA provider применять только в подтверждённо допустимом сценарии.

## Последствия
Меньше риска ложного успеха и повторного claim, но требуется исследование и integration testing.

## Открыто
Полный каталог текущих tasks, backend validation и reward semantics не доказаны.