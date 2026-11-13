# Единая модель заданий Givee (Task Model)

**Статус:** исследовательская модель данных; не является реализацией Task Parser или обработчиков.  
**Дата:** 14 ноября 2026 года.  
**Основа:** наблюдения по восьми Promo/Raffle, публичный frontend Givee, Steam AppDetails, материалы GiveawayCompanion и предоставленные владельцем target URL.

## 1. Назначение и границы

Модель должна описывать фактический набор строк заданий каждого события, не предполагая фиксированное число задач и не объединяя повторяющиеся строки.

Модель разделяет:
1. событие и его награду;
2. исходную строку задания Givee;
3. нормализованный тип задания;
4. target и параметры задания;
5. данные о способе проверки;
6. состояние выполнения;
7. статус наличия собственного обработчика Collector.

Это не контракт backend Givee. Наблюдаемый frontend route /action/check/{action.id}, поле data-result и финальная форма события не дают полного описания серверной семантики.

Анализатор только разбирает страницу и формирует записи. Он не выполняет задания.

## 2. Контекст события — отдельно от заданий

На уровне события хранятся:

| Поле | Назначение |
|---|---|
| event_id | ID события Givee |
| event_type | PROMO, RAFFLE или UNKNOWN |
| event_status | ACTIVE, ENDED или UNKNOWN — состояние события отдельно от результата награды |
| event_url | URL события |
| reward_mode | IMMEDIATE_KEY, ENTRY_AND_DRAW или UNKNOWN |
| reward_items[] | одна или несколько возможных игр/наград |
| reward_app_id | AppID игры-награды, если известен |
| steam_cards_status | YES, NO, UNKNOWN с источником доказательства |
| event_attributes | Achievements, library counter, отзывы, возрастные/интерфейсные gates и прочие метаданные события |
| reward_instructions[] | Отдельные инструкции получения/активации награды, не являющиеся строками заданий |
| task_rows_observed | количество исходных строк/блоков в снимке страницы |
| tasks[] | нормализованные task instances в исходном порядке |

Steam Trading Cards, Achievements, отзывы, Library counter и иные признаки карточки награды не являются заданиями. Для фильтрации проверяется AppID игры-награды (или все элементы reward_items[] для случайного пула), а не AppID игры, на которую пользователь должен подписаться или в которую должен играть.

Для смешанного пула наград агрегат покрытия карточками рассчитывается отдельно от task list. Общий тег события не доказывает, что карточки есть у каждого возможного элемента пула.

### Reward flow

- PROMO наблюдался с CTA «Получить ключ» / Get cdkey и режимом мгновенной выдачи.
- RAFFLE наблюдался с CTA Register entry, последующим выбором победителей и требованием сохранять задания выполненными до выбора победителей.
- Предварительная проверка отдельных заданий и финальная отправка события — разные стадии.
- Наличие CTA/формы не доказывает, что награда выдана или регистрация принята. Финальный статус фиксируется только по подтверждённому ответу Givee.


### 2.1. Инструкции получения награды не являются Task Instances

Страница может содержать отдельную инструкцию по активации/установке награды. Её нужно хранить в event-level `reward_instructions[]` и не добавлять в `tasks[]`, если она не оформлена как отдельная строка задания Givee. Наличие текста `Install game` само по себе не доказывает успешную выдачу, привязку игры к аккаунту или возможность автоматического нажатия Steam-кнопки. Для такой страницы `reward_mode` может оставаться `UNKNOWN` до подтверждения реального процесса.


### 2.2. Состояние события не равно результату награды

Публичная завершённая страница может показывать `event_status=ENDED`, не раскрывая выбор победителей, статус конкретного участника или доставку ключа. Не выводить `winner_selected` или `reward_claimed` из одного факта окончания события. Для отсутствующего подтверждения использовать UNKNOWN.

## 3. Каноническая запись Task Instance

