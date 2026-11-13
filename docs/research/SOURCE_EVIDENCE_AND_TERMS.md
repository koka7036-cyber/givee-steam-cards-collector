# Source Evidence and Terms

## Исходные материалы
- «Исследование Givee Steam Cards.txt» — содержит исходный 27-этапный план MVP. Порядок перенесён в IMPLEMENTATION_ROADMAP.md.
- «Подготовка окружения проекта.txt» — содержит пользовательское сообщение о допустимости CAPTCHA solver и требование хранить API key только на backend. Это USER_REPORTED, не независимое подтверждение Givee.

## Evidence labels
OBSERVED — непосредственно наблюдалось. DOCUMENTED — официальная документация. USER_REPORTED — сообщил пользователь. INFERRED — вывод. UNKNOWN — неизвестно. REVALIDATION_REQUIRED — повторно проверить перед реализацией.

## Терминология
Promo и Raffle — разные типы событий. SteamID64 — Steam account ID. Givee Account ID — Givee account ID. MaFile — экспортируемая структура Steam Guard/account data; точная schema проверяется на test export. Vault Object ID — случайный внутренний ID, не SteamID64.

Нельзя превращать USER_REPORTED или INFERRED в OBSERVED/DOCUMENTED без новых доказательств.