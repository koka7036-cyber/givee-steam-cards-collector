# Матрица возможностей заданий Givee

**Статус:** исследовательская матрица; обработчики Collector не реализованы.  
**Дата:** 14 ноября 2026 года.  
**Основной авторизованный пример:** Promo #1508 — Stickman Killing Zombie.

## 1. Как читать матрицу

Разделяем три независимых вопроса:

1. **Что требует Givee** — тип отдельной строки и её target.
2. **Что известно о внешнем состоянии** — какие публичные или сторонние источники показывают состояние Steam.
3. **Что реализовано в Collector** — наличие собственного проверенного обработчика и тестов.

Наличие механизма в GiveawayCompanion не означает, что такой обработчик существует в Collector. В текущем репозитории нет реализованных task handlers; все строки ниже имеют статус **NOT_IMPLEMENTED**.

Каждая строка Givee — самостоятельный task instance. Совпадение AppID или URL не является основанием удалять или объединять задачи.

## 2. Матрица Promo #1508

| Тип задания | Givee Action ID | Target из #1508 | Что подтверждено внешними источниками | Что неизвестно | Статус Collector |
|---|---|---|---|---|
| Подтверждение email | — | Email аккаунта Givee | Строка присутствует в авторизованном DOM #1508; отдельный маршрут /action/go/{id} не обнаружен | Способ проверки, сроки, повторная отправка подтверждения и backend-ответ | NOT_IMPLEMENTED |
| Steam Level минимум 1 | — | Steam-аккаунт | FAQ Givee требует публичный профиль и предупреждает о задержках обновления уровня; в DOM #1508 отдельный маршрут /action/go/{id} не обнаружен | Точный источник Givee, пороговая серверная проверка, кэш и retry policy | NOT_IMPLEMENTED |
| F2P playtime 30 минут | 7236 | Raid of Lust: Match & Magic — AppID 4596170 | Action ID 7236 наблюдался в авторизованном DOM; target AppID подтверждён Steam AppDetails и сопоставлен по порядку URL владельца | Как Givee считает минуты, период выборки, допустимые режимы игры, точный момент обновления и серверный ответ | NOT_IMPLEMENTED |
| Steam Demo playtime 30 минут | 7237 | Island Sort Demo — AppID 5426450 | Action ID 7237 наблюдался в авторизованном DOM; target AppID подтверждён Steam AppDetails и сопоставлен по порядку URL владельца | Использует ли Givee ту же логику playtime, что и для обычной игры; точная проверка и задержки demo | NOT_IMPLEMENTED |
| Wishlist — экземпляр 1 | 7243 | Cowgirl Milk Cafe — AppID 4529690 | Action ID 7243 наблюдался в авторизованном DOM; target AppID подтверждён Steam AppDetails и сопоставлен по порядку URL владельца | Принимает ли Givee Owned вместо Wishlist; серверный источник и момент проверки | NOT_IMPLEMENTED |
| Follow Game | 7253 | Cowgirl Milk Cafe — AppID 4529690 | Action ID 7253 наблюдался в авторизованном DOM; target AppID подтверждён Steam AppDetails и сопоставлен по порядку URL владельца | Совпадает ли серверная проверка Givee с наблюдением userscript; точный Givee action payload | NOT_IMPLEMENTED |
| Wishlist — экземпляр 2 | 7238 | NebulArena — AppID 3634320 | Action ID 7238 наблюдался в авторизованном DOM; target AppID подтверждён Steam AppDetails и сопоставлен по порядку URL владельца | Принимает ли Givee Owned вместо Wishlist; серверный источник и момент проверки | NOT_IMPLEMENTED |
| Wishlist — экземпляр 3 | 7239 | Island Sort — AppID 5329820 | Action ID 7239 наблюдался в авторизованном DOM; target AppID подтверждён Steam AppDetails и сопоставлен по порядку URL владельца | Принимает ли Givee Owned вместо Wishlist; серверный источник и момент проверки | NOT_IMPLEMENTED |
| Follow Curator | 7241 | Curator ID 46580216 | Action ID 7241 наблюдался в авторизованном DOM; curator ID 46580216 получен из URL владельца | Публичный display name не подтверждён; не найден проверенный обработчик этого действия в GiveawayCompanion; backend-проверка неизвестна | NOT_IMPLEMENTED |
| Join Steam Group | 7242 | Group slug gamescrapper | Action ID 7242 наблюдался в авторизованном DOM; group slug получен из URL владельца | Серверная семантика Givee, обработка групп с approval, ограничения аккаунта и актуальность сторонних HTML-признаков | NOT_IMPLEMENTED |