Каждая исходная строка Givee создаёт отдельный объект. Предлагаемый нейтральный контракт:

| Поле | Тип/пример | Правило |
|---|---|---|
| task_instance_id | внутренний ID Collector | Собственный идентификатор конкретной строки; не равен Givee Action ID или Steam AppID |
| event_id | 1508 | Связь с родительским событием |
| ordinal | 1..N | Позиция строки в DOM; сохраняется без перестановки |
| givee_action_id | 7236 или null | Числовой ID из route, если он есть |
| givee_action_route | /ru/action/go/7236 или null | Наблюдавшийся href, не обещание стабильного API |
| raw_label | исходный текст строки | Сохраняется без потери исходного описания |
| normalized_type | enum ниже или UNKNOWN | Результат классификации |
| platform | GIVEE, STEAM, UNKNOWN | Платформа, к которой относится действие |
| target | структурированный locator | Не смешивать ID разных сущностей |
| parameters | объект | Например, длительность 30 минут или минимальный Steam Level 1 |
| requiredness | REQUIRED, OPTIONAL, UNKNOWN | Не выводить обязательность только из наличия строки |
| verification_method | enum/описание/unknown | Разделять внешнюю проверку и подтверждение Givee |
| evidence[] | источник + метка достоверности | Для каждого target и типа сохраняется происхождение |
| parse_status | PARSED, REVIEW_REQUIRED, UNKNOWN | Неизвестную строку не удалять |
| handler_capability | ссылка на реестр возможностей | Не является статусом выполнения |

### 3.1. Локальная идентичность строки

- Если Givee Action ID есть, он может участвовать в локальном ключе вместе с event_id.
- Если Action ID отсутствует, строка всё равно получает собственный task_instance_id; на этапе разбора учитываются event_id, ordinal и исходное описание.
- Уникальность Action ID между разными событиями и стабильность порядка между обновлениями пока не доказаны.
- Нельзя использовать только normalized_type, raw_label, AppID или URL как ключ дедупликации.

## 4. Наблюдавшийся каталог типов

Это каталог типов, реально наблюдавшихся в исследованных страницах. Он не утверждает, что список исчерпывающий.

| normalized_type | Платформа | Target | Параметры | Наблюдение |
|---|---|---|---|---|
| EMAIL_CONFIRMATION | GIVEE | Givee account | — | Строка без отдельного /action/go/{id} в #1508 |
| STEAM_LEVEL_MINIMUM | STEAM | Steam account | min_level (наблюдалось 1) | Строка без отдельного /action/go/{id} в #1508 |
| STEAM_PLAYTIME | STEAM | Steam app | duration_minutes; app_kind=F2P_GAME или DEMO | Оба варианта наблюдались; Demo и обычная игра сохраняются как разные параметры одного семейства |
| STEAM_WISHLIST | STEAM | Steam app | — | Часто повторяется в одном событии |
| STEAM_FOLLOW_GAME | STEAM | Steam app | — | Может иметь тот же AppID, что и отдельная Wishlist-строка |
| STEAM_FOLLOW_CURATOR | STEAM | Steam curator | — | Встречается несколько раз с разными целями |
| STEAM_JOIN_GROUP | STEAM | Steam group | — | Встречается несколько раз с разными группами |
| UNKNOWN | UNKNOWN | UNKNOWN | исходные данные | Обязательный fallback для неизвестного или неразбираемого типа |

