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

## Дополнительное runtime-исследование — 17 ноября 2026

Проведено повторное исследование текущей страницы и её browser runtime без выполнения заданий.

### Что подтверждено непосредственно текущим HTML/runtime

1. На странице подключены актуальные frontend assets:
   - `/assets/js/app.js?id=7448917213214421110`
   - `/assets/js/bootstrap.js?id=5698882059948802301`
   - `/assets/js/jquery.min.js?id=8279471429350983503`
   - `/assets/js/theme.js?id=4112563301023860083`
   - `/assets/js/vendor.js?id=1749595629022804614`

2. Кнопка получения награды в runtime имеет класс:
   `submit-event-actions`.

3. В HTML присутствует шаблон формы:
   `<form class="form-horizontal" id="event-form" action="/en/event/enter/1508" method="post">`

4. Перед отправкой формы в неё должен попасть hidden input:
   `name="actions"`
   со значением, формируемым frontend-шаблоном.

5. Форма содержит hCaptcha:
   `<div class="h-captcha" id="h-captcha" data-sitekey="...">`

6. Кнопка `Get cdkey` находится внутри `event-form` и имеет submit semantics.

7. В runtime обнаружены frontend-функции `submitEventActions` и `event_form`, которые работают с HTML form и вызывают `form.submit()`. Это подтверждает, что reward submission является обычной form submission, а не доказанным AJAX API.

### Новое важное следствие

Для **Reward Engine** теперь доказан реальный публичный form endpoint для события 1508:

`POST /en/event/enter/1508`

с полем:

`actions=<frontend-generated value>`

и обязательным hCaptcha в форме.

Это пока НЕ является доказательством точного значения `actions`, полного server-side payload или успешного reward response.

### Verification и Reward разделены

Текущие наблюдения позволяют чётче разделить два потока:

`task verification / auth flow`
→ подтверждение обязательных заданий

и отдельно:

`POST /en/event/enter/<event_id>`
→ reward entry / claim form
→ hCaptcha
→ серверная обработка награды.

Нельзя объединять эти операции в один универсальный HTTP-клиент.

### Что осталось неизвестным

- точное значение `actions`;
- как frontend формирует `actions`;
- какие task identifiers входят в него;
- точный ответ `POST /en/event/enter/<event_id>`;
- reward result / key payload;
- фактическая последовательность после verification;
- точный server-side механизм проверки каждой задачи;
- требуется ли отдельный CSRF token для reward form.

### Следующий контроль

Нужна авторизованная browser-сессия, в которой можно безопасно наблюдать обычный verification flow и, отдельно, обычную отправку reward form. Пока такой сессии нет, код reward/verification не реализуем по догадке.

## Следующий контроль

Нужен следующий безопасный шаг: получить фактический browser/network exchange обычной verification-операции в авторизованной сессии, если это доступно без обхода защит. Если network contract остаётся недоступен, verification client не реализовывать по догадке.


## Следующий контроль

Нужна точная runtime-проверка текущей Givee страницы. После неё можно определить реальный verification contract и только затем писать Stage 16 code.


## Уточнение контракта проверки задания — 17 ноября 2026

В существующем исследовательском документе дополнительно зафиксировано:

- публичный frontend `event-actions.js` выполняет отдельную проверку task через POST `/action/check/{action.id}`;
- объект `action` в авторизованной task-разметке ожидается из base64-атрибута `data-action`;
- перед POST используется `action.wait`;
- timeout одиночной проверки — 30 секунд;
- ответ анализируется по `success/error`;
- при `response.success === true` непрозрачный `response.result` записывается в `data-result`;
- финальная форма собирает все `data-result` и сериализует их в hidden field `actions`;
- групповой verification имеет отдельный цикл с состоянием `pending`, ограничением времени и защитой от параллельного запроса той же строки.

### Важное изменение оценки Stage 16

Теперь client-side contract описан значительно точнее:

`task action object`
→ `POST /action/check/{action.id}`
→ `response.result`
→ `data-result`
→ `JSON.stringify(all data-result)`
→ `POST /event/enter/{event_id}`

Но это всё ещё **OBSERVED client-side flow**, а не стабильный серверный API-контракт.

Неизвестны:
- реальные `action.id` для авторизованного события;
- точная структура `action`;
- полный request body/headers;
- server-side semantics `success/error/pending`;
- идемпотентность повторной проверки;
- точный reward response;
- серверная обработка hCaptcha.

### Решение

Stage 16 пока не переводится в реализацию HTTP-клиента.

Следующий шаг — получить один реальный авторизованный task instance и безопасно наблюдать обычную проверку в browser runtime. Если network exchange доступен без обхода защиты, зафиксировать request/response как fixture. Только после этого делать минимальный verification adapter.


## 2026-11-17 — минимальный browser-first adapter

После повторной проверки GiveawayCompanion реализация переведена на минимальный browser-first слой.

Добавлены:
- `src/givee_collector/givee_verification.py`;
- `tests/test_givee_verification.py`.

Adapter использует наблюдённый Givee DOM flow:
` .event-action-buttons .glyphicon-refresh ` → обычный click → ожидание `.event-action-checking .glyphicon-refresh`.

Контракт результата:
- `SUCCESS`;
- `FAILED`;
- `SKIPPED`;
- `NEEDS_USER_ACTION`.

HTTP transport Givee намеренно не реализуется. Reward flow и CAPTCHA остаются отдельным следующим этапом. Runtime E2E на авторизованной сессии ещё не выполнен.


## 2026-11-17 — корректировка browser-first adapter

После ревизии минимального adapter обнаружена потенциальная ложная сработка в определении авторизации: проверка наличия любой ссылки `/account/auth` на странице могла трактовать обычные task links как необходимость ручной авторизации.

Исправлено:
- убран широкий DOM-selector для определения auth state;
- `NEEDS_USER_ACTION` теперь выставляется только при фактическом переходе текущей страницы на `/account/auth`;
- добавлена регрессионная проверка, запрещающая возврат к широкому auth selector.

Это точечная корректировка, не меняющая подтверждённый Givee verification flow. Runtime E2E по-прежнему не считается выполненным до проверки в реальной авторизованной browser-сессии.


## 2026-11-17 — отдельный безопасный runner для одного verification cycle

