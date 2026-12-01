# Steam Store: состояния страницы для Wishlist — исследование 01.12.2026

## Цель

Найти причину живого результата

```text
NEEDS_USER_ACTION: steam_stage:wishlist_control_not_available (task_id=1515:3)
```

(event #1515, Cinema Tycoon, AppID 5080410, запуск с `--wait-for-login`) без
выдуманных селекторов: каждый селектор, который использует
`SteamWishlistHandler`, должен иметь публичное доказательство.

## Ограничение исследования

- Из среды агента `store.steampowered.com` и `givee.club` недоступны
  (`ERR_NAME_NOT_RESOLVED`), поэтому живая страница Cinema Tycoon в профиле
  пользователя не открывалась. Фактическое состояние страницы в запуске
  пользователя остаётся **UNKNOWN** до повторного запуска с новой диагностикой.
- Доказательства собраны из публичных сохранённых HTML-снимков Steam Store,
  зеркала JS/CSS Steam и исходного кода поддерживаемых расширений.
- Имена аккаунтов, SteamID и другие персональные данные из снимков в проект
  не переносятся.

## Источники

| № | Источник | Что подтверждает | Версия |
|---|----------|------------------|--------|
| 1 | `execute1337x/auto-free-game-licance-steam`, `debug_shots/03_store.html` | снимок страницы приложения у залогиненного пользователя (app 730) | `45875ee65489`, 16.09.2026 |
| 2 | `nnnSMM/Launcherg-Mod`, `public/demo-data/steam-3782920.html` | снимок анонимной страницы приложения | `90732bc4c364`, 24.05.2026 |
| 3 | `Nichno/Nichno.github.io`, `file1.html` | снимок страницы игры, уже находящейся в библиотеке (app 730) | `068842077a92`, 07.09.2025 |
| 4 | `SteamTracking/SteamTracking`, `store.steampowered.com/public/javascript/main.js` | функция Steam `AddToWishlist` | `4acc42276f21`, 21.10.2026 |
| 5 | `SteamTracking/SteamTracking`, `store.steampowered.com/public/css/v6/game.css` | актуальные CSS-классы страницы приложения | `132aa0a6d3d8`, 21.11.2026 |
| 6 | `IsThereAnyDeal/AugmentedSteam`: `FWaitlistDropdown.ts`, `CApp.ts`, `UserFactory.ts`, `FSkipAgecheck.ts`, `PAgecheck.ts` | признаки Wishlist, владения, страницы ошибки и age gate | `8d1031333bc7` (29.11.2025), `4b2132fa5223` (20.05.2026), `fc8407b14c00` (21.11.2024), `d9869ec6106a` (22.08.2024) |
| 7 | `HCLonely/auto-task`, `src/scripts/social/SteamWeb.ts` | серверные признаки Wishlist/библиотеки/региона | `d2a88fa635a7`, 18.08.2025 |
| 8 | `longnull/GiveawayCompanion` 1.9.2 (см. `docs/research/GIVEAWAY_COMPANION_STEAM_WISHLIST_REVIEW.md`) | отдельные сообщения «not logged in to Steam Community» и «not logged in to Steam Store» | 1.9.2 |

## Подтверждённые состояния страницы приложения

### 1. Вход выполнен, игры нет ни в Wishlist, ни в библиотеке

- `#queueActionsCtn.queue_actions_ctn` → `div#add_to_wishlist_area` →
  `a.add_to_wishlist` с `href="javascript:AddToWishlist( <appid>, 'add_to_wishlist_area', 'add_to_wishlist_area_success', 'add_to_wishlist_area_fail', … )"`;
- `div#add_to_wishlist_area_success` (inline `display: none`) со ссылкой
  `RemoveFromWishlist` («On Wishlist»);
- `div#add_to_wishlist_area_fail` (inline `display: none`);
- в шапке `#global_action_menu` есть `button#account_pulldown`.

Источники: 1, 5, 6 (`FWaitlistDropdown`).

### 2. Вход выполнен, игра уже в Wishlist

`#add_to_wishlist_area` скрыт, `#add_to_wishlist_area_success` показан.
Источники: 6 (`wishlisted = wishlistArea.style.display === "none"`), 7.

### 3. Steam Store не авторизован (анонимная страница)

- Страница приложения **не** перенаправляется на `/login`.
- В `#queueActionsCtn` вместо кнопки находится текст «Sign in to add this item
  to your wishlist, follow it, or mark it as ignored» со ссылкой
  `https://store.steampowered.com/login/?redir=app%2F<appid>…`.
- `#add_to_wishlist_area`, `#add_to_wishlist_area_success` и
  `#add_to_wishlist_area_fail` отсутствуют.
- В шапке есть `#global_action_menu a.global_action_link[href*="/login/"]`
  («sign in»), а `#account_pulldown` отсутствует.

Источник: 2. Дополнительно (4): `AddToWishlist` при `!g_AccountID` показывает
диалог «Please login…» и уводит на `/login?redir=app/<appid>`. Сессии Steam
Community и Steam Store могут расходиться (8), поэтому вход в Givee через Steam
не доказывает вход в Steam Store.

### 4. Вход выполнен, игра уже в библиотеке

- `.game_area_already_owned` («… is already in your Steam library»);
- `#add_to_wishlist_area*` отсутствуют полностью (в `#queueActionsCtn` только
  Follow/Ignore);
- `#account_pulldown` присутствует.

Источники: 3, 6 (`CApp`: `isOwned = .game_area_already_owned !== null`).

### 5. Возрастная проверка (age gate)

Отдельная страница `/agecheck/…` с `#app_agegate`. Источник: 6 (`PAgecheck`
подключается к `*://*.steampowered.com/agecheck/*`, `FSkipAgecheck` проверяет
`#app_agegate`). Augmented Steam умеет пропускать проверку, подставляя cookies
`birthtime`/`wants_mature_content`; **Collector этого не делает** — это обход
обязательного ручного подтверждения.

### 6. Страница ошибки (регион или недоступность)

`#error_box`. Источники: 6 (`CApp`: `isErrorPage = #error_box !== null`), 7.

## Асинхронный результат `AddToWishlist`

Из `main.js` (4):

- `AddToWishlist(appid, divToHide, divToShowSuccess, divToShowError, navref, divToHide2)`;
- запрос `$J.post('https://store.steampowered.com/api/addtowishlist', {sessionid, appid})`;
- `.done`: скрыть `divToHide`; при `data.success` показать `divToShowSuccess`,
  иначе `divToShowError`;
- `.fail`: показать `divToShowError`.

Следствие: после клика состояние меняется **асинхронно**, а проверка сразу после
`click()` почти всегда видит прежнее состояние. Collector не вызывает
`/api/addtowishlist` напрямую: это наблюдение из JS Steam, а не контракт
проекта. Используется обычный клик в интерфейсе и ограниченное ожидание
отображения `#add_to_wishlist_area_success` или `#add_to_wishlist_area_fail`.

## Отрицательное доказательство по селекторам от 18.11.2026

Селекторы `.queue_wishlist_ctn .add_to_wishlist`,
`.queue_wishlist_ctn .queue_wishlist_button`,
`.queue_wishlist_ctn .queue_btn_active` и `.btn_wishlist_active`:

- классов `queue_wishlist_ctn`, `queue_wishlist_button`, `btn_wishlist_active`
  нет ни в актуальном `game.css` (5), ни в снимках 1–3;
- живой запуск #1515 с ними всё равно вернул `wishlist_control_not_available`.

Вывод: эти селекторы не подтверждены и удалены из handler 01.12.2026.
Класс `.queue_btn_active` сам по себе существует (кнопки Follow и
«On Wishlist»), поэтому без привязки к `#add_to_wishlist_area_success` он
дал бы ложный успех от кнопки Follow.

## Вывод по блокеру #1515

`wishlist_control_not_available` возникает, когда на странице нет видимых
`#add_to_wishlist_area` и `#add_to_wishlist_area_success`. По доказательствам
это состояния 3–6. Для запуска с `--wait-for-login` наиболее вероятно
состояние 3: runner проверял вход в Steam только по URL `/login`, а анонимная
страница приложения туда не перенаправляет, поэтому ожидание входа не
запускалось. Какое состояние было фактически — **UNKNOWN** до повторного
запуска: теперь handler возвращает отдельные причины, а runner печатает
безопасную строку `Steam store diagnostic: …`.

## Дополнение 01.12.2026: какой элемент кликать (коммит `0681c9b`)

Проверено в офлайн-Chromium на синтетической странице, повторяющей структуру
состояния 1 и функцию `AddToWishlist` из (4)
(`tests/test_steam_wishlist_handler_browser.py`). Живая страница Steam не
открывалась.

- Обработчик кликал `div#add_to_wishlist_area`. Playwright кликает в центр
  элемента. Если область шире ссылки `a.add_to_wishlist`, центр не попадает в
  ссылку и `AddToWishlist` не вызывается. В тесте область 600 px, ссылка
  120 px — клик по области ничего не делает. Теперь первым кликается ссылка
  `#add_to_wishlist_area a[href*="AddToWishlist"]` (состояние 1), область
  осталась запасным вариантом.
- Селектор `a[href*="AddToWishlist"]` по всей странице удалён. При двух
  совпадениях `Locator.is_visible()` в Playwright бросает strict mode
  violation, и обработчик возвращал `FAILED steam_action_error:Error`. Кроме
  того, такая ссылка может относиться к другому приложению на странице.
- Селектор, совпавший с несколькими элементами, не разрешается угадыванием:
  `NEEDS_USER_ACTION wishlist_control_ambiguous` без клика.
- Исключение после клика — `NEEDS_USER_ACTION
  steam_action_error_after_click:<тип>`, а не `FAILED`: Steam мог принять
  действие. Повторный запуск сначала проверяет `#add_to_wishlist_area_success`.
- Диагностика `Steam store diagnostic: …` дополнена маркером
  `wishlist_add_link`.

## Дополнение 01.12.2026: страница того приложения (коммит `ede01d8`)

Проверено автономными тестами (`tests/test_steam_wishlist_handler.py`),
живая страница Steam не открывалась.

- Цель задачи Wishlist теперь — AppID из ссылки строки задания Givee, а не
  AppID награды (см. `GIVEE-VERIFICATION-DOM-2026-12-01.md`, раздел
  «Дополнение 01.12.2026: цель Wishlist»). Обработчик открывает
  `https://store.steampowered.com/app/<id>/`.
- После проверки входа и до любых маркеров Wishlist адрес страницы
  сверяется с целью: тот же хост, путь `/app/<id>…` или `/agecheck/app/<id>…`
  с тем же AppID. Иначе `NEEDS_USER_ACTION steam_app_page_mismatch` без
  клика. Причина: `#add_to_wishlist_area_success` на странице другого
  приложения давал ложный `SUCCESS already_on_wishlist`, а кнопка чужого
  приложения могла быть нажата.
- UNKNOWN: перенаправляет ли Steam вживую страницу приложения на другое
  приложение (например, после смены AppID или для пакета). Проверка
  защищает от этого случая, его частота не исследована.

## UNKNOWN

- фактическое состояние страницы Cinema Tycoon в профиле пользователя во время
  запусков 18.11 и 01.12;
- реальная ширина `#add_to_wishlist_area` относительно ссылки: в снимке (1)
  это блочный `div`, размеры не сохранены. Промах клика доказан только для
  области шире ссылки;
- разметка coming-soon страниц (`#add_to_wishlist_area2` упоминается в JS/CSS,
  живой снимок не исследован);
- принимает ли Givee игру в библиотеке вместо Wishlist (см.
  `МАТРИЦА-ВОЗМОЖНОСТЕЙ-ЗАДАЧ.md`, раздел 3);
- реальная длительность ответа `/api/addtowishlist` (выбран ограниченный
  таймаут 10 секунд);
- переход Steam на новый интерфейс страницы приложения в снимках до 16.09.2026
  не наблюдался, но не исключён.