### Основание для сопоставления Givee Action ID и target

Action ID извлечены из href маршрутов /ru/action/go/{id} в авторизованном DOM Promo #1508 (read-only осмотр 14.11.2026). Steam targets сопоставлены с ними по порядку строк и списка Steam URL, который владелец ранее передал для этой раздачи (раздел GIVEE_RESEARCH.md, 10.21). Это составное свидетельство OBSERVED_DOM_ID + USER_PROVIDED_ORDERED_URLS, а не прямое чтение серверного payload Givee.

Для контрольной проверки один анонимный GET по /ru/action/go/7236 завершился страницей входа /ru/account/auth; target не раскрылся. Поэтому нельзя утверждать, что любой action ID можно публично разрешить в Steam target. Обязательность строк также остаётся UNKNOWN: явных required/optional маркеров в осмотренном DOM не было.

## 3. Разделение Wishlist и Owned

GiveawayCompanion 1.9.2 считает действие Wishlist уже выполненным, если AppID есть в `rgWishlist` **или** в `rgOwnedApps`. Это логика интерфейса самого userscript.

Из этого нельзя делать вывод, что Givee принимает владение игрой в библиотеке как замену Wishlist. До получения подтверждения Givee эти состояния должны храниться раздельно:

- `WISHLISTED`;
- `OWNED`;
- `UNKNOWN`.

Не объединять их в один флаг `wishlist_done`.

## 4. Разделение Steam action и Givee confirmation

Для типов Wishlist, Follow Game и Steam Group GiveawayCompanion показывает, что можно отдельно:

1. прочитать текущее состояние Steam;
2. выполнить Steam action;
3. проверить результат Steam action;
4. отдельно нажать/выполнить подтверждение соответствующей строки Givee;
5. дождаться результата Givee.

Collector должен хранить независимые статусы, например:

- `external_state_before`;
- `action_result`;
- `givee_verification_result`;
- `task_status`.

Успех Steam action не означает автоматически SUCCESS задания Givee.

## 5. Что пока нельзя объявлять поддерживаемым

Ни один из перечисленных типов не считается SUPPORTED или PARTIALLY_SUPPORTED в Collector: собственного исполняемого кода и тестов пока нет.

В частности:
- наличие публичного Steam endpoint в GiveawayCompanion — только REFERENCE_ONLY;
- FAQ Givee — описание известных проблем пользователя, а не backend API contract;
- пользовательские Steam URL — доказательство target mapping, но не доказательство серверного состояния задания;
- публичный `event-actions.js` подтверждает клиентскую механику проверки, но не серверную семантику результата.

## 6. Источники

- Авторизованный скриншот Promo #1508 и URL targets, переданные владельцем 13.11.2026.
- Givee FAQ: https://givee.club/ru/faq
- Givee public JavaScript: https://givee.club/assets/user/js/event-actions.js?3110251215
- Steam Store AppDetails для task targets: https://store.steampowered.com/api/appdetails?appids=4596170,5426450,4529690,3634320,5329820&cc=us&l=en
- GiveawayCompanion review: [GIVEAWAY_COMPANION_REVIEW.md](GIVEAWAY_COMPANION_REVIEW.md), разделы 4, 6 и 10.

Discord не включён в матрицу: по прямому решению владельца он полностью вне области обработки Collector.


## 7. Единая модель и проверка на восьми событиях

Каноническая структура event/task instance, каталог нормализованных типов, правила identity/deduplication, provenance и fixture validation вынесены в [TASK_DATA_MODEL.md](TASK_DATA_MODEL.md).

Матрица #1508 остаётся детальным примером с подтверждёнными target locator. Полный cross-event состав заданий проверен на восьми уже исследованных страницах: #1508, #1491, #1486, #1425, #1510, #1513, #1504 и #1511. Таблица количества и повторений, включая raw rows и in-scope instances, находится в TASK_DATA_MODEL.md, раздел 8.

Targets без доказательств остаются UNKNOWN. Action ID #1508 не переносятся на другие события. Requiredness не считается известной без явной отметки. Проверка модели пока ручная; автоматические unit tests появятся вместе с реализацией Parser.


Отдельный пример формата, не включённый в task matrix: The Descendant (#1) содержит event-level инструкцию `Install game`, но в полученном публичном HTML не обнаружены task rows Givee или Promo/Raffle final form. Инструкция учитывается отдельно в `reward_instructions[]`, а не как новый task type. См. [GIVEE_RESEARCH.md, раздел 10.25](GIVEE_RESEARCH.md#1025-проверка-отдельной-инструкции-install-game-на-the-descendant-1--14112026).