Добавлен `src/givee_collector/givee_verification_runner.py`.

Назначение runner:
- открыть один Givee event URL;
- использовать отдельный persistent Playwright profile directory для одного аккаунта;
- выполнить только уже подтверждённый browser/DOM verification flow;
- вернуть `SUCCESS`, `FAILED`, `SKIPPED` или `NEEDS_USER_ACTION`;
- завершить браузерный context после цикла.

Ограничения:
- runner не принимает пароль, cookies или токены через CLI;
- секреты не выводятся в stdout;
- reward claim не выполняется;
- CAPTCHA/anti-bot bypass не выполняется;
- для авторизации используется только ручная сессия в выделенном профиле.

### Почему нужен отдельный persistent profile

Текущий `GiveeClient` создаёт новый browser context для read-only discovery. Это правильно для исследования, но не подходит как способ сохранить авторизованную пользовательскую сессию между запусками.

Runner поэтому использует Playwright `launch_persistent_context` с каталогом профиля, который явно передаёт пользователь. Это позволяет позже привязать один профиль к одному аккаунту без хранения пароля в проекте.

**Не использовать основной Chrome/Edge профиль.** Для каждого аккаунта нужен отдельный профиль проекта. Перед запуском persistent context основной браузер с этим профилем должен быть закрыт.

### Пример ручного запуска

```bash
python -m givee_collector.givee_verification_runner \
  --event-url https://givee.club/en/event/1508 \
  --profile-dir ./runtime/profiles/account-1
```

Первый запуск должен выполняться без `--headless`, чтобы пользователь мог вручную авторизоваться, если это потребуется. После успешной ручной авторизации следующий запуск использует сохранённую сессию в том же dedicated profile.

Это ещё не multi-account engine и не reward engine. Это минимальный контролируемый мост между существующей Playwright-инфраструктурой и реальным Givee verification cycle.

## 2026-11-17 — runner: ручная авторизация без закрытия браузера

При проверке сценария запуска обнаружен практический недостаток предыдущей версии runner: при редиректе на /account/auth браузерный context закрывался сразу после возврата NEEDS_USER_ACTION. Это не позволяло использовать runner как удобную точку первого запуска на ПК.

Исправлено точечно:
- добавлен --wait-for-login;
- при обычном (не headless) запуске runner может ждать, пока пользователь завершит обычную авторизацию в выделенном Givee-профиле;
- ожидание ограничено --timeout-ms;
- после выхода со страницы /account/auth runner продолжает тот же verification cycle;
- при таймауте возвращается NEEDS_USER_ACTION;
- headless + --wait-for-login намеренно не пытается ждать интерактивную авторизацию.

Новые тесты проверяют импорт runner и наличие coroutine для ручного auth wait.

### CI

После изменения runner CI успешно завершён:
- workflow: CI;
- run: #376;
- commit: 99d2f93a84320d64e0e0f36cafa73b38076125a9;
- conclusion: success.

### Фактическое ограничение текущего этапа

На текущем устройстве пользователя нет ПК, поэтому реальный авторизованный E2E cycle сейчас не запускается. Это не ошибка кода: для него нужен доступ к выделенному persistent browser profile с легитимной Givee-сессией.

Firecrawl не заменяет этот профиль: его browser session изолирована и в текущей проверке была неавторизована. TinyFish не используется из-за завершения бесплатного периода.

Следовательно, Stage 16 сейчас находится в состоянии:

CODE + TESTS + SAFE RUNNER + CI PASS
→ ожидает AUTHENTICATED E2E на выделенном профиле

Не переходить к reward claim и не реализовывать guessed HTTP client до подтверждения реального цикла.


## 2026-11-18 — подготовлен reward flow с разрешённым CAPTCHA provider

После уточнения требований проекта CAPTCHA-интеграция не исключается из reward flow.

Добавлено:
- реальный TwoCaptchaProvider для API v2;
- чтение API key только из runtime-конфигурации CAPTCHA_API_KEY;
- поддержка hCaptcha, которая наблюдена в финальной Givee event form;
- polling результата 2Captcha с ограниченным timeout;
- отсутствие CAPTCHA token, API key и provider credentials в результатах/логах;
- GiveeRewardSubmitter, который использует обычную Givee browser form #event-form;
- автоматическое заполнение hidden actions JSON из уже полученных data-result;
- извлечение data-sitekey из текущего Givee hCaptcha widget;
- передача полученного CAPTCHA token в стандартные hCaptcha response fields;
- обычная отправка #submitEventActions;
- консервативная классификация результата: SUCCESS только при HTTP-ответе без ошибки и явном .alert-success; иначе NEEDS_USER_ACTION/FAILED.

