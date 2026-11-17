# Этап 16 — исследование Givee Verification

## Цель

Определить фактическую механику проверки выполненных заданий Givee до реализации серверного verification-клиента.

## Что подтверждено

### 1. Givee действительно использует отдельную проверку заданий

Актуальные страницы Givee показывают список действий и отдельную кнопку `Get cdkey`. Для Promo-раздач это instant giveaway: после выполнения требований пользователь должен получить ключ. Например, текущая страница Stickman Killing Zombie содержит 11 действий и кнопку `Get cdkey`. citeturn202105search0

### 2. У задания есть машинный тип

Независимый userscript Auto-Task, опубликованный под MIT, анализирует строки `.event-actions tr` и получает:

- описание задания из `.event-action-label a`;
- `data-type` кнопки;
- признак завершённости через `.btn-success`;
- для Wishlist — `data-steam-wishlist-appid`.

Для Wishlist используется тип `steam.game.wishlist`. Это сильное свидетельство фактической DOM-модели Givee, но не доказательство текущего backend API. citeturn642507view1turn642507view2

### 3. Проверка выполняется через отдельные кнопки

Тот же источник для Givee ищет:

`.event-actions tr button`

с иконкой `glyphicon-refresh`, исключая `data-type="user.adblock"`, после чего вызывает `button.click()`.

Для `steam.game.wishlist` ожидание после клика отличается от остальных типов: для него источник не делает обычную задержку 1 секунду. citeturn642507view0

Это подтверждает важную архитектурную границу:

`Steam action` и `Givee verification` — разные операции.

### 4. Givee использует динамический набор заданий

Текущая раздача Stickman Killing Zombie содержит несколько повторяющихся Wishlist-задач, а также email, Steam level, playtime, demo playtime, Steam follow, Discord, curator и Steam group. citeturn202105search0

Следовательно, verification нельзя строить вокруг фиксированного списка task types.

## Что пока НЕ доказано

Не подтверждены текущими доступными источниками:

- точный HTTP endpoint проверки;
- HTTP method;
- request body;
- CSRF/XSRF механизм;
- response JSON schema;
- поле `result`;
- server-side task ID;
- связь между DOM `data-type` и backend action ID;
- retry semantics;
- точный ответ Givee при успешной проверке;
- точный ответ Givee при незавершённом Wishlist;
- механизм перехода от успешно проверенных задач к `Get cdkey`;
- точный reward endpoint.

Старые/сторонние userscript-реализации подтверждают DOM-клик, но намеренно не считаются доказательством текущего backend-контракта.

## Решение

На Stage 16 пока НЕ добавляем guessed HTTP API.

Сначала нужно получить фактический runtime-контракт Givee одним из безопасных способов:

1. исследовать текущую страницу через браузерную automation-сессию;
2. зафиксировать DOM attributes и доступные browser-side вызовы;
3. если возможно, наблюдать обычный сетевой обмен самой страницы при ручном нажатии verification-кнопки;
4. не отправлять искусственные POST/GET запросы до понимания контракта;
5. не обходить CAPTCHA/anti-bot protection.

## Архитектурное следствие

Будущий verification слой должен принимать уже выполненное действие и возвращать:

- `SUCCESS`;
- `FAILED`;
- `NEEDS_USER_ACTION`;
- `SKIPPED`.

Verification не должен сам выполнять Steam Wishlist.

Для Wishlist ожидаемая последовательность:

`STEAM_WISHLIST handler`
→ Steam-side state confirmed
→ `Givee Verification`
→ Givee-side state confirmed
→ только затем следующий шаг Reward.


## Runtime-проверка 17 ноября 2026

Проведена live browser-проверка публичной страницы события 1508:

`https://givee.club/event/1508`

Наблюдаемые факты:

- страница содержит 11 task rows внутри таблицы с контейнером `.event-actions`;
- каждая строка использует ячейки `.event-action-icon`, `.event-action-label`, `.event-action-buttons`;
- verification-кнопки представлены ссылками `<a class="btn btn-xs btn-default">` с иконкой `.glyphicon.glyphicon-refresh`;
- у наблюдаемых verification-кнопок href имеет вид `/en/account/auth?event=1508`;
- часть самих названий заданий также является ссылкой на тот же `/en/account/auth?event=1508`;
- кнопка получения награды — `<button id="submitEventActions" class="btn btn-success btn-sm" type="button">`;
- на task rows и на `submitEventActions` в текущем извлечённом DOM не обнаружены `data-*` атрибуты;
- видимые статусы строк используют Bootstrap-классы `label-info`, `label-success`, `label-default`.

Текущий DOM подтверждает отдельную browser operation для verification, но сам network/backend contract не раскрывает.

### Что runtime-проверка НЕ позволила доказать

Не удалось безопасно получить из текущего browser runtime:

- фактический endpoint AJAX/HTTP для verification;
- HTTP method именно для серверной проверки;
- request body;
- CSRF/XSRF token mechanism;
- response body/schema;
- server-side task ID;
- точный reward endpoint для `Get cdkey`;
- точный переход от проверки задач к выдаче награды.

Поэтому ранее перечисленные варианты endpoint/body нельзя считать установленными фактами.

### Важное уточнение

В runtime-исследовании не выполнялись task actions, получение награды, CAPTCHA или обход anti-bot protection. Никакие искусственные POST/GET запросы не отправлялись.

## Следующий контроль

Нужен следующий безопасный шаг: получить фактический browser/network exchange обычной verification-операции в авторизованной сессии, если это доступно без обхода защит. Если network contract остаётся недоступен, verification client не реализовывать по догадке.


## Следующий контроль

Нужна точная runtime-проверка текущей Givee страницы. После неё можно определить реальный verification contract и только затем писать Stage 16 code.
