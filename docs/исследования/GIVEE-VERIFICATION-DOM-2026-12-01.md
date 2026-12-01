# Givee: проверка конкретной строки задания — исследование 01.12.2026

## Цель

Сделать так, чтобы `GiveeBrowserVerifier` решал результат проверки Givee по
одной строке задания. Пример — задание `1515:3` (Steam Wishlist) в раздаче
https://givee.club/en/event/1515. Требования:

- без ложного `SUCCESS`;
- без повторной проверки, если результат неизвестен;
- без выдуманных selectors и API.

## Ограничение исследования

- Из среды агента `givee.club` и Steam недоступны (`ERR_NAME_NOT_RESOLVED`
  в Playwright и при прямом запросе). Страница Givee авторизованного
  пользователя **не наблюдалась**. Что на ней действительно видно, остаётся
  **UNKNOWN** до ручного запуска.
- Аккаунты, профили браузера и cookies не использовались.
- Синтетический DOM в тестах — модель для проверки кода. Это **не**
  наблюдение Givee.

Метки достоверности — по
[`ИСТОЧНИКИ-ДОКАЗАТЕЛЬСТВА-И-ТЕРМИНЫ.md`](ИСТОЧНИКИ-ДОКАЗАТЕЛЬСТВА-И-ТЕРМИНЫ.md).
Код из сторонних скриптов в проект не копировался.

## Источники

| № | Источник | Что показывает | Версия | Метка |
|---|----------|----------------|--------|-------|
| 1 | Runtime-проверка анонимной страницы #1508, `docs/этапы/ЭТАП-16-GIVEE-VERIFICATION.md` | таблица `.event-actions`; ячейки `.event-action-icon`, `.event-action-label`, `.event-action-buttons`; кнопки проверки у анонима — `<a class="btn btn-xs btn-default" href="/en/account/auth?event=1508">` с `.glyphicon-refresh`; `#submitEventActions` (`btn btn-success btn-sm`) вне строк; `label-info`, `label-success`, `label-default` видны до любых действий; `data-*` на строках нет | 17.11.2026 | OBSERVED (аноним) |
| 2 | `HCLonely/auto-task`, `src/scripts/website/GiveeClub.ts` (MIT) | строки `.event-actions tr` (стр. 187); описание `.event-action-label a` (стр. 190); выполненная строка — `.event-action-buttons .btn-success` (стр. 196); `data-steam-wishlist-appid` у ссылки описания (стр. 197); проверка — клик по `.event-actions tr button` с `i.glyphicon-refresh`, кроме `user.adblock` (стр. 466–467); не вошёл — есть `a[href*="/account/auth"]` (стр. 509) | `567bdb32b2df`, 13.10.2026 | INFERRED |
| 3 | `Kurotaku-sama/Userscripts`, `userscripts/givee.club_&_giveaway.su_improvements/script.user.js` | непроверенные кнопки — `.event-actions tr button.btn-default` (стр. 38) | `9c647bf9332c`, 21.11.2026 | INFERRED |
| 4 | `longnull/GiveawayCompanion` 1.9.2, `GiveawayCompanion.user.js` (MIT) | клик по `.event-action-buttons .glyphicon-refresh` (стр. 772); ждёт исчезновения `.event-action-checking .glyphicon-refresh` (стр. 794) во всём документе: `task.parent` у DOM-элемента — `undefined`, поэтому используется `document`. Ждёт только исчезновения, без тайм-аута, опрос 250 мс (стр. 1200). Результат не проверяет. Видимость — `offsetWidth \|\| offsetHeight \|\| getClientRects().length` (стр. 1202) | `421473ceec22`, 13.11.2026 | INFERRED |
| 5 | Исторический клиент v1 (`event-actions.js`, СПЕЦИФИКАЦИЯ-ПРОДУКТА §10) | `POST /action/check/{id}`; при `success` значение `result` пишется в `data-result` строки | до 2026 | исторический, не текущий |

Источники 2 и 3 независимо согласуются: невыполненная строка имеет
`btn-default`, выполненная — `btn-success` в ячейке кнопок. Для авторизованной
страницы Givee это **вывод**, а не наблюдение.

## Почему `.label-success` не доказательство

- 17.11.2026 `label-success` был виден на анонимной странице #1508 **до**
  любых действий (источник 1). В какой ячейке он находится и что означает —
  UNKNOWN.
