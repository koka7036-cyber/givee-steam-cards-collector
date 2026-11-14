# Повторная проверка GiveawayCompanion

**Репозиторий:** https://github.com/longnull/GiveawayCompanion  
**Дата исследования:** 13 ноября 2026 года  
**Проверенная ветка:** `master`  
**Проверенная версия userscript:** `1.9.2`  
**SHA файла `GiveawayCompanion.user.js`:** `98c89b7bfefe15d60f11f38137bc3f8ebcf51980`  
**Последний commit репозитория на момент проверки:** `421473ceec225368d07edbd8df8423457553e7c9` (13.11.2026 UTC)

## 1. Назначение

GiveawayCompanion — userscript для браузера, добавляющий панель быстрых действий на страницах сайтов с игровыми раздачами. Это не самостоятельный Collector, не серверный backend и не готовая архитектура многопользовательской системы.

README проекта прямо предупреждает, что использование скрипта может нарушать правила сайтов, на которых он запускается. Это предупреждение сохраняется как позиция автора репозитория, а не как самостоятельное толкование текущих правил Givee.

## 2. Лицензия

Текущий файл LICENSE содержит **MIT License**, copyright (c) 2018.

Ссылка: https://github.com/longnull/GiveawayCompanion/blob/master/LICENSE

MIT допускает использование и модификацию кода при включении уведомления об авторских правах и текста лицензии в копии или существенные части ПО. В текущем исследовании код не копировался.

Решение: использовать как технический референс. Если когда-либо будет принято отдельное решение заимствовать фрагмент, до этого зафиксировать источник/commit и выполнить условия MIT.

## 3. Текущее состояние и история изменений

- Текущая версия userscript: 1.9.2.
- Последний commit репозитория на момент проверки: `421473ceec225368d07edbd8df8423457553e7c9`, обновление домена Freeanywhere.
- Последняя запись CHANGELOG: v1.9.2 от 13.11.2026 — изменение домена Freeanywhere на `give.gamesforfarm.com`.
- Последний явно Givee-специфичный commit, найденный в истории: `709b8edc04feb22aa79ef387365983adc04cdff4`, v1.7.4 от 20.04.2024 — добавлена поддержка задания Follow a game.
- Начальное добавление поддержки Givee: commit `0201888a6b9cf30d17a5fbb4307628475c3d2285`, v1.6 от 30.12.2022.

Вывод: репозиторий обновлялся в ноябре 2026 года, но последние явно задокументированные изменения непосредственно для Givee относятся к апрелю 2024 года. Не считать это подтверждением актуальности селекторов Givee.

## 4. Фактически обнаруженная поддержка Givee

README заявляет для givee.club:
- подтверждение задач;
- вступление в Steam-группу;
- добавление в Steam Wishlist;
- Follow игры в Steam.

В коде v1.9.2 обнаружены следующие настройки Givee:

- активация только при наличии ссылки выхода из аккаунта (`a[href*="logout"]`);
- поиск Steam Group по строке `.event-actions tr:has(.fa-steam-symbol) .event-action-label a:not([href*="#"])`;
- поиск Wishlist по строкам с `.fa-plus-circle`;
- поиск Follow игры по строкам с `.fa-heart`;
- элементы подтверждения задач выбираются по `.event-action-buttons .glyphicon-refresh`.

Скрипт последовательно нажимает найденные кнопки подтверждения задач и ждёт исчезновения индикатора проверки в строке. Это подтверждение клиентского поведения userscript; оно не доказывает корректность серверной проверки Givee.

## 5. Steam-функции

В общем модуле Steam обнаружены функции:
- чтение состояния Steam-групп, Wishlist, Follow и Owned Apps;
- вступление/выход из Steam-группы;
- добавление/удаление игры из Wishlist;
- Follow/Unfollow игры;
- создание кнопок для соответствующих действий.

Для cross-origin запросов userscript использует grant `GM_xmlhttpRequest` и связанные grant API менеджера userscript.

Скрипт отслеживает уже добавленные цели Wishlist/Follow и не создаёт повторные кнопки для одного и того же target. При этом подтверждение строк Givee выполняется отдельно по каждой найденной кнопке refresh. Для Collector это полезное различие: действие над одинаковой Steam-целью можно не повторять, но каждая строка Givee должна оставаться отдельной задачей со своим статусом проверки.

## 6. Что не найдено в проверенном userscript

В проверенной версии `GiveawayCompanion.user.js` (4556 строк) поиск по коду не обнаружил обработчиков или интеграций для:
- CAPTCHA / hCaptcha / reCAPTCHA;
- SMS или телефонного подтверждения;
- Discord;
- Follow кураторов;
- игрового времени;
- запуска F2P-игры или Steam demo на заданную длительность;
- получения Promo ключа;
- регистрации и мониторинга Raffle до выбора победителей;
- полноценного парсинга и классификации всех типов задач Givee;
- фильтрации событий по Steam Trading Cards;
- MaFile Vault, изоляции нескольких аккаунтов и долговременной истории Collector.

