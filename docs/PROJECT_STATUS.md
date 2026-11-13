# Текущий статус проекта

**Проект:** Givee Steam Cards Collector  
**Обновлено:** 13 ноября 2026 года  
**Главная ветка:** main

Эта страница — краткая панель состояния. Подробные требования и порядок этапов находятся в [дорожной карте](roadmap/IMPLEMENTATION_ROADMAP.md).

## Общий статус

<badge>Текущая стадия: исследование перед реализацией</badge>

Приложение ещё не реализовано. Документационная основа опубликована. Повторная проверка актуального поведения Givee начата; результаты и конфиденциальное сообщение владельца о разрешениях поддержки фиксируются без раскрытия переписки.

**Важно:** завершение документации не означает завершение технического этапа 0. Среда выполнения, зависимости и CI ещё не выбраны.

## Что завершено

| Результат | Состояние | Подтверждение |
|---|---|---|
| Создан Private-репозиторий | Готово | GitHub |
| Опубликована основная русская документация | Готово | PR #1 |
| Спецификации продукта и MaFile Vault | Готово как требования | docs/spec |
| Архитектура и ADR | Готово как проектирование | docs/architecture |
| План из исходных 27 этапов сохранён и дополнен | Готово как план | docs/roadmap |
| Шаблоны Issues и Pull Requests | Добавлены | .github |
| Запрет прямых изменений main на уровне GitHub | Ожидает GitHub Pro | Issue #2 |

## Ближайшая работа