- Прежний код искал `.label-success` в ближайшем `td`/`tr` от иконки кнопки.
  Если Givee показывает такой label по другой причине, это ложный `SUCCESS`.
  Если подтверждённая строка выглядит иначе — ложный `FAILED`.
- `#submitEventActions` имеет класс `btn-success`, но находится вне строк.
  Поиск признака по всей странице дал бы ложный `SUCCESS` для любой задачи.

Новый код не использует `.label-success` и ищет признаки только внутри своей
строки.

## Эмпирическая проверка: область поиска индикатора проверки

Playwright 1.65.2, локальный Chromium, синтетический DOM из
`tests/test_givee_verification_browser.py`. Проверка в синтетической странице
длится 1,5 с. Класс `event-action-checking` ставится на кнопку, на `td`, на
`tr` или на `table`. Где его ставит настоящий Givee — **UNKNOWN**: источник 4
ждёт по всему документу.

Установлено: CSS-селектор Playwright внутри locator
(`scope.locator(".event-action-checking .glyphicon-refresh")`) не учитывает
классы самого scope-элемента и его предков. Прежний код искал индикатор
внутри ближайшего `td`/`tr` от кнопки. Поэтому он видел проверку только при
классе на самой кнопке.

| Где класс checking | Прежний код | Новый код |
|---|---|---|
| кнопка | ждал 1,65 с | ждёт 1,65–1,76 с |
| `td` | вернулся через 0,16–0,18 с, проверка ещё шла | ждёт 1,65–1,76 с |
| `tr` | вернулся через 0,17 с, проверка ещё шла | ждёт 1,65–1,76 с |
| `table` | вернулся через 0,16 с, проверка ещё шла | ждёт 1,65–1,76 с |

Прежний код во всех восьми вариантах (4 места × успех/ошибка сети) вернул
`FAILED`, в том числе при успешной проверке: в модели успех обозначен
`btn-success` по источникам 2–3, а не `.label-success`. Новый код вернул
`SUCCESS: verified_after_check` при успехе и
`FAILED: not_verified_after_check` при ошибке сети. Во всех вариантах был
ровно один клик.

