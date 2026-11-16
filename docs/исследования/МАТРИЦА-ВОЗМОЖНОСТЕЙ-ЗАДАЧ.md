# Матрица возможностей заданий Givee

**Статус:** исследовательская матрица; обработчики Collector не реализованы.  
**Дата:** 13 ноября 2026 года.  
**Основной авторизованный пример:** Promo #1508 — Stickman Killing Zombie.

## 1. Как читать матрицу

Разделяем три независимых вопроса:

1. **Что требует Givee** — тип отдельной строки и её target.
2. **Что известно о внешнем состоянии** — какие публичные или сторонние источники показывают состояние Steam.
3. **Что реализовано в Collector** — наличие собственного проверенного обработчика и тестов.

Наличие механизма в GiveawayCompanion не означает, что такой обработчик существует в Collector. В текущем репозитории нет реализованных task handlers; все строки ниже имеют статус **NOT_IMPLEMENTED**.

Каждая строка Givee — самостоятельный task instance. Совпадение AppID или URL не является основанием удалять или объединять задачи.

## 2. Матрица Promo #1508

| Тип задания | Target из #1508 | Что подтверждено внешними источниками | Что неизвестно | Статус Collector |
|---|---|---|---|---|
| Подтверждение email | Email аккаунта Givee | Строка присутствует на авторизованном скриншоте | Способ проверки, сроки, повторная отправка подтверждения и backend-ответ | NOT_IMPLEMENTED |
| Steam Level минимум 1 | Steam-аккаунт | FAQ Givee требует публичный профиль и предупреждает о задержках обновления уровня; Steam availability может влиять на проверку | Точный источник Givee, пороговая серверная проверка, кэш и retry policy | NOT_IMPLEMENTED |
| F2P playtime 30 минут | Raid of Lust: Match & Magic — AppID 4596170 | URL получен от владельца; Steam AppDetails подтверждает AppID, имя, type=game, is_free=true. FAQ Givee сообщает о задержках playtime и предлагает сверять Recent Activity | Как Givee считает минуты, период выборки, допустимые режимы игры, точный момент обновления и серверный ответ | NOT_IMPLEMENTED |
| Steam Demo playtime 30 минут | Island Sort Demo — AppID 5426450 | URL получен от владельца; Steam AppDetails подтверждает AppID, type=demo и категорию Game demo | Использует ли Givee ту же логику playtime, что и для обычной игры; точная проверка и задержки demo | NOT_IMPLEMENTED |
| Wishlist — экземпляр 1 | Cowgirl Milk Cafe — AppID 4529690 | URL получен от владельца; FAQ Givee говорит проверить наличие игры в Wishlist и публичность профиля. GiveawayCompanion читает `rgWishlist` и `rgOwnedApps` | Принимает ли Givee Owned вместо Wishlist; серверный источник и момент проверки | NOT_IMPLEMENTED |
| Follow Game | Cowgirl Milk Cafe — AppID 4529690 | URL получен от владельца; GiveawayCompanion имеет отдельное состояние `rgFollowedApps` и отдельную функцию Follow Game | Совпадает ли серверная проверка Givee с наблюдением userscript; точный Givee action payload | NOT_IMPLEMENTED |
| Wishlist — экземпляр 2 | NebulArena — AppID 3634320 | URL получен от владельца; AppDetails подтвердил AppID/name и полный categories массив | Принимает ли Givee Owned вместо Wishlist; серверный источник и момент проверки | NOT_IMPLEMENTED |
| Wishlist — экземпляр 3 | Island Sort — AppID 5329820 | URL получен от владельца; AppDetails подтвердил AppID/name и полный categories массив | Принимает ли Givee Owned вместо Wishlist; серверный источник и момент проверки | NOT_IMPLEMENTED |
| Follow Curator | Curator ID 46580216 | Числовой ID получен от владельца | Публичный display name не подтверждён; не найден проверенный обработчик этого действия в GiveawayCompanion; backend-проверка неизвестна | NOT_IMPLEMENTED |
| Join Steam Group | Group slug `gamescrapper` | URL получен от владельца; GiveawayCompanion читает список групп, определяет статусы joined/approval и содержит отдельную логику Join Group | Серверная семантика Givee, обработка групп с approval, ограничения аккаунта и актуальность сторонних HTML-признаков | NOT_IMPLEMENTED |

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