| Порядок | Задача | Статус | Ссылка |
|---:|---|---|---|
| 1 | Повторно исследовать актуальную механику Givee | В работе | [Issue #3](../issues/3) |
| 2 | Повторно проверить GiveawayCompanion | Завершено | [Issue #4](../issues/4) |
| 3 | Выбрать технологический стек после исследований | Заблокировано до задач 1 и 2 | [Issue #5](../issues/5) |
| Отдельно | Настроить защиту main после активации GitHub Pro | Ожидает Student Developer Pack | [Issue #2](../issues/2) |

## Результаты текущего исследования — 13 ноября 2026 года

- Проверены восемь публичных страниц Promo/Raffle: #1508, #1491, #1486, #1425, #1510, #1513, #1504 и #1511.
- Steam Store AppDetails подтвердил Steam Trading Cards (category id=29) для #1508, #1510, #1486 и #1425; для #1491, #1513, #1504 и #1511 успешный полный categories ответ подтвердил отсутствие категории 29 (NO). UNKNOWN оставлен для ошибочных/неполных ответов.
- Подтверждено, что повторяющиеся строки Wishlist (до семи в одном событии), Steam demo, Follow и группы нужно хранить отдельными записями; обнаружены также Discord и timed play tasks.
- Steam Store AppDetails изучен как первичный источник category id=29; SteamDB остаётся независимой сверкой. Endpoint не документирован Valve как стабильный API, поэтому нужен адаптер, кэш и fallback.
- В публичном HTML Promo #1486 и Raffle #1510 разделены CAPTCHA-потоки: Google reCAPTCHA на формах входа/регистрации, hCaptcha в финальной форме отправки события.
- В event-actions.js обнаружены разные клиентские пути одиночной и групповой проверки: action.wait, отдельный pending polling для groupCheck, лимит 300 секунд и ограничение числа итераций.
- GiveawayCompanion проверен по текущему исходному коду, лицензии MIT и истории commits; решение — технический референс, не runtime-зависимость; Issue #4 закрыта.
- Issue #3 остаётся открытой из-за недоступных в публичном состоянии уникальных target/action ID и необходимости уточнить серверную верификацию/reward flow.

## Повторная проверка публичной части Givee — 13 ноября 2026 года

- Повторно открыты Promo #1508/#1491 и Raffle #1510/#1513; task rows, CTA, AppID и публичные метаданные сопоставлены с исследованием.
- Повторно запрошены все восемь Steam Store AppDetails: все ответы успешные, AppID и название совпадают, категории возвращены полностью. Итог category id=29 остался YES для #1508/#1486/#1425/#1510 и NO для #1491/#1513/#1504/#1511.
- SteamDB повторно подтвердил наличие Trading Cards у четырёх положительных примеров.
- Анонимная HTML-разметка #1508 раскрывает labels, иконки и кнопки проверки, но не внутренние task IDs и прямые Steam targets: ссылки направляют на авторизацию.
- Issue #3 остаётся в работе; неизвестные backend/reward детали не подменяются догадками.
- Issue #4 закрыта после проверки GiveawayCompanion 1.9.2, MIT и текущего commit.


## Авторизованный скриншот Promo #1508 — новое наблюдение

По скриншоту владельца в авторизованном интерфейсе видны 10 строк задач: email, Steam Level 1+, F2P 30 минут, demo 30 минут, три отдельные Wishlist, Follow игры, Follow куратора и Steam-группа GameScrapper. Вместо отдельной строки Discord server отображается оранжевое требование привязать Discord-аккаунт. Это зафиксировано как USER_PROVIDED_SCREENSHOT; связь между привязкой Discord и членством в сервере пока не доказана. Публичный список из 11 строк и авторизованный вид не объединяются без дополнительной проверки.

Исследование: [GIVEE_RESEARCH.md, раздел 10.20](research/GIVEE_RESEARCH.md#1020-авторизованный-вид-promo-1508-по-скриншоту-владельца).


## Steam target URL для авторизованных заданий Promo #1508

Владелец передал восемь URL, скопированных из авторизованной Givee-страницы. Сопоставлены: F2P 30m → Raid of Lust: Match & Magic (4596170); Demo 30m → Island Sort Demo (5426450); Wishlist → Cowgirl Milk Cafe (4529690); Follow Game → тот же Cowgirl Milk Cafe (4529690); Wishlist → NebulArena (3634320); Wishlist → Island Sort (5329820); Follow Curator → GameScrapper (46580216); Join Group → GameScrapper (slug gamescrapper). Повтор Cowgirl Milk Cafe — два отдельных задания, не дубликат для удаления.

Все пять AppDetails ответов успешные, с совпадающими AppID/name и полным categories. Ни у одной из пяти task-target игр не присутствует category 29. Это не влияет на Trading Cards статус игры-награды Promo #1508 (AppID 2792610), который проверяется отдельно.

Исследование: [GIVEE_RESEARCH.md, раздел 10.21](research/GIVEE_RESEARCH.md#1021-авторизованные-steam-target-url-для-promo-1508--данные-владельца).


## Оговорка по release metadata task-target игр

Повторная проверка выявила расхождение дат между AppDetails и индексированной страницей Steam для Raid of Lust: Match & Magic; Cowgirl Milk Cafe также показывает coming_soon/date рядом с сообщением о недоступности. Поэтому release status task-target игры не используется как жёсткий признак; при конфликте — UNKNOWN/CONFLICTING. Подробности в GIVEE_RESEARCH.md, раздел 10.22.

## Steam targets авторизованного Promo #1508

Владелец прислал ссылки в порядке строк Givee. Зафиксированы:
- F2P 30 минут → Raid of Lust: Match & Magic (4596170);
- Demo 30 минут → Island Sort Demo (5426450);
- Wishlist → Cowgirl Milk Cafe (4529690);
- Follow game → Cowgirl Milk Cafe (4529690);
- Wishlist → NebulArena (3634320);
- Wishlist → Island Sort (5329820);
- Follow curator → curator ID 46580216;
- Join Steam group → GameScrapper (gamescrapper).

Cowgirl Milk Cafe встречается дважды не как две Wishlist-цели, а как Wishlist и Follow Game. Steam AppDetails проверен для пяти уникальных AppID. Все пять target games не имеют category id=29. Игра самой раздачи Stickman Killing Zombie (#1508, AppID 2792610) имеет Trading Cards; target AppID заданий нельзя использовать вместо AppID игры-награды при фильтрации.

Discord полностью исключён по прямому указанию владельца: не связывать, не вступать, не проверять и не создавать Discord handlers. Подробности: [GIVEE_RESEARCH.md, раздел 10.21](research/GIVEE_RESEARCH.md#1021-цели-steam-из-авторизованной-раздачи-1508-ссылки-владельца).

## Повторное исследование client-side verification и reward form — 13 ноября 2026 года

- Публичный `event-actions.js` использует POST `/action/check/{action.id}` с объектом action, JSON-ответом и timeout 30 сек.; перед одиночной проверкой применяется `action.wait`.
- GroupCheck обрабатывает `pending`, имеет лимит 300 сек. и не более `groupCount × 50` итераций.
- Для Promo #1508/#1491 и Raffle #1510/#1513 проверен один и тот же тип финальной формы `event-form`, method POST, hidden field `actions` и hCaptcha widget; CTA различается по типу события.
- Для входа/регистрации `main.js` использует отдельный reCAPTCHA v3-поток; не смешивать его с hCaptcha финальной формы события.
- Анонимный HTML не раскрывает task-specific `data-action`; внутренние action IDs и payload остаются UNKNOWN.
- Никакие POST-запросы проверки/получения награды не отправлялись. Discord по-прежнему полностью вне области Collector.

Подробности: [GIVEE_RESEARCH.md, раздел 10.10](research/GIVEE_RESEARCH.md#1010-публичный-клиентский-javascript-и-подтверждение-задач).


## Дополнительная проверка GiveawayCompanion Steam methods — 13 ноября 2026 года

Исходник GiveawayCompanion 1.9.2 прочитан глубже: определены его способы начального чтения списка групп и userdata, локальные state checks Wishlist/Follow/Group, а также отдельные operation endpoints Join Group / Wishlist / Follow Game с проверкой HTTP-ответа. Эти сведения добавлены как технический референс; endpoints не считаются официальным стабильным API, код не копируется и не запускается. Обработчики Collector не реализованы и не переводятся в SUPPORTED.

Подробности: [GIVEAWAY_COMPANION_REVIEW.md, раздел 10](research/GIVEAWAY_COMPANION_REVIEW.md#10-дополнительный-разбор-steam-state-check-и-действий--13112026).

## Матрица возможностей заданий Givee — 13 ноября 2026 года

Создана отдельная исследовательская матрица типов задач Promo #1508: Email, Steam Level, F2P playtime, Demo playtime, Wishlist, Follow Game, Follow Curator и Steam Group. Для каждого типа разделены target, внешние свидетельства, неизвестная серверная семантика и статус Collector.

Все task handlers Collector по-прежнему NOT_IMPLEMENTED. GiveawayCompanion рассматривается только как технический reference; его Steam методы не повышают статус обработчиков Collector.

Подробности: [TASK_CAPABILITY_MATRIX.md](research/TASK_CAPABILITY_MATRIX.md).

## Связка Givee Action ID → Steam target для Promo #1508 — 14 ноября 2026 года

В авторизованном DOM найдены восемь Givee Action ID. Они сопоставлены с ранее предоставленными владельцем Steam targets по последовательности строк:

| Givee Action ID | Тип | Steam target |
|---:|---|---|
| 7236 | F2P playtime 30 минут | Raid of Lust: Match & Magic — AppID 4596170 |
| 7237 | Demo playtime 30 минут | Island Sort Demo — AppID 5426450 |
| 7243 | Wishlist | Cowgirl Milk Cafe — AppID 4529690 |
| 7253 | Follow Game | Cowgirl Milk Cafe — AppID 4529690 |
| 7238 | Wishlist | NebulArena — AppID 3634320 |
| 7239 | Wishlist | Island Sort — AppID 5329820 |
| 7241 | Follow Curator | Curator ID 46580216 |
| 7242 | Join Steam Group | slug gamescrapper |

Это сопоставление составлено из Action ID, наблюдавшихся в href авторизованной страницы, и URL целей, ранее переданных владельцем. Публичный GET /ru/action/go/7236 без авторизации завершился страницей входа и не раскрыл target. Payload серверной проверки и обязательность строк остаются неизвестными. Email и Steam Level не имеют обнаруженного action ID.

Все task handlers Collector остаются NOT_IMPLEMENTED. Discord полностью исключён. Подробности и метки достоверности: [GIVEE_RESEARCH.md, раздел 10.24](research/GIVEE_RESEARCH.md#1024-сопоставление-givee-action-id-с-steam-targets-promo-1508--14112026) и [TASK_CAPABILITY_MATRIX.md](research/TASK_CAPABILITY_MATRIX.md).

## Единая модель заданий Givee — 14 ноября 2026 года

Создана [TASK_DATA_MODEL.md](research/TASK_DATA_MODEL.md): единая нейтральная модель Event / Task Instance / Target / Requiredness / Verification / Execution Outcome / Handler Capability. В Product Spec раздел 6 добавлена ссылка на каноническую модель; в матрице заданий добавлена cross-event проверка.

Модель вручную проверена по восьми имеющимся событиям: Promo #1508/#1491/#1486/#1425 и Raffle #1510/#1513/#1504/#1511. Она покрывает подтверждённые типы и повторения (до семи Wishlist, повтор Demo playtime, несколько Curator/Group), строки без Action ID, разные цели и раздельный reward flow Promo/Raffle.

Неизвестные targets, requiredness и серверная проверка не заполнялись догадками. Для Parser подготовлены критерии unit tests, но код Parser и автоматические тесты не созданы. Дополнительные раздачи пока не нужны: новые страницы открывать только для проверки конкретного пробела из TASK_DATA_MODEL.md, раздел 8.

## Отделение reward instruction от task row — 14 ноября 2026 года

Проверена публичная страница The Descendant (#1). `Install game` отображается как отдельная инструкция получения Steam-копии, а не как строка задания Givee; в HTML не обнаружены обычные task rows и финальная Promo/Raffle форма. В Task Model добавлено отдельное поле `reward_instructions[]`; новый task handler не создаётся. Фактическая активация/выдача не проверялась.

## Статус Этапа 1 — 14 ноября 2026 года

**READ-ONLY RESEARCH COMPLETE; END-TO-END VALIDATION PENDING.**

Read-only исследование и единая модель заданий документированы. Модель вручную сверена на восьми существующих Promo/Raffle fixtures. The Descendant (#1) дополнительно показал отдельный тип event-level reward instruction (`Install game`), который не является task row.

Этап 1 ещё не закрыт: нет фактического серверного ответа после проверки заданий и подтверждённого результата финальной Promo/Raffle операции. Для проверки нужен отдельный согласованный тест на одном событии/аккаунте. До согласования не отправлять task checks, финальные формы, CAPTCHA и не выполнять Steam actions/claim/register.

Этап 2 (GiveawayCompanion review) завершён. Этап 3 (выбор стека) остаётся после закрытия Этапа 1 согласно исходному порядку roadmap.

Подробный стоп-критерий и checklist: [IMPLEMENTATION_ROADMAP.md, Этап 1](roadmap/IMPLEMENTATION_ROADMAP.md).

## Проверка публичной страницы завершённой Raffle — 14 ноября 2026 года

Raffle #920 показывает явную отметку `This raffle has ended`. Это подтверждает только `event_status=ENDED`; публичная страница не раскрыла список победителей, индивидуальную регистрацию или доставку ключа. В модели эти состояния отделены друг от друга. Подробности: [GIVEE_RESEARCH.md, раздел 10.26](research/GIVEE_RESEARCH.md#1026-публичная-терминальная-отметка-завершённой-raffle-920--14112026).

## Текущие ограничения

- Код приложения пока не создавался.
- Нельзя выбирать Playwright, Selenium или другой браузерный стек до завершения исследования.
- Неизвестные типы заданий Givee не считаются реализованными; их обнаружение и разбор остаются частью плана.
- Текущая страница Givee показывает отдельные Promo и Raffle; Raffle #1513 содержит повторяющиеся типы заданий с различными целями.
- Владелец сообщил о конфиденциальных подтверждениях поддержки Valve и Givee для личной автоматизации, включая Steam-задания и ранее обсуждавшиеся CAPTCHA/SMS/телефонные и антибот-проверки. Статус: USER_REPORTED_CONFIDENTIAL; переписка не публикуется.
- Криптографическая архитектура MaFile Vault предварительная и требует прототипа и испытаний.
- GitHub Actions CI пока не создан: сначала выбираются runtime и зависимости.
- GitHub Repository не заменяет постоянную среду Windows для локального Vault, DPAPI и длительной работы Collector.
- 2Captcha и SMS/телефонные сценарии не удаляются из плана; для них предусмотрены отдельные адаптеры и отдельная проверка конкретного технического потока.

## Как отслеживать работу

1. **Issues** — каждая конкретная задача, её описание, критерии приёмки и обсуждение.
2. **Pull requests** — предлагаемые изменения, список файлов и результат проверки.
3. **Projects** — общая визуальная доска статусов и приоритетов; её нужно один раз создать в интерфейсе GitHub.
4. **Actions** — автоматические тесты после настройки CI.

Список всех задач: [Issues репозитория](../issues).  
Все изменения кода и документов: [Pull Requests](../pulls).  
Все файлы проекта: [Code](../tree/main).

## Правила обновления этой страницы

- Обновлять при переходе на новый этап.
- Добавлять ссылки на новые Issues и Pull Requests.
- Не ставить «Готово» без проверяемого результата.
- Разделять «документировано», «реализовано» и «проверено тестами».
- Не скрывать блокировки и неизвестные вопросы.

