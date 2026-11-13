# Givee Research Notes

Статус: исторические наблюдения предыдущего исследования. Перед реализацией нужна повторная проверка.

## Evidence labels
OBSERVED — непосредственно наблюдалось. DOCUMENTED — официально документировано. USER_REPORTED — сообщение пользователя. INFERRED — вывод. UNKNOWN — неизвестно. REVALIDATION_REQUIRED — повторная проверка перед использованием.

## Raffle #1510 — Mossmingle
Ранее наблюдались: тип Raffle; 9 заданий; email confirmation; Steam Level 1; три wishlist цели; follow двух curator; join двух group; игра Steam AppID 5495900 и признак Trading Cards.

Wishlist AppIDs: 4589000, 5425060, 5326850.

Страница предупреждала сохранять выполненные задания до выбора победителей и не менять privacy профиля в период проверки.

Метка: OBSERVED, REVALIDATION_REQUIRED.

## Promo #1508 — Stickman Killing Zombie
Ранее наблюдались: тип Promo; 11 заданий; email; Steam Level; playtime; demo; wishlist; Steam follow; Discord; curator; group.

Promo и Raffle имеют разные reward flows.

Метка: OBSERVED, REVALIDATION_REQUIRED.

## Публичный JavaScript
Исследовался:
https://givee.club/assets/user/js/event-actions.js?3110251215

Наблюдались client POST /action/check/{id}, pending/retry state, форма /ru/event/enter/1510 и hCaptcha на исследованной странице.

Это наблюдения клиентской части. Они не доказывают backend API, server-side validation, идемпотентность или получение reward.

Метка: OBSERVED, REVALIDATION_REQUIRED.

## Steam
Ранее для части Givee checks наблюдались требования к публичности Steam profile: Level, wishlist, playtime. Это не общее правило для всех tasks. AppID не доказывает наличие Cards.

## CAPTCHA
Пользователь сообщил, что Givee разрешила внешний solver. Метка USER_REPORTED; независимой проверки нет. Рассматривается 2Captcha. До реализации проверить актуальные Givee rules и конкретный сценарий.

## Unknown
Актуальный каталог tasks, server-side verification, reward flows, повторяемость запросов, CAPTCHA role, обязательные ручные действия, ограничения Steam/Givee, влияние privacy settings и стабильность client endpoints требуют исследования.

## Research protocol
Для каждого события фиксировать URL, ID, дату, тип, reward, game, AppID, Cards status, tasks, required flags, verification method, CAPTCHA/reward status, ограничения и evidence. Fixtures очищать от cookies, tokens, личных данных и приватных URL.