Упоминания слова email присутствуют в коде, но относятся к логике других поддерживаемых сайтов и не являются обработчиком подтверждения Givee email.

Отсутствие реализации в этом userscript не доказывает, что соответствующая операция невозможна на Givee. Это только граница возможностей конкретного проверенного кода.

## 7. Важные ограничения для использования как референса

1. Селекторы привязаны к конкретной HTML-структуре Givee.
2. Логика Givee зависит от пользовательской авторизованной сессии.
3. Одна кнопка userscript не заменяет отдельные состояния задач Collector.
4. Дедупликация одинаковых Steam targets не должна удалять повторяющиеся записи заданий Givee.
5. Скрипт не реализует отдельные Promo/Raffle reward state machine.
6. README содержит предупреждение о потенциальном конфликте с правилами сайтов.
7. Автоматическое обновление userscript и браузерный менеджер расширений — отдельная модель развертывания, не равная backend/runtime Collector.

## 8. Решение для Givee Steam Cards Collector

**Использовать GiveawayCompanion только как технический референс; не делать его runtime-зависимостью и не копировать его код в MVP.**

Полезные идеи:
- распознавание Steam Group / Wishlist / Follow по разным признакам DOM;
- разделение Steam target actions и подтверждения заданий на Givee;
- проверка существующего состояния Steam до повторного действия;
- последовательное подтверждение отдельных строк задачи.

В Collector нужно реализовать собственную модель данных и проверок, рассчитанную на повторяющиеся задачи, различные targets, отдельные Promo/Raffle потоки, фильтрацию Steam Cards, историю и изоляцию аккаунтов.

## 9. Источники

- README: https://github.com/longnull/GiveawayCompanion/blob/master/README.md
- LICENSE: https://github.com/longnull/GiveawayCompanion/blob/master/LICENSE
- Userscript: https://github.com/longnull/GiveawayCompanion/blob/master/GiveawayCompanion.user.js
- CHANGELOG: https://github.com/longnull/GiveawayCompanion/blob/master/CHANGELOG.md
- Givee #1508: https://givee.club/ru/event/1508
- Givee #1491: https://givee.club/en/event/1491
- Givee #1510: https://givee.club/en/event/1510
- Givee #1513: https://givee.club/en/event/1513

## 10. Дополнительный разбор Steam state-check и действий — 13.11.2026

**Источник:** текущий публичный `master/GiveawayCompanion.user.js`, версия 1.9.2, SHA файла `98c89b7bfefe15d60f11f38137bc3f8ebcf51980`. Анализ выполнен чтением исходника; userscript не запускался, запросы к Steam не отправлялись.

### 10.1. Обнаружение задач на Givee

В конфигурации Givee используются DOM-селекторы:

- группа: `.event-actions tr:has(.fa-steam-symbol) .event-action-label a:not([href*="#"])`;
- Wishlist: строки `.fa-plus-circle`, включая вариант, где AppID берётся из `data-steam-wishlist-appid`;
- Follow Game: строки `.fa-heart`;
- подтверждение строки: `.event-action-buttons .glyphicon-refresh`;
- признак авторизованной страницы для активации интеграции: ссылка `a[href*="logout"]`.

Скрипт получает Steam targets из отображаемых строк Givee, но подтверждение задания остаётся отдельным действием: он нажимает найденную кнопку строки и ждёт исчезновения индикатора проверки. Это клиентская логика userscript, а не доказательство серверного результата Givee.

### 10.2. Первоначальная загрузка состояния Steam

В `steam.init()` исходник:
1. выполняет GET `https://steamcommunity.com/my/groups`;
2. проверяет HTTP 200 и факт перенаправления на login;
3. извлекает список групп из страницы;
4. читает Steam profile/miniprofile ID и наличие session state (само значение не сохраняется в нашем исследовании);
5. запрашивает `https://store.steampowered.com/dynamicstore/userdata/?v=275&id={user_id}&t={timestamp}`;
6. разбирает три массива userdata: `rgWishlist`, `rgFollowedApps`, `rgOwnedApps`.

State checks в userscript:
- `isJoinedGroup(group)`: поиск нормализованного group slug в загруженном списке;
- `isAppWishlisted(appId)`: проверяет `rgWishlist` **или** `rgOwnedApps`;
- `isAppFollowed(appId)`: проверяет `rgFollowedApps`.

**Важное отличие:** GiveawayCompanion считает принадлежащую аккаунту игру уже выполненным состоянием для своей кнопки Wishlist. Это решение конкретного userscript; оно не доказывает, что проверка Givee трактует Owned как Wishlist.