Примечания:
- Для STEAM_PLAYTIME тип приложения и длительность — параметры; нельзя подставлять AppID награды.
- EMAIL_CONFIRMATION и STEAM_LEVEL_MINIMUM являются условиями/строками задания в интерфейсе, но отсутствие Action ID не доказывает отсутствие внутренней серверной проверки.
- На публичной странице The Descendant (#1) текст `Install game` находится в отдельном блоке `How to get a free Steam copy`, а не в task row. В полученном HTML не обнаружены Givee action/go route, action-check row или финальная Promo/Raffle форма. Поэтому это фиксируется как `reward_instructions[]` / отдельное руководство активации, не как normalized task type. Фактическое получение копии через Steam не проверялось.
- Discord не входит в область Collector: для него не создаются тип, target, OAuth-поток или handler.

## 5. Target — отдельная структурированная сущность

Предлагаемая форма:

| Поле | Примеры | Правило |
|---|---|---|
| platform | STEAM, GIVEE | Не смешивать с event platform |
| resource_type | APP, CURATOR, GROUP, ACCOUNT, UNKNOWN | Тип целевой сущности |
| app_id | 4596170 | Только Steam AppID |
| curator_id | 46580216 | Только Steam curator ID |
| group_slug | gamescrapper | Только Steam group slug |
| url | Steam Store/Community URL | Не подменять URL action route |
| display_name | имя игры/группы | Может быть UNKNOWN |

Givee Action ID, Steam AppID, curator ID, group slug и внутренний ID Collector — разные поля с разным смыслом.

Источники target имеют собственную достоверность:
- OBSERVED_DOM_ID — Action ID/route обнаружен в DOM;
- USER_PROVIDED_URL — URL цели передан владельцем;
- ORDERED_CROSS_REFERENCE — связь между Action ID и target получена по совпадающему порядку строк;
- STEAM_APPDETAILS — Steam AppDetails подтвердил AppID/name/type/categories;
- UNKNOWN — target не установлен.

Не повышать ORDERED_CROSS_REFERENCE до прямого серверного подтверждения.

## 6. Проверка, выполнение и поддержка — три разных статуса

### 6.1. Состояние проверки Givee

Использовать состояния из Product Spec:
- VERIFIED;
- NOT_VERIFIED;
- WAITING;
- UNKNOWN;
- NEEDS_USER_ACTION.

### 6.2. Результат попытки

- SUCCESS;
- SKIPPED;
- FAILED;
- NEEDS_USER_ACTION.

Дополнительный ход процесса:
- PENDING;
- RUNNING;
- WAITING_VERIFICATION;
- RETRY_PENDING.

Переход по ссылке или успешное внешнее Steam-действие не означает автоматически SUCCESS задания Givee. Статус SUCCESS ставится только после подтверждения результата Givee.

### 6.3. Статус возможности обработчика

Из Product Spec:
- SUPPORTED;
- PARTIALLY_SUPPORTED;
- NEEDS_USER_ACTION;
- UNSUPPORTED;
- DISABLED.

Статус capability относится к версии собственного обработчика Collector, а не к отдельному экземпляру задания. В текущем Collector обработчики заданий не реализованы; все наблюдавшиеся типы остаются NOT_IMPLEMENTED в исследовательской матрице.

## 7. Правила нормализации и неизвестных

1. Сохранять все исходные строки в исходном порядке.
2. Каждая строка получает отдельный task_instance_id.
3. Повторяющиеся задания не схлопывать даже при одинаковых типе, target, label или AppID.
4. Не выводить target из AppID награды или из Givee Action ID.
5. Не считать отсутствие Action ID доказательством отсутствия server-side проверки.
6. requiredness по умолчанию UNKNOWN, пока интерфейс/официальный источник явно не подтвердит REQUIRED/OPTIONAL. В #1508 явных маркеров не наблюдалось.
7. Неизвестный тип или target сохранять с parse_status=REVIEW_REQUIRED; не выполнять неизвестное действие.
8. Если обязательность неизвестна, нельзя молча трактовать строку как optional. До выяснения вопроса автоматическая отправка события блокируется и требуется решение пользователя/исследование.
9. Если Givee пока не подтвердил действие, хранить WAITING/WAITING_VERIFICATION, а не FAILED или SUCCESS без основания.
10. Raw source snippets и логи очищать от секретов, cookies, session identifiers, CAPTCHA/CSRF/auth tokens и персональных данных.
11. Список исключённых из проекта интеграций применяется до построения плана действий; Discord не включается в модель исполняемых заданий.

## 8. Проверка модели на существующих примерах

Таблица ниже — ручная проверка representability по уже записанным снимкам. Количество raw rows включает всё, что было показано страницей; количество in-scope instances не включает исключённые из Collector строки.

| Событие | Тип | Raw rows | In-scope instances | Ожидаемый состав нормализованных task instances |
|---|---|---:|---:|---|
| #1508 Stickman Killing Zombie | PROMO | 11 | 10 | Email ×1; Steam Level ×1; F2P playtime ×1; Demo playtime ×1; Wishlist ×3; Follow Game ×1; Curator ×1; Group ×1 |
| #1491 Maze Art: Purple | PROMO | 9 | 9 | Email ×1; Steam Level ×1; Demo playtime ×1; Wishlist ×3; Follow Game ×1; Curator ×1; Group ×1 |
| #1486 MEMOLOGY: GOYDA | PROMO | 13 | 13 | Email ×1; Steam Level ×1; Demo playtime ×2; Wishlist ×7; Curator ×1; Group ×1 |
| #1425 A Game of Changes | PROMO | 8 | 7 | Email ×1; Steam Level ×1; F2P playtime ×1; Curator ×2; Group ×2 |
| #1510 Mossmingle | RAFFLE | 9 | 9 | Email ×1; Steam Level ×1; Wishlist ×3; Curator ×2; Group ×2 |
| #1513 Sweetie Candy Maze: Pink Raspberry | RAFFLE | 10 | 10 | Email ×1; Steam Level ×1; Wishlist ×2; Follow Game ×2; Curator ×2; Group ×2 |
| #1504 Canada Clash | RAFFLE | 10 | 10 | Email ×1; Steam Level ×1; Wishlist ×6; Curator ×1; Group ×1 |
| #1511 Owl Skips | RAFFLE | 10 | 10 | Email ×1; Steam Level ×1; Wishlist ×5; Follow Game ×1; Curator ×1; Group ×1 |

### 8.1. Конкретный пример #1508: Givee Action ID отдельно от Steam target

| Givee Action ID | Нормализованный тип | Target | Основание связи |
|---:|---|---|---|
| — | EMAIL_CONFIRMATION | Givee account | Авторизованный DOM; отдельный action/go ID не обнаружен |
| — | STEAM_LEVEL_MINIMUM | Steam account; min_level=1 | Авторизованный DOM; отдельный action/go ID не обнаружен |
| 7236 | STEAM_PLAYTIME (F2P_GAME, 30 min) | Raid of Lust: Match & Magic — AppID 4596170 | OBSERVED_DOM_ID + USER_PROVIDED_URLS + ORDERED_CROSS_REFERENCE |
| 7237 | STEAM_PLAYTIME (DEMO, 30 min) | Island Sort Demo — AppID 5426450 | OBSERVED_DOM_ID + USER_PROVIDED_URLS + ORDERED_CROSS_REFERENCE |
| 7243 | STEAM_WISHLIST | Cowgirl Milk Cafe — AppID 4529690 | OBSERVED_DOM_ID + USER_PROVIDED_URLS + ORDERED_CROSS_REFERENCE |
| 7253 | STEAM_FOLLOW_GAME | Cowgirl Milk Cafe — AppID 4529690 | OBSERVED_DOM_ID + USER_PROVIDED_URLS + ORDERED_CROSS_REFERENCE |
| 7238 | STEAM_WISHLIST | NebulArena — AppID 3634320 | OBSERVED_DOM_ID + USER_PROVIDED_URLS + ORDERED_CROSS_REFERENCE |
| 7239 | STEAM_WISHLIST | Island Sort — AppID 5329820 | OBSERVED_DOM_ID + USER_PROVIDED_URLS + ORDERED_CROSS_REFERENCE |
| 7241 | STEAM_FOLLOW_CURATOR | Curator ID 46580216 | OBSERVED_DOM_ID + USER_PROVIDED_URLS + ORDERED_CROSS_REFERENCE |
| 7242 | STEAM_JOIN_GROUP | Group slug gamescrapper | OBSERVED_DOM_ID + USER_PROVIDED_URLS + ORDERED_CROSS_REFERENCE |

Это сопоставление корректно для исследовательского fixture #1508, но не раскрывает backend payload Givee. Один анонимный GET по /ru/action/go/7236 завершился страницей входа; targets остальных Action ID не проверялись прямым публичным разрешением.

### 8.2. Результат ручной проверки

Модель покрывает все подтверждённые in-scope типы и вариации в восьми существующих примерах:
- повторяющиеся Wishlist (до семи экземпляров);
- повторяющиеся Demo playtime;
- несколько Follow Curator и Steam Group;
- сочетание Wishlist и Follow Game для одной и той же игры;
- отсутствие Givee Action ID у некоторых условий;
- различие количества task instances в Promo и Raffle.

Проверка выявляет известные пробелы:
- подробные targets и Givee Action IDs не доступны для большинства событий;
- ранее записанные Wishlist AppID Raffle #1510 помечены как исторические и требуют повторной сверки;
- target links Raffle #1513/#1504/#1511 в публичной странице не раскрыты;
- для отдельных событий известен только тип/имя цели, но не стабильный locator;
- required/optional не подтверждены явными маркерами;
- payload и серверная семантика Givee остаются UNKNOWN.

Для этих пробелов поля остаются UNKNOWN; AppID награды не используется как замена target.

## 9. Fixture validation для будущего Task Parser

Следующие проверки должны стать автоматическими unit tests после создания Parser. Сейчас это критерии fixture validation, а не уже выполненные программные тесты:

1. Для восьми снимков сохраняются raw row counts и ожидаемые in-scope counts из таблицы раздела 8.
2. Число повторных Wishlist/Demo/Curator/Group соответствует каждому снимку.
3. #1508 сохраняет Givee Action ID отдельно от Steam targets; две строки Cowgirl Milk Cafe остаются разными типами и instances.
4. #1508 содержит отдельные F2P и Demo playtime instances с длительностью 30 минут и разными AppID.
5. #1510 исторические target AppID не повышаются до актуально подтверждённых без revalidation.
6. Любой отсутствующий target остаётся UNKNOWN, а не подменяется AppID награды.
7. Строка без Action ID успешно парсится и сохраняет внутренний task_instance_id.
8. Неизвестная строка сохраняется, маркируется REVIEW_REQUIRED и не получает исполняемый handler.
9. Явная отметка required/optional имеет приоритет; отсутствие маркера даёт UNKNOWN.
10. Event reward metadata (включая Steam Cards) не смешивается с target metadata заданий.
11. SUCCESS нельзя установить только на основании перехода по ссылке или успешного Steam action.
12. В модели и плане действий нет Discord integration/handler.

**Итог:** восемь существующих примеров достаточно разнообразны для первого набора Parser fixtures. Дополнительные события сейчас не нужны: новые страницы открываются только для проверки конкретных неизвестных, перечисленных выше.

## 10. Связанные документы

- [Матрица возможностей заданий](TASK_CAPABILITY_MATRIX.md)
- [Исследование Givee](GIVEE_RESEARCH.md)
- [Product Spec](../spec/PRODUCT_SPEC.md), разделы 6–11
- [Матрица трассировки требований](../testing/REQUIREMENTS_TRACEABILITY.md)


Примечание по дополнительному архивному примеру: Raffle #920 используется только как fixture для `event_status=ENDED`. Она не добавляется к восьми task-parser fixtures: извлечённая публичная страница не показывает список задач и не раскрывает winner/reward-delivery state.