*Историческое: правило `.alert-success` не опиралось на наблюдение страницы
результата. С 01.12.2026 (#66) шаг награды никогда не возвращает `SUCCESS`,
CAPTCHA решается только внутри `#event-form` — см. раздел «01.12.2026 — шаг
награды: защита от повторной отправки и CAPTCHA формы (#66)».*

Проверенный внешний API-контракт 2Captcha:
- POST https://api.2captcha.com/createTask;
- POST https://api.2captcha.com/getTaskResult;
- для token-based CAPTCHA используется task ID и последующий polling результата.

Для Givee reward flow остаётся доказанным frontend contract:
data-result → JSON actions → POST /en/event/enter/{event_id} → hCaptcha → обычная form submission.

### Ограничение текущей реализации

--claim-reward намеренно не отправляет форму, если количество data-result меньше количества parsed required tasks.

Это важно: текущий wishlist-cycle умеет полноценно выполнить только Steam Wishlist task. Event #1508 содержит несколько других обязательных task types. Поэтому один Wishlist success не должен ошибочно превращаться в успешное получение награды.

Таким образом, инфраструктура reward + 2Captcha уже подготовлена, но настоящий полный E2E reward cycle будет тестироваться только после того, как все необходимые task handlers дадут data-result для выбранной раздачи.


## 18.11.2026 — 2Captcha расширен на общие browser CAPTCHA точки

По решению проекта 2Captcha используется не только для reward submission, но как общий provider для обнаруженных token-based CAPTCHA.

Добавлено:
- hcaptcha → HCaptchaTaskProxyless;
- recaptcha-v2 → RecaptchaV2TaskProxyless;
- recaptcha-v2-enterprise → RecaptchaV2EnterpriseTaskProxyless;
- recaptcha-v3 → RecaptchaV3TaskProxyless с поддержкой action/minScore/enterprise/apiDomain;
- общий browser helper captcha_browser.py, который обнаруживает поддерживаемый widget на текущей странице и инжектирует полученный token в стандартные response fields;
- применение helper в Givee auth, Steam auth, Givee verification и reward submission.

API key остаётся только runtime configuration через CAPTCHA_API_KEY. Ключ и CAPTCHA token не записываются в GitHub или обычные логи.

Важно: это не заменяет обязательную ручную обработку SMS/phone verification и других неподдерживаемых обязательных проверок.

## 18.11.2026 — составной task cycle

Подготовлен минимальный полный browser-first цикл для event #1514:
- подтверждение email;
- Steam Profile Level 1+;
- Wishlist игры.

Для EMAIL_CONFIRMATION и STEAM_LEVEL capability registry теперь использует GiveeBrowserVerifier как штатный verification handler. Для STEAM_WISHLIST сохраняется двухфазная схема Steam action → Givee verification.

Новый GiveeEventCycleRunner не делает вид, что unsupported task выполнен: если среди required tasks встречается неподдерживаемый тип, цикл останавливается с NEEDS_USER_ACTION.

Добавлены unit tests:
- успешное выполнение email + level + wishlist;
- остановка на unsupported Discord task.

Следующий обязательный этап — CI на актуальном head и затем один реальный authenticated E2E на echo_base_009. Только после доказанного task cycle можно включать reward claim в live запуск.
## 18.11.2026 — исправлен production wiring полного task cycle

Проверка кода выявила важный разрыв: GiveeEventCycleRunner был создан, но CLI run_wishlist_cycle ещё использовал старый SteamWishlistCycleRunner. Поэтому предыдущая формулировка о подготовленном полном цикле была преждевременной.

Исправлено:
- production runner теперь вызывает GiveeEventCycleRunner;
- EMAIL_CONFIRMATION и STEAM_LEVEL реально проходят через GiveeBrowserVerifier;
- STEAM_WISHLIST проходит SteamWishlistHandler → GiveeBrowserVerifier;
- reward submission по-прежнему разрешается только после получения data-result для всех parsed required tasks;
- общий TwoCaptchaProvider передаётся во все browser verification/reward paths.

После этого исправления полный цикл #1514 действительно представлен в production wiring, но live E2E ещё не доказан.



## 2026-11-18 — Stage 16: устранено хрупкое сопоставление Givee verification result

В givee_verification_runner.py найдено хрупкое место: Wishlist GiveeVerificationResult выбирался по тексту message и числу verified_tasks. Это не являлось надёжным идентификатором task instance.

Исправлено точечно: результат берётся по индексу конкретного GiveeTask в полном parsed task list. Добавлен regression test.

Commits: 2a3f211c19f6abea670cd9c2c68e8229fdb1053a, b66a705b6465145591ee1ecc47d9b74c075c6a7f.

CI для актуального head пока не подтверждён; authenticated E2E не выполняется до получения зелёного CI.


## 21.11.2026 — reward payload сделан явным

При ревизии reward submission обнаружено, что уже собранные data-result передавались в GiveeRewardSubmitter, но hidden field actions явно не заполнялся кодом и оставлялся на ответственность client-side click handler.

Исправление:
- input[name='actions'] теперь получает JSON-массив всех action_results непосредственно перед штатным #submitEventActions;
- отсутствие hidden field считается NEEDS_USER_ACTION;
- добавлен regression test.

Это остаётся browser-first реализацией: форма отправляется штатной кнопкой, CAPTCHA проходит через существующий TwoCaptchaProvider, guessed backend endpoint не добавляется.

Следующий контроль — дождаться зелёного CI на новом head и затем выполнить один локальный authenticated E2E на echo_base_009.
 

## 21.11.2026 — correction: hidden reward field

Первоначальный точечный reward payload fix использовал locator.fill() для hidden input[name='actions']. При ревизии это признано ненадёжным для скрытого input.

Исправлено:
- JSON action_results теперь записывается в hidden field через DOM evaluation;
- regression test моделирует этот путь;
- штатная кнопка #submitEventActions и существующий CAPTCHA flow не меняются.

Следующий контроль — зелёный CI и затем один локальный authenticated E2E.

## 21.11.2026 — repair reward regression fixture

Исправлен только test fixture reward submission после перехода на общий
browser CAPTCHA helper: selector hCaptcha, `locator.first`, click и
awaitable navigation result приведены к актуальному контракту Playwright.
Production reward flow не менялся.

`py -3.15 -m pytest -m "not integration" -q` проходит. Live integration
tests для Givee/Steam не считаются пройденными: их запуск завис без timeout
и был остановлен; authenticated E2E остаётся `NEEDS_USER_ACTION`.

Commit `8dc1a5d` отправлен в `feat/givee-verification-runner`; GitHub
connector пока не возвращает CI status для этого commit, поэтому CI не
считается подтверждённым.

## 21.11.2026 — static audit safety fixes

Точечно исправлены три подтверждённых риска перед live E2E:
- `verify_all()` теперь возвращает `FAILED` или `NEEDS_USER_ACTION` по
  результату общего CAPTCHA helper, а не может ошибочно сообщить `SUCCESS`;
- URL в optional verification trace редактирует чувствительные query fields;
- флаг `--claim-reward` разрешён только для полного
  `--wishlist-cycle-event-url`, где реально существует reward path.

Добавлены regression tests. `py -3.15 -m pytest -m "not integration" -q`
проходит. Durable history для результатов Stage 16 не реализована и не
добавлялась без согласованной модели; это отдельная будущая задача, не
доказательство live E2E.

## 21.11.2026 — локальная контрольная проверка ветки runner

Проверена ветка `feat/givee-verification-runner` на commit `3944d07`.

- рабочее дерево чистое и соответствует `origin/feat/givee-verification-runner`;
- PR #56 открыт в `main`, имеет состояние mergeable `CLEAN`;
- два GitHub CI smoke-check для актуальной ветки завершились `SUCCESS`;
- отдельный persistent profile для тестового аккаунта существует локально;
- `CAPTCHA_API_KEY` в runtime environment текущего запуска отсутствует.

Поэтому authenticated Givee/Steam E2E и получение награды в этом запуске
не выполнялись: без runtime-ключа нельзя подтвердить разрешённый CAPTCHA
flow. Пароли, cookies, MaFile, browser storage, CAPTCHA tokens и значения
ключей не читались, не записывались и не публиковались.

Контрольные тесты прошли без integration marker:

```bash
py -3.15 -m pytest -q tests/test_givee_verification_runner.py tests/test_givee_event_cycle.py tests/test_givee_reward.py tests/test_captcha.py tests/test_verification_contract.py
py -3.15 -m pytest -q -m "not integration"
```

Durable persistence Stage 16 по-прежнему отсутствует: Vault не заменяет
историю events/tasks/task results/reward results/errors. Это отдельный
будущий этап, а не причина подменять результат E2E на `SUCCESS`.

## 21.11.2026 — Vault-to-runner preflight

Перед browser cycle runner может загрузить конкретный encrypted Vault account
через интерактивный unlock и сравнить имя account record с именем dedicated
profile directory. Это предотвращает смешивание Vault account и browser state
ещё до запуска Chrome. Bridge возвращает только SteamID64, account name и
безопасный object identifier; он не передаёт MaFile/session material в browser.

Если token CAPTCHA нужен и `CAPTCHA_API_KEY` отсутствует, browser helper
возвращает `NEEDS_USER_ACTION` с сообщением `CAPTCHA_API_KEY missing`. Полный
authenticated E2E #1514 на `echo_base_009` пока не запускался.

Code path подтверждён двумя GitHub Actions `smoke` check для commit `c1a257a`.

## 01.12.2026 — Steam stage: вход в Steam Store, состояния страницы, асинхронный результат

Блокер event #1515 `steam_stage:wishlist_control_not_available` разобран по
публичным доказательствам (`docs/исследования/STEAM-WISHLIST-DOM-2026-12-01.md`).
Живой запуск не воспроизводился.

Изменения Steam stage:

- перед Wishlist cycle runner проверяет вход в Steam Store по маркерам
  страницы, а не только по URL `/login`. С `--wait-for-login` он ждёт входа
  пользователя в открытой вкладке не дольше `--timeout-ms`; без этого флага или
  в headless возвращает `NEEDS_USER_ACTION`;
- handler возвращает отдельные reason: `steam_login_required`,
  `steam_age_check_required`, `steam_store_page_unavailable`,
  `steam_game_already_owned`. Общий `wishlist_control_not_available` остаётся
  только для неизвестного состояния;
- после клика handler до 10 секунд ждёт `#add_to_wishlist_area_success` или
  `#add_to_wishlist_area_fail`, опрашивая страницу раз в 250 мс. Клик
  выполняется один раз;
- при `steam_stage:*` runner печатает `Steam store diagnostic: …`: host/path и
  состояния маркеров.

Givee stage не менялся. Перед первым реальным прохождением Givee stage нужно
проверить:

1. где в строке Givee находится `.label-success` и означает ли он
   подтверждение задачи — 17.11 он был виден уже на анонимной странице;
2. остаётся ли кнопка в ячейке во время проверки и где появляется
   `.event-action-checking` — GiveawayCompanion ждёт по всему документу;
3. какой network exchange выполняет текущий Givee при проверке — trace пишет
   только исторический `/action/check/`.

`STEAM_WISHLIST` остаётся `PARTIALLY_SUPPORTED`.

## 01.12.2026 — Givee stage: проверка по конкретной строке задания

Исследование и полная таблица результатов:
`docs/исследования/GIVEE-VERIFICATION-DOM-2026-12-01.md`. Givee из среды
агента недоступен; авторизованная страница не наблюдалась.

Ответы на три вопроса из предыдущего раздела:

1. `.label-success` больше не используется: 17.11 он был виден до любых
   действий. Признак подтверждения — `.event-action-buttons .btn-success`
   внутри строки (INFERRED по Auto-Task, стр. 196, и Kurotaku, стр. 38).
   Живьём не подтверждён.
2. Где появляется `.event-action-checking`, по-прежнему UNKNOWN. Установлено,
   что прежний поиск внутри ячейки кнопки не видел класс на `td`, `tr` и
   таблице. Новый код учитывает строку и её предков (эмпирически, локальный
   Chromium).
3. Trace сохраняет обмен `/event/check` любым методом, кроме исторического
   `POST /action/check/…`. Метод, тело и ответ — UNKNOWN.

Как Givee проверяет задание (по источникам, не вживую): в строке задания
кнопка с `.glyphicon-refresh`; после клика на время проверки появляется
`.event-action-checking .glyphicon-refresh`; после проверки выполненная
строка показывает `btn-success`. Явный признак отказа — UNKNOWN; сейчас отказ
означает, что проверка закончилась, а `btn-success` в строке нет.

Различие статусов:

- `SUCCESS` — `btn-success` в своей строке: до клика (`already_verified`) или
  после одной проверки (`verified_after_check`);
- `FAILED` — проверка закончилась без `btn-success`
  (`not_verified_after_check`), ошибка браузера или CAPTCHA;
- `NEEDS_USER_ACTION` — нужен вход в Givee, нет кнопки или их несколько,
  результат не появился за `timeout_ms`. Проверка не повторяется;
- `SKIPPED` — только `verify_all()`, если подтверждать нечего.

Для проверки без вмешательства в защиту доступны только видимые признаки
строки: классы и `data-type` кнопок, состояние индикатора проверки, наличие
`data-result`. Значение `data-result`, cookies и тексты не читаются в логи.

Runner печатает `Givee task row diagnostic …` и с `--history-db` записывает
результаты в `verification_attempts`.

Следующий шаг: живой запуск #1515 пользователем с `--history-db`, чтобы
подтвердить вид проверенной строки. `STEAM_WISHLIST` остаётся
`PARTIALLY_SUPPORTED`.

## 01.12.2026 — ревью PR #61: уточнение статусов

Раздел «Различие статусов» выше уточнён после ревью. Таблица и тесты —
`docs/исследования/GIVEE-VERIFICATION-DOM-2026-12-01.md`, раздел
«Ревью PR #61».

- `SUCCESS` — видимый `btn-success` в своей строке и нет видимой кнопки
  проверки вне него: до клика (`already_verified`) или после одной проверки
  (`verified_after_check`);
- `FAILED` — к концу окна `settle_ms` после проверки видна только кнопка
  проверки (`not_verified_after_check`); ошибка браузера до клика; строка
  или задача не найдена;
- `NEEDS_USER_ACTION` — дополнительно `verification_state_ambiguous`
  (признак успеха рядом с кнопкой проверки), `result_unrecognized` (нет ни
  признака, ни кнопки), `captcha_failed` и ошибка браузера после клика.
  Проверка не повторяется.

Trace больше не сохраняет `result` и тела, кроме JSON и простой формы.
Ошибка записи истории печатается предупреждением.

`btn-success` у авторизованного пользователя не наблюдался. Следующий шаг
прежний: живой запуск #1515 пользователем. `STEAM_WISHLIST` остаётся
`PARTIALLY_SUPPORTED`.

## 01.12.2026 — Цикл одной раздачи: проверка до действий, история итогов, автовыбор

Ветка `feat/mvp-single-event-cycle-2026-12-01` поверх ветки PR #61. Givee и
Steam из среды агента недоступны (DNS, в том числе из отдельного
MCP-браузера Playwright), поэтому всё ниже проверено только автономными
тестами. Живого цикла не было.

### Steam stage (`0681c9b`)

Кликается ссылка `#add_to_wishlist_area a[href*="AddToWishlist"]`, область
`div#add_to_wishlist_area` — запасной вариант. Селектор с несколькими
совпадениями — `NEEDS_USER_ACTION: wishlist_control_ambiguous` без клика;
исключение после клика — `NEEDS_USER_ACTION:
steam_action_error_after_click:<тип>`. Доказательства — раздел «Дополнение»
в `docs/исследования/STEAM-WISHLIST-DOM-2026-12-01.md`.

### Все задачи проверяются до первого действия (`3c00b0c`)

Раньше `GiveeEventCycleRunner` проверял задачи по одной. Wishlist и проверка
email выполнялись, затем цикл останавливался на неподдерживаемой задаче, и
событие оставалось выполненным частично. Теперь `cycle_task_blocker()`
просматривает весь список до создания верификатора и до действий:

- пустой список задач — `NEEDS_USER_ACTION: no_tasks_found`. Раньше это был
  ложный `SUCCESS: all_supported_required_tasks_completed`;
- задача без поддержки (кроме `STEAM_WISHLIST`) —
  `NEEDS_USER_ACTION: required_task_not_supported:<task_id>:<тип>`;
- Wishlist без Steam-страницы —
  `NEEDS_USER_ACTION: steam_context_missing:<task_id>`;
- цель Wishlist не прочитана из строки задания —
  `NEEDS_USER_ACTION: wishlist_target_unresolved:<task_id>:<причина>`
  (`ede01d8`, раздел ниже).

### История итогов цикла (`ad2c36c`)

С `--history-db` каждый цикл добавляет одну строку в SQLite-таблицу
`event_cycle_attempts`: `recorded_at` (UTC), `account_key`, `event_id`,
`status`, `stage`, `reason`. Результаты отдельных задач Givee по-прежнему
пишутся в `verification_attempts`. Записи только добавляются; база старой
версии получает таблицу при открытии.

`stage` — дальняя стадия, до которой дошёл цикл:

| `stage` | Где остановился цикл | Действия на событии |
|---------|----------------------|---------------------|
| `precondition` | вход в Givee или Steam, CAPTCHA входа, загрузка страницы события | не выполнялись |
| `eligibility` | событие этим циклом не выполнить: нет AppID, нет Wishlist, задача без поддержки, нет задач, не прочитана цель Wishlist | не выполнялись |
| `tasks` | выполнение или проверка задач | возможны |
| `reward` | форма награды могла быть отправлена: стадия ставится прямо перед кликом по `#submitEventActions` (#66) | выполнялись |
| `complete` | все задачи подтверждены Givee; форма награды не отправлялась | выполнялись |

`reason` — машинный код, без текста страницы и путей:

- остановки runner: `givee_login_required`, `givee_login_timeout`,
  `givee_login_captcha_failed`, `givee_login_captcha_requires_user_action`,
  `givee_event_redirected`, `givee_event_tasks_not_loaded`,
  `steam_app_not_resolved`, `wishlist_task_not_found`,
  `steam_login_required`, `steam_login_timeout`, `steam_login_captcha_failed`,
  `steam_login_captcha_requires_user_action`, `steam_store_login_required`,
  `steam_store_login_timeout`, `reward_results_incomplete`,
  `reward_already_attempted` (#66). Статус у всех —
  `NEEDS_USER_ACTION`, как и раньше;
- блокер цикла: `no_tasks_found`, `required_task_not_supported:…`,
  `steam_context_missing:…`, `wishlist_target_unresolved:…`;
- намерение перед действиями: `intent:tasks_started`,
  `intent:reward_started` (`4414a1a`, раздел ниже);
- остановка на задаче: `steam:<код обработчика Steam>` или
  `givee:<код верификатора Givee>`;
- успех без награды: `all_supported_required_tasks_completed`;
- награда: `givee_reward:http_<код ответа>` или `givee_reward:no_response`
  (форма отправлена), `givee_reward:not_submitted` (форма не отправлена,
  #66);
- непредвиденное исключение: до действий (`precondition`, `eligibility`) —
  `FAILED: unexpected_error:<тип>`; после возможных действий —
  `NEEDS_USER_ACTION: unexpected_error_after_action:<тип>`. Раньше исключение
  обрывало runner без статуса и без записи. Traceback печатается в stderr, в
  историю попадает только тип исключения.

Ошибка SQLite при записи итога печатается (`Cycle history was not saved: …`)
и не прерывает runner.

### Автоматический выбор одной раздачи (`ad2c36c`)

```powershell
python -m givee_collector.givee_verification_runner `
  --auto-wishlist-cycle `
  --profile-dir D:\givee-collector-profile `
  --wait-for-login `
  --timeout-ms 300000 `
  --history-db D:\givee-collector-data\history.sqlite3 `
  --max-events 10
```

1. Из `--history-db` берутся события, которые этот аккаунт уже обработал:
   любая стадия, кроме `precondition`. Они не открываются. Повторить такое
   событие можно только явным `--wishlist-cycle-event-url`.
2. В отдельном браузере Chrome без профиля, анонимно и только на чтение,
   выполняется существующий discovery pipeline: список событий, не больше
   `--max-events` необработанных, анализ страницы, AppID, Steam Trading Cards
   (`GiveeFilterEngine`: AppID и карточки обязательны), разбор задач. Профиль
   аккаунта не используется: его нельзя открыть дважды.
3. Выбирается первое в порядке списка событие, которое цикл может завершить:
   кандидат доступен, фильтр выбрал событие, есть ссылка Steam Store,
   `cycle_task_blocker()` не нашёл блокера, есть задача Wishlist. Причины
   отказа печатаются: `Auto selection: event <id> rejected: <код>`. Коды:
   `candidate_<статус>:<причина>`, `analysis_error:<тип>`,
   `filter_not_selected:<причины>`, `steam_store_url_missing`, коды
   `cycle_task_blocker()`, `wishlist_task_not_found`.
4. Для выбранного события выполняется ровно один обычный цикл, как с
   `--wishlist-cycle-event-url`. Авторизованная страница проверяется заново
   до первого действия. Награда не запрашивается: `--claim-reward` вместе с
   `--auto-wishlist-cycle` отклоняется.

Нет подходящего события — `SKIPPED: no_eligible_event`; ошибка обхода —
`FAILED: event_discovery_failed:<тип>`. Эти итоги в историю не пишутся:
события нет.

Live-тест `tests/test_wishlist_event_selection_live.py` (маркер
`integration`, workflow `Live tests`) выполняет тот же анонимный обход в
Chromium и печатает выбранное событие, типы задач и причины отказа. Наличие
подходящего события он не требует.

### UNKNOWN

- видны ли задачи анонимно на текущем Givee. Если нет, auto-режим отклонит
  события с `no_tasks_found` и вернёт `SKIPPED`. Ответ даст первый запуск
  `Live tests` с новым тестом;
- проходит ли анонимный обход Givee в Chrome у пользователя без
  дополнительной проверки сайта. В GitHub Actions read-only pipeline в
  Chromium прошёл 01.12.2026 (run `46588155144`);
- подходит ли сейчас #1515 и какое событие выберет auto-режим;
- всё, что перечислено в разделах выше: признак подтверждённой строки,
  `/ru/event/check`, `settle_ms`, поток награды.

`STEAM_WISHLIST` остаётся `PARTIALLY_SUPPORTED`. MVP не завершён: полный
цикл на реальном аккаунте не подтверждён.

## 01.12.2026 — Цель Wishlist из строки задания и запись намерения

Ветка `feat/mvp-single-event-cycle-2026-12-01`. Givee и Steam из среды
агента по-прежнему недоступны, поэтому всё ниже проверено только
автономными тестами (в том числе офлайн-Chromium). Живого цикла не было.

### Дефект: всем задачам Wishlist передавался AppID награды (`ede01d8`)

Runner создавал один `SteamWishlistTaskContext` из AppID награды (первая
ссылка `store.steampowered.com/app/` на странице, `event_analyzer`) и
передавал его каждой задаче Wishlist. Это противоречит исследованию:
в Promo #1508 три строки «Добавьте игру в список желаемого Steam» ведут на
4529690, 3634320 и 5329820, а награда — 2792610
(`docs/исследования/ИССЛЕДОВАНИЕ-GIVEE.md`, раздел 10.21: «AppID награды
нельзя автоматически подставлять в строки … Wishlist»). На коде `70d7e4a`
цикл с двумя такими задачами дважды добавлял в Wishlist игру-награду
2792610. Givee такую задачу не засчитал бы, а в Wishlist аккаунта попала бы
не та игра.

Теперь цель читается из строки своей задачи до первого действия:

1. `GiveeBrowserVerifier.steam_app_target(task, tasks)` находит строку тем
   же правилом, что и проверка (`_task_rows`, номер вхождения), и читает
   ссылки `.event-action-label a` этой строки. Ничего не кликается.
2. Цель принимается только из двух форм, известных по сторонним
   реализациям:
   - атрибут `data-steam-wishlist-appid` (GiveawayCompanion
     `421473ce`, auto-task `GiveeClub.ts` @ `567bdb32`, userscript
     beltranamenabar `givee.club.user.js` @ `43a93ecf`);
   - прямой `href` вида `http(s)://store.steampowered.com/app/<id>…`
     (auto-task, исследование 10.21).
3. Редиректы Givee и любые другие ссылки не открываются: их побочные
   эффекты на стороне Givee UNKNOWN. GiveawayCompanion и auto-task
   переходят по редиректу — проект этого сознательно не делает.
4. Задаче создаётся свой контекст с каноническим адресом
   `https://store.steampowered.com/app/<id>/` (без `snr` и query Givee).

Причины `wishlist_target_unresolved:<task_id>:<причина>` (статус
`NEEDS_USER_ACTION`, стадия истории `eligibility`, действий нет):

| Причина | Значение |
|---------|----------|
| `target_not_found` | в строке нет ссылки |
| `target_link_unrecognized` | ссылка не прямая Steam Store и без атрибута (например, редирект Givee) или атрибут не число |
| `target_ambiguous` | в строке два разных AppID или AppID рядом с нераспознанной ссылкой |
| `task_row_not_found`, `task_not_in_task_list` | строка задачи не найдена |
| `browser_error:<тип>` | ошибка Playwright при чтении строки |

Цикл разрешает цели всех задач Wishlist до первого действия: если хоть одна
не прочитана, событие не трогается. Runner печатает
`Wishlist target <task_id>: Steam app <id> (from the task row link).`, а при
`wishlist_target_unresolved` — `Givee task row diagnostic …` каждой задачи
Wishlist.

В диагностике строки появилось поле `label_links=[…]`: вид каждой ссылки
подписи без пути и query. Значения: `appid_attr`, `appid_attr_invalid`,
`steam_app`, `pseudo` (пустой `href` или `#…`), `other:<хост>` (для
относительной ссылки — `other:relative`); несколько признаков одной ссылки
соединяются `+`. Пример: `label_links=[appid_attr+pseudo]`.

`GiveeEventCycleRunner.run()` больше не принимает `steam_context`: этот
внутренний API вызывает только runner. Старый `SteamWishlistCycleRunner`
(явный контекст) не изменён.

### Дефект: Wishlist-маркеры чужой страницы Steam (`ede01d8`)

`SteamWishlistHandler` проверял состояние Wishlist на той странице, где
оказался после `goto`. Если Steam перенаправлял на другое приложение или на
витрину, видимая `#add_to_wishlist_area_success` чужого приложения давала
ложный `SUCCESS: already_on_wishlist`, а кнопка чужого приложения могла быть
нажата. Теперь после проверки входа и до любых маркеров адрес страницы
сверяется с целью: тот же хост, путь `/app/<id>…` или
`/agecheck/app/<id>…` с тем же AppID. Иначе —
`NEEDS_USER_ACTION: steam_app_page_mismatch`, без клика (в истории —
`steam:steam_app_page_mismatch`).

### Запись намерения до первого действия (`4414a1a`)

АРХИТЕКТУРА §8, шаг 1. Раньше итог цикла записывался только после его
завершения. Если процесс останавливался между действием и записью (Ctrl+C,
завершение процесса, сбой питания), в истории не оставалось строки, и
auto-режим мог снова выбрать событие.

Теперь перед первым действием стадии в `event_cycle_attempts` добавляется
строка-намерение:

| Когда | `status` | `stage` | `reason` |
|-------|----------|---------|----------|
| после всех проверок и разрешения целей Wishlist, до первого клика Steam или Givee | `NEEDS_USER_ACTION` | `tasks` | `intent:tasks_started` |
| прямо перед кликом по кнопке формы награды (`--claim-reward`), после проверок формы, CAPTCHA и поля `actions` (#66; до #66 — до сбора `data-result`) | `NEEDS_USER_ACTION` | `reward` | `intent:reward_started` |

Обычный запуск дописывает после неё строку итога. Если последняя строка
события — намерение, запуск был прерван: состояние Givee и Steam нужно
проверить вручную. Статус `NEEDS_USER_ACTION` выбран потому, что именно это
значение остаётся при аварии. Схема таблицы не меняется (стадии `tasks` и
`reward` уже допустимы), миграция не нужна. Как любая стадия кроме
`precondition`, строка-намерение исключает событие из auto-режима.

Если строку-намерение записать не удалось (ошибка SQLite), цикл
останавливается до действия: `FAILED: unexpected_error:<тип>`, стадия
`precondition`. События, остановленные до действий (`precondition`,
`eligibility`), строку-намерение не получают.

Механизм: `GiveeEventCycleRunner.run(before_first_action=…)` вызывает хук один
раз после проверок; runner входит в стадию через
`_CycleProgress.enter_action_stage()`, которая сначала пишет намерение, затем
меняет стадию. Без `--history-db` намерение не пишется, как и итог.

### Тесты

- `python -m pytest`: 282 passed, 6 deselected (live-тесты).
- Chromium: 21 passed. Новые офлайн-тесты строят строки Givee с прямой
  ссылкой, с `data-steam-wishlist-appid` и `href="#"`, с редиректом Givee, с
  чужим хостом `store.steampowered.com.evil.test`, без ссылки и с двумя
  AppID; проверяют, что на странице нет кликов и запросов проверки, а путь и
  query ссылки не попадают в диагностику.
- Новые тесты Steam handler падают на `70d7e4a`; новые тесты намерения —
  на `ede01d8`. Дефект AppID награды воспроизведён на `70d7e4a`
  отдельным скриптом.

### UNKNOWN

- какую игру указывает строка `1515:3` (текст «Wishlist this game» может
  означать игру-награду 5080410, но это не проверено) и в какой форме
  Givee сейчас отдаёт ссылку строки: прямой Store, атрибут или редирект.
  Ответ даст живой запуск: строки `Wishlist target …` или
  `label_links=[…]`;
- на авторизованной странице первая ссылка Store может оказаться ссылкой
  задания, а не награды: `event_analyzer._find_app_url` берёт первую
  ссылку `store.steampowered.com/app/` на странице. В цикле AppID награды
  теперь нужен только как условие запуска (`steam_app_not_resolved`) и для
  страницы проверки входа в Steam, поэтому цель Wishlist от него не
  зависит. Auto-режим фильтрует карточки по анонимной странице, где ссылки
  строк #1508 вели на вход Givee (исследование, раздел 10.6); порядок
  ссылок на других событиях UNKNOWN;
  *Историческое: исправлено в `16b83e8` (#65), см. раздел «AppID награды не
  из строки задания».*
- засчитывает ли Givee задачу Wishlist для игры, которая уже в библиотеке;
- форма кнопки Wishlist у игр «coming soon» (цели #1508 были именно такими).

`STEAM_WISHLIST` остаётся `PARTIALLY_SUPPORTED`. MVP не завершён.

## 01.12.2026 — AppID награды не из строки задания (#65)

Ветка `feat/mvp-single-event-cycle-2026-12-01` (PR #63), коммит `16b83e8`.
Givee и Steam из среды агента недоступны; проверено офлайн-тестами.

### Дефект

`GiveeEventAnalyzer` брал первую ссылку `a[href*="store.steampowered.com/app/"]`
страницы как ссылку игры-награды. На анонимной странице #1508 ссылки строк
заданий вели на вход Givee (исследование, раздел 10.6), поэтому первой
оказывалась ссылка награды 2792610. На авторизованной странице ссылки строк
ведут прямо в Steam Store (раздел 10.21). Если строка задания стоит в DOM
раньше ссылки награды, AppID награды, проверка Steam Trading Cards, код
`steam_app_not_resolved` и страница проверки входа в Steam относились бы к
игре задания. Офлайн-тест воспроизводит это на прежнем коде: 4529690 (цель
Wishlist) вместо 2792610.

### Исправление

Ссылки внутри подписи строки задания (`.event-action-label a`; тот же
контейнер, из которого `GiveeBrowserVerifier.TASK_LABEL_LINK_SELECTOR`
читает цель задачи, источник — GiveawayCompanion `421473ce`, строка 768) не
учитываются при поиске ссылок Store и SteamDB награды. Селекторы:
`STEAM_STORE_APP_LINK_SELECTOR` и `STEAMDB_APP_LINK_SELECTOR` в
`event_analyzer.py`, исключение — `:not(.event-action-label a)`.

- Новых селекторов блока награды не добавлено: берётся первая ссылка вне
  подписей задач, как и раньше.
- Если вне подписей задач ссылки Store нет, AppID награды не определяется:
  цикл останавливается с `steam_app_not_resolved`, auto-режим отклоняет
  событие (`steam_store_url_missing`), фильтр — `SKIPPED:
  steam_app_id_missing`. AppID задания наградой не становится.
- Анонимные страницы не меняются: там ссылки строк ведут на вход Givee, и
  исключение их не затрагивает.

### Тесты

- `python -m pytest`: 284 passed, 6 deselected (live-тесты).
- Chromium: 23 passed. Новый тест
  `tests/test_event_analyzer.py::test_task_row_store_link_is_not_taken_for_the_reward_game`
  строит синтетическую страницу, где строка задания со ссылкой на 4529690
  стоит раньше ссылки награды: анализатор возвращает 2792610 и SteamDB
  награды, а без ссылки награды — `None`. Оба случая падают на `cde1c44`.

### UNKNOWN

- порядок ссылок и расположение ссылки награды на авторизованной странице;
- есть ли на авторизованной странице другие ссылки Store вне подписей задач
  (например, в соседних блоках). Если есть и стоят раньше ссылки награды,
  проблема вернётся; ответ даст живой запуск (#57) или первый запуск
  `Live tests` (#67).

`STEAM_WISHLIST` остаётся `PARTIALLY_SUPPORTED`. MVP не завершён.

## 01.12.2026 — шаг награды: защита от повторной отправки и CAPTCHA формы (#66)

Ветка `feat/mvp-single-event-cycle-2026-12-01` (PR #63), коммит `223f4b4`.
Givee и Steam из среды агента недоступны; проверено офлайн-тестами.
Источники, полная таблица дефектов и инструкция живого шага —
[`docs/исследования/НАГРАДА-GIVEE-2026-12-01.md`](../исследования/НАГРАДА-GIVEE-2026-12-01.md).

### Исследование

Ни одна найденная публичная реализация (GiveawayCompanion `421473ce`,
HCLonely/auto-task `567bdb32`, Saulios/RedditSteamGameInfo) не получает
награду Givee. Наблюдения проекта противоречат друг другу: форма
`#event-form` в HTML (17.11), та же форма в модальном шаблоне
`tmpl-event-form-modal` (13.11), переменная `/ru/event/claim_reward` в v2
(17.11). Какой путь использует авторизованная страница — UNKNOWN. Страница
после отправки формы не наблюдалась ни разу.

### Дефекты и исправления

1. **Повторная отправка.** Повторный `--claim-reward` снова отправлял форму.
   Теперь `--claim-reward` требует `--history-db`, а если у аккаунта по
   событию есть строка стадии `reward`, цикл до запуска браузера возвращает
   `NEEDS_USER_ACTION: reward_already_attempted` (стадия `precondition`).
2. **Стадия `reward`.** Ставилась до сбора `data-result`. Теперь — хуком
   `before_submit` прямо перед кликом, поэтому «стадия `reward`» означает
   «форма могла уйти». Форма не ушла — стадия `complete`, `reason`
   `givee_reward:not_submitted` или `reward_results_incomplete`.
3. **Ложный `SUCCESS`.** Был при HTTP < 400 и видимом `.alert-success`.
   Теперь после клика: нет загрузки страницы — `NEEDS_USER_ACTION`; HTTP ≥ 400
   — `FAILED`; иначе `NEEDS_USER_ACTION` с кодом HTTP, путём страницы и
   классами видимых `.alert` (текст не выводится). `GiveeRewardResult`
   получил поле `submitted`.
4. **CAPTCHA не той формы.** Решалась первая CAPTCHA страницы, в том числе
   reCAPTCHA входа. Теперь `solve_form_hcaptcha` решает только ровно один
   `#event-form .h-captcha[data-sitekey]`.
5. **Токен вне формы.** `textarea` создавались в `document.body`, и
   `h-captcha-response` не уходил с формой. Теперь поля ищутся и создаются
   внутри `#event-form`; если форма исчезла во время решения —
   `NEEDS_USER_ACTION` без клика.
6. **Нет ключа 2Captcha.** Давало `FAILED`, теперь `NEEDS_USER_ACTION`.

`solve_page_captcha` (вход Givee и Steam, проверка задач) не изменился.

### Тесты

- `python -m pytest`: 300 passed, 6 deselected (live-тесты).
- Chromium: 25 passed. Новый `tests/test_givee_reward_browser.py` (2 теста)
  отправляет синтетическую форму на локальный сервер и проверяет POST: в нём
  есть `actions` и `h-captcha-response`; reCAPTCHA входа провайдеру не
  передаётся. Оба теста падают на `31ae6a6` по поведению.
- `tests/test_givee_reward.py` (9 тестов) переписан под новый контракт;
  новые тесты runner — 9 случаев, из них 6 падают на `31ae6a6` (остальные —
  границы guard'а: форма не уходила, другой аккаунт, запуск без
  `--claim-reward`).

### UNKNOWN

- путь награды авторизованной страницы: форма в DOM, модальный шаблон или
  `/ru/event/claim_reward`;
- что делает клик `#submitEventActions` в v2. Если он открывает модальное
  окно, загрузки страницы не будет и шаг вернёт
  `NEEDS_USER_ACTION: givee_reward:no_response`;
- ответ на `POST /event/enter/{id}`, идемпотентность, признак выданного
  ключа;
- есть ли `data-result` у подтверждённых строк после перезагрузки страницы.

Шаг награды не подтверждён на реальном сайте. `STEAM_WISHLIST` остаётся
`PARTIALLY_SUPPORTED`. MVP не завершён.

### Следующий шаг

Один живой шаг `--claim-reward` выполняет владелец после #57 — Issue #69.
До наблюдения страницы результата шаг награды `SUCCESS` не возвращает.