### 10.3. Обнаруженные Steam operation endpoints в исходнике

| Действие | Endpoint из исходника | Метод | Проверка результата внутри userscript |
|---|---|---|---|
| Вступить в группу | `https://steamcommunity.com/groups/{group}` | POST | После ответа повторно разбирается страница группы; ожидаемый статус `joined` |
| Добавить в Wishlist | `https://store.steampowered.com/api/addtowishlist` | POST | HTTP 200 и JSON `success === true` |
| Follow Game | `https://store.steampowered.com/explore/followgame/` | POST | HTTP 200 и тело ответа равно строке `true` |
| Проверить группу | `https://steamcommunity.com/groups/{group}` | GET | Различает joined, not_joined, approval, not_logged, not_found |

Для этих операций userscript получает session state из HTML страницы Steam и передаёт его в собственные запросы. Само значение session ID, cookies или какие-либо реальные данные аккаунта в документацию не записываются.

### 10.4. Группы: важные статусы

При разборе HTML группы скрипт различает:
- `joined` — обнаружена ссылка `ConfirmLeaveGroup`;
- `approval` — обнаружена ссылка `ConfirmCancelJoinRequest`, то есть ожидается одобрение;
- `not_joined`;
- `not_logged`;
- `not_found`;
- `wrong_page`.

После POST для Join Group скрипт повторно разбирает HTML ответа и помечает действие успешным только при статусе `joined`. Это полезный пример проверки состояния после действия, но не подтверждённый контракт Steam API и не гарантия, что любой тип группы проверяется одинаково.

### 10.5. Ограничения и решение для Collector

- Это внутренние endpoints, найденные в стороннем userscript; они не представлены в исследовании как официально документированный и гарантированно стабильный Steam API.
- Код использует cross-origin userscript requests и авторизованную Steam-сессию.
- Наличие endpoint в стороннем коде не подтверждает актуальную доступность, ограничения частоты, региональные условия или серверную семантику ответа на дату реализации.
- GiveawayCompanion не проверяет весь жизненный цикл Givee и не знает, что именно Givee примет в качестве подтверждения каждой строки.
- Код не копируется и не становится runtime-зависимостью Collector.
- Не реализовывать массовое выполнение этих POST-запросов на основании одного только этого исследования. Перед выбором обработчика нужны отдельные критерии разрешённого сценария, проверка уже существующего состояния и подтверждение результата.

**Вывод:** исследование уточнило потенциальную модель Steam state reader и разделение `target action` / `Givee task confirmation`. Оно не является решением по стеку и не переводит Steam handlers в SUPPORTED.


## 11. Финальная повторная проверка репозитория — 14.11.2026

Проверка выполнена повторно через GitHub. Репозиторий longnull/GiveawayCompanion остаётся публичным, не архивированным, основная ветка — master. Текущий CHANGELOG.md содержит v1.9.2 (2026-11-13); изменение v1.9.2 относится к домену Freeanywhere и не добавляет новой функциональности Givee. Последнее явно Givee-специфичное изменение в changelog — v1.7.4 от 20.04.2024: добавлена поддержка Follow a game.

README по-прежнему заявляет для givee.club четыре группы возможностей: подтверждение задач, Steam Group, Steam Wishlist и Follow Game. Новых заявленных Givee-возможностей в текущем README не обнаружено.

### Решение Stage 2

Stage 2 считается ЗАВЕРШЁННЫМ как исследование стороннего решения.

Подтверждено:
- лицензия MIT;
- актуальная публичная версия 1.9.2;
- Givee-specific support ограничена confirm/group/wishlist/follow game;
- Steam state checks и operation endpoints изучены как технический reference;
- отсутствуют обработчики CAPTCHA, Discord, curator follow, playtime, demo playtime, Promo reward и Raffle lifecycle;
- код не является официальным Givee/Steam API и не становится runtime-зависимостью Collector;
- актуальность старых Givee selectors после 2024 года не гарантируется.

Ограничение: исследование GiveawayCompanion не подтверждает серверный контракт Givee и не переводит какие-либо Collector handlers в SUPPORTED.

### Решение по заимствованию кода

В MVP код GiveawayCompanion не копируем. Используем только документированные идеи и наблюдения. Если в будущем потребуется заимствование отдельного фрагмента, перед этим фиксируем commit, источник, лицензионные условия MIT и границы заимствования.

### Источники повторной проверки

- https://github.com/longnull/GiveawayCompanion
- https://github.com/longnull/GiveawayCompanion/blob/master/CHANGELOG.md
- https://github.com/longnull/GiveawayCompanion/blob/master/LICENSE
- https://github.com/longnull/GiveawayCompanion/blob/master/GiveawayCompanion.user.js