Замеры сделаны до окна `settle_ms` (ревью PR #61). Теперь
`FAILED: not_verified_after_check` наступает ещё через `settle_ms` после
окончания проверки; `SUCCESS` — как только появился признак успеха.

Новый способ: признаки строки читаются через
`row.locator("*").evaluate_all(...)` с нативным `Element.matches`. Он видит
классы предков строки. Если строка пуста, ответ `false` приходит сразу, без
автоожидания Playwright.

Видимость признака определяется по правилу Playwright (как его `:visible`):
`checkVisibility()`, вычисленный `visibility: visible` и непустой
`getBoundingClientRect()`. Правило источника 4
(`offsetWidth || offsetHeight || getClientRects().length`) считало видимым
элемент с `visibility: hidden`; это найдено при ревью PR #61 (см. ниже).

## Что реализовано

`GiveeBrowserVerifier` (`src/givee_collector/givee_verification.py`).
Интерфейс прежний; у `GiveeVerificationResult` добавлено поле
`reason` (по умолчанию `""`).

Обозначения в таблице: «признак успеха» — видимый
`.event-action-buttons .btn-success`; «непроверенная кнопка» — видимая
`.event-action-buttons .glyphicon-refresh` вне `.btn-success`
(`UNVERIFIED_CONTROL_SELECTOR`). Окно `settle_ms` (по умолчанию 3000 мс)
начинается, когда индикатор проверки исчез или появился признак успеха, и
сбрасывается, если проверка снова идёт.

| Состояние строки задания | Статус | `reason` | Клик |
|---|---|---|---|
| URL содержит `/account/auth` | `NEEDS_USER_ACTION` | `givee_login_required` | нет |
| признак успеха без непроверенной кнопки | `SUCCESS` | `already_verified` | нет |
| признак успеха и непроверенная кнопка одновременно | `NEEDS_USER_ACTION` | `verification_state_ambiguous` | нет |
| в строке есть `.event-action-buttons a[href*="/account/auth"]` | `NEEDS_USER_ACTION` | `givee_login_required` | нет |
| проверка уже идёт | ждать результата | — | нет |
| нет видимой кнопки `.glyphicon-refresh` | `NEEDS_USER_ACTION` | `verification_control_missing` | нет |
| больше одной видимой кнопки | `NEEDS_USER_ACTION` | `verification_control_ambiguous` | нет |
| клик → признак успеха без непроверенной кнопки | `SUCCESS` | `verified_after_check` | 1 |
| клик → к концу `settle_ms` видна только непроверенная кнопка | `FAILED` | `not_verified_after_check` | 1 |
| клик → к концу `settle_ms` видны признак успеха и непроверенная кнопка | `NEEDS_USER_ACTION` | `verification_state_ambiguous` | 1 |
| клик → к концу `settle_ms` нет ни признака, ни кнопки | `NEEDS_USER_ACTION` | `result_unrecognized` | 1 |
| клик → проверка не закончилась за `timeout_ms` | `NEEDS_USER_ACTION` | `checking_timeout` | 1 |
| клик → за `timeout_ms` нет ни проверки, ни успеха | `NEEDS_USER_ACTION` | `result_not_shown` | 1 |
| CAPTCHA после клика не решена провайдером | `NEEDS_USER_ACTION` | `captcha_failed` | 1 |
| CAPTCHA требует настройки или ручного действия | `NEEDS_USER_ACTION` | `captcha_requires_user_action` | 1 |
| ошибка Playwright до клика | `FAILED` | `browser_error:<тип>` | нет, в сообщении `no` |
| ошибка Playwright во время или после клика | `NEEDS_USER_ACTION` | `browser_error:<тип>` | в сообщении `unknown` или `yes` |
| задачи нет в переданном списке | `FAILED` | `task_not_in_task_list` | нет |
| строка задачи не найдена | `FAILED` | `task_row_not_found` | нет |

Соответствие состояниям СПЕЦИФИКАЦИИ §10:

- `VERIFIED` — `already_verified`, `verified_after_check`;
- `NOT_VERIFIED` — `not_verified_after_check`;
- `UNKNOWN` — `checking_timeout`, `result_not_shown`, `result_unrecognized`,
  `verification_state_ambiguous`, `captcha_failed` и ошибка браузера после
  клика; отдаются как `NEEDS_USER_ACTION`.

Правила:

- строки ищутся фильтром Playwright `has_text` — подстрока без учёта регистра
  и лишних пробелов. Порядковый номер считается по тому же правилу среди
  задач, чьё описание содержит описание искомой. Поэтому повторяющиеся
  Wishlist-строки различаются, а строка с более длинным описанием
  («… and follow the developer») не сдвигает номер;
- признаки соседних строк и элементов вне строки не учитываются;
- клик выполняется не более одного раза. При неизвестном результате проверка
  не повторяется, сообщение содержит «not repeated»;
- `checking_grace_ms` — только пауза после клика перед первым опросом;
- текст ошибки Playwright не выводится: в нём может быть разметка страницы
  или URL;
- `verify_all()` (`--event-url`) пропускает уже подтверждённые строки и строки
  без кнопки и останавливается на первом неуспехе, в том числе на
  неоднозначной строке.

Изменение поведения: если кнопки нет, раньше возвращался `SKIPPED`. Цикл
передавал этот статус дальше, и CLI завершался с кодом 0, хотя задача не
подтверждена. Теперь это `NEEDS_USER_ACTION: verification_control_missing`,
код выхода 1.

## Диагностика, история и trace в runner

`--wishlist-cycle-event-url` после цикла печатает строку для каждой задачи,
дошедшей до проверки Givee, включая успешные:

```text
Givee task row diagnostic 1515:3: url=givee.test/en/event/1515; row=1/1; controls=[button.btn.btn-xs.btn-default[data-type=steam.game.wishlist]]; checking=absent; verified_marker=absent; unverified_control=visible; auth_control=absent; data_result=absent
```

Пример получен на синтетической странице теста (`givee.test`), до проверки.
В строке только host/path, тег,
CSS-классы и `data-type` кнопок (не больше шести) и состояния признаков:
`absent`, `visible` или `hidden`. `unverified_control` — непроверенная
кнопка из таблицы выше. Текст строк, ссылки, query и значение
`data-result` не выводятся.

`--history-db PATH` (вместе с `--wishlist-cycle-event-url` или
`--auto-wishlist-cycle`) добавляет
каждый результат Givee в SQLite-таблицу `verification_attempts`:
`recorded_at` (UTC), `account_key`, `event_id`, `task_id`, `task_type`,
`status`, `reason`, `message`. Записи только добавляются.

- `account_key` — `vault:<object_id>` для запуска с Vault, иначе
  `profile:<первые 16 hex SHA-256 пути профиля>`. Сырой путь не хранится: в нём
  может быть имя пользователя Windows.
- Cookies, токены, `data-result`, текст страницы и ключ CAPTCHA не хранятся.
- В `verification_attempts` не записываются: ранние остановки до цикла
  (вход, предусловия), результат Steam stage, режимы `--event-url` и
  `--start-url`, получение награды. С коммита `ad2c36c` итог каждого цикла,
  включая ранние остановки и Steam stage, записывается отдельной строкой в
  `event_cycle_attempts` (см. `docs/этапы/ЭТАП-16-GIVEE-VERIFICATION.md`,
  раздел «Цикл одной раздачи»).
- Не реализованы: запись намерения до клика (АРХИТЕКТУРА §8), таблицы
  `task_attempts` и `audit_log`. Явный запуск `--wishlist-cycle-event-url`
  история не блокирует: источник истины — состояние строки на странице.
  Только `--auto-wishlist-cycle` не предлагает события, которые этот аккаунт
  уже обработал.
- Ошибка SQLite при записи не прерывает runner: печатается
  `Verification history was not fully saved: <тип>: <сообщение>.`, затем
  обычный итог цикла. Записи, сделанные до ошибки, остаются.

`--verification-trace-path` теперь сохраняет также обмен с путём,
оканчивающимся на `/event/check`, любым методом. Исторический
`POST /action/check/…` сохраняется как раньше. В файле остаётся последний
обмен. Правила редакции:

- в JSON и в форме `key=value` значения ключей, содержащих `token`, `secret`,
  `password`, `cookie`, `csrf`, `captcha`, `session` или `result`, заменяются
  на `[REDACTED]`; `result` — значение для `data-result`;
- значения с разметкой (`<`) заменяются на `[REDACTED]`;
- форма разбирается строго, ключи — только `A–Z a–z 0–9 _ . - [ ]`;
- любое другое тело (HTML, multipart, текст) заменяется на
  `[REDACTED: N bytes]`;
- непрочитанный ответ записывается как `[UNAVAILABLE]`.

Прежняя редакция пропускала `_token` в multipart-теле, CSRF из
`<meta name="csrf-token">` HTML-ответа и значение `result` (найдено при ревью
PR #61).

## Что осталось UNKNOWN

1. Как выглядит подтверждённая строка у авторизованного пользователя.
   `btn-success` — вывод из источников 2–3, на авторизованной странице Givee
   **не наблюдался**. Если признак другой, код вернёт
   `FAILED: not_verified_after_check`, `NEEDS_USER_ACTION: result_unrecognized`
   или `NEEDS_USER_ACTION: verification_control_missing`, но не ложный
   `SUCCESS`. Остаточный риск: если Givee показывает видимый `btn-success` в
   ячейке кнопок у **невыполненной** задачи и при этом скрывает кнопку
   проверки, код вернёт `SUCCESS`. Рядом с видимой кнопкой проверки такой
   признак даёт `verification_state_ambiguous`. Проверяется по
   `verified_marker` и `unverified_control` в диагностике живого запуска.
2. Где Givee ставит `event-action-checking`. Код учитывает кнопку, строку и её
   предков.
3. Есть ли явный признак отказа. Сейчас отказ — «через `settle_ms` после
   окончания проверки видна только непроверенная кнопка». Если Givee завершит
   неуспешную проверку быстрее интервала опроса (100 мс), её не отличить от
   отсутствия реакции: результат будет `result_not_shown` после `timeout_ms`.
4. Метод, тело и ответ `/ru/event/check`; вызывает ли его кнопка проверки.
5. Куда текущий Givee ставит `data-result`.
6. Проверяет ли Givee строки сам при загрузке страницы.
7. Пройдут ли проверку `1515:1` и `1515:2` у аккаунта пользователя. Живой
   результат #1515 (18.11.2026, `11e13e5`) получен до подключения полного
   цикла (`7ca9b5a`), поэтому о них ничего не говорит.
8. Смысл и расположение `label-success` в строках.
9. Сколько Givee перекрашивает строку после проверки. `settle_ms` = 3000 мс
   выбрано с запасом, без наблюдений.
10. Перестраивает ли Givee таблицу во время проверки. Строка ищется заново
    при каждом опросе по описанию и порядковому номеру.
11. Соответствуют ли строки, найденные `has_text`, задачам парсера один к
    одному и по порядку. Нарушится, если текст задачи встречается в другой
    ячейке строки или в строке, которую парсер не считает задачей.
    `task_id` позиционный: `1515:3` — третья задача в списке.

Известное ограничение (не UNKNOWN): в режиме `--wishlist-cycle-event-url`
верификатор Givee создаётся с умолчаниями `timeout_ms=30000` и
`settle_ms=3000`. `--timeout-ms` задаёт только ожидание входа в Givee и Steam.
Проверка дольше 30 секунд даст `NEEDS_USER_ACTION: checking_timeout`.

## Ревью PR #61 (01.12.2026)

Дефекты найдены чтением кода и подтверждены тестами: каждый регрессионный
тест ниже падает на коде `294aeb5` и проходит после исправления.

| № | Дефект | Последствие | Исправление | Тесты |
|---|--------|-------------|-------------|-------|
| 1 | видимость по `offsetWidth`/`getClientRects()` | скрытый (`visibility: hidden`) `btn-success` давал ложный `SUCCESS: already_verified` | правило Playwright | `test_hidden_success_marker_is_not_taken_as_verified` (Chromium) |
| 2 | любой `btn-success` в ячейке кнопок считался успехом | ссылка `a.btn-success` рядом с кнопкой проверки давала ложный `SUCCESS` без клика | признак успеха рядом с непроверенной кнопкой → `verification_state_ambiguous` | `test_verified_marker_next_to_check_control_is_not_success`, `test_success_styled_link_next_to_check_control_is_ambiguous` |
| 3 | после окончания checking одна пауза `checking_grace_ms` (100 мс), затем `FAILED` | поздняя перекраска строки — ложный `FAILED`; строка без признака и без кнопки — угаданный `FAILED` | окно `settle_ms`; `result_unrecognized` | `test_verify_task_waits_for_marker_shown_after_checking_ends`, `test_verify_task_fails_only_after_the_settle_window`, `test_verify_task_does_not_guess_an_unclear_row_after_check`, `test_marker_restyled_after_checking_ends_is_verified` |
| 4 | ошибка браузера и нерешённая CAPTCHA после клика → `FAILED` | «не выполнено», хотя Givee мог принять проверку | после клика — `NEEDS_USER_ACTION`, до клика — `FAILED` | `test_verify_task_hands_unknown_outcome_after_click_to_user`, `test_verify_task_fails_on_browser_error_before_any_click`, `test_unsolved_captcha_after_click_is_handed_to_user` |
| 5 | номер строки считался по точному совпадению описания, а строки — по подстроке `has_text` | строка с более длинным описанием сдвигала номер: проверялась чужая строка, возможен ложный `SUCCESS` | номер по тому же правилу, что `has_text` | `test_longer_description_containing_the_task_text_is_not_its_row`, `test_verified_row_containing_the_task_text_is_not_the_task_row` |
| 6 | редакция trace | `_token` из multipart, CSRF из HTML `<meta>` и `result` попадали в файл | строгий разбор, `result`, размер вместо тела | `test_trace_redacts_givee_result_values`, `test_trace_redacts_markup_inside_json`, `test_trace_replaces_unparsed_bodies_with_their_size`, `test_trace_capture_writes_no_secret_from_check_exchange` |
| 7 | `sqlite3.Error` при записи истории не перехватывался | исключение после реальной проверки скрывало её итог | предупреждение, итог цикла печатается | `test_givee_history_error_is_reported_without_hiding_the_cycle` |

Проверено без изменений: SQLite-история пишет только идентификаторы и коды
результатов; `account_key` разделяет аккаунты (`vault:<id>` или хеш пути
профиля); диагностика строки не выводит текст, ссылки, query и
`data-result`; клик в каждом сценарии не больше одного.

## Как проверить вживую

Запуск выполняет пользователь в своём профиле; Steam Guard и вход
подтверждает сам:

```powershell
python -m givee_collector.givee_verification_runner `
  --wishlist-cycle-event-url https://givee.club/en/event/1515 `
  --profile-dir D:\givee-collector-profile `
  --wait-for-login `
  --timeout-ms 300000 `
  --history-db D:\givee-collector-data\history.sqlite3 `
  --verification-trace-path D:\givee-collector-data\trace.json
```

Каталог `D:\givee-collector-data` должен быть вне репозитория. Если #1515
закрыт, вместо `--wishlist-cycle-event-url …` указать
`--auto-wishlist-cycle --max-events 10`: runner сам выберет одну
необработанную раздачу с Wishlist (см. `docs/этапы/ЭТАП-16-GIVEE-VERIFICATION.md`,
раздел «Цикл одной раздачи»). Прислать:

- итоговую строку результата и строки `Auto selection: …`, если есть;
- строки `Wishlist target …` (AppID цели каждой задачи Wishlist);
- все строки `Givee task row diagnostic …` и `Steam store diagnostic …`, если
  есть; особенно значения `verified_marker`, `unverified_control` и
  `label_links`;
- что видно в строке задания на странице Givee до и после проверки: цвет и
  вид кнопки, есть ли иконка обновления.

Если результат `verification_state_ambiguous` или `result_unrecognized`,
повторно запускать не нужно: сначала прислать диагностику и описание строки.

Не присылать cookies, содержимое профиля, значения `data-result` и скриншоты
с именем аккаунта. Файл trace перед отправкой просмотреть: известные
секретные поля редактируются, но ответ Givee может содержать неизвестные
данные.

## Дополнение 01.12.2026: цель Wishlist из ссылки строки (`ede01d8`)

### Дефект

Цикл одной раздачи передавал каждой задаче Wishlist AppID награды: первую
ссылку `store.steampowered.com/app/` на странице (`event_analyzer`). Цель
задачи Wishlist задаётся её строкой, а не наградой.

### Источники

| № | Источник | Что показывает | Версия | Метка |
|---|----------|----------------|--------|-------|
| 1 | `docs/исследования/ИССЛЕДОВАНИЕ-GIVEE.md`, раздел 10.21 | на авторизованной странице #1508 три строки «Добавьте игру в список желаемого Steam» ведут на 4529690, 3634320 и 5329820; награда — 2792610 | 13.11.2026 | USER_PROVIDED_URLS |
| 2 | там же, раздел 10.6 | у анонима ссылки строк ведут на вход Givee | 13.11.2026 | OBSERVED |
| 3 | `longnull/GiveawayCompanion`, `GiveawayCompanion.user.js`, строка 768 | цель Wishlist: `.event-action-label a` строки с `.fa-plus-circle`; `href` без `#` или `a[href="#"]` с `data-steam-wishlist-appid`. Если AppID не извлечь из `href`, следует редиректу (`utils.resolveUrl`) | `421473ce`, v1.9.2 | OBSERVED (код) |
| 4 | `HCLonely/auto-task`, `src/scripts/website/GiveeClub.ts`, строки 187–240 | строка — `.event-actions tr`, описание — `.event-action-label a`; `appId` из `data-steam-wishlist-appid`, иначе ссылка после `getRedirectLink`, если она `^https?://store.steampowered.com/app/` | `567bdb32b2df` | OBSERVED (код) |
| 5 | `beltranamenabar/userscripts`, `givee.club.user.js` | `a.pseudo[data-steam-wishlist-appid]` открывает окно Wishlist | `43a93ecfa142` (27.06.2022) | OBSERVED (код, старый) |

### Правило проекта

- Цель принимается только из атрибута `data-steam-wishlist-appid` или из
  прямого `href` `http(s)://store.steampowered.com/app/<id>` ссылки
  `.event-action-label a` своей строки (строка ищется тем же правилом, что
  и проверка).
- Редиректам Givee проект не следует, в отличие от источников 3 и 4:
  неизвестно, что Givee записывает при переходе. Такая строка даёт
  `NEEDS_USER_ACTION: wishlist_target_unresolved:<задача>:target_link_unrecognized`
  до любого действия.
- Два разных AppID в строке или AppID рядом с нераспознанной ссылкой —
  `target_ambiguous`: соседняя ссылка может вести на другую игру.
- Диагностика `label_links=[…]` показывает вид каждой ссылки без пути и
  query: `appid_attr`, `appid_attr_invalid`, `steam_app`, `pseudo`,
  `other:<хост>`.

### UNKNOWN

- В какой форме текущий Givee отдаёт ссылку строки Wishlist авторизованному
  пользователю. Источник 1 — адреса, скопированные владельцем; способ
  копирования (адрес ссылки или адрес открывшейся страницы) не записан,
  поэтому форма `href` в DOM не подтверждена. Ответ даст `label_links`
  живого запуска.
- Цель строки `1515:3`.
