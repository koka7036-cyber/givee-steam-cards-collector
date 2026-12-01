# Актуальная веб-проверка Givee — 14.11.2026

Статус: OBSERVED / DOCUMENTED.  
Цель: зафиксировать изменения и подтверждения, полученные из публичного веб-доступа после предыдущего исследования.

## 1. Текущий список активных событий

14 ноября 2026 года публичная главная страница Givee показывает одновременно Promo и Raffle.

Наблюдаемые Raffle:
- Mossmingle — 3000 cdkeys, 2038 entries, шанс выиграть, +1 Steam library, Steam Trading Cards.
- Canada Clash — 2500 cdkeys, 1860 entries, шанс выиграть.
- Sweetie Candy Maze: Pink Raspberry — 2400 cdkeys, 705 entries, шанс выиграть, Steam achievements.
- Owl Skips — 1500 cdkeys, 1235 entries, шанс выиграть, Steam achievements, >90% positive reviews.

Наблюдаемые Promo:
- Stickman Killing Zombie — instant reward, Steam achievements, Steam Trading Cards.
- Maze Art: Purple — instant reward, Steam achievements.
- Knightica Epic Games — instant reward, >70% positive reviews.
- MEMOLOGY: GOYDA — instant reward, Steam achievements, Steam Trading Cards, >90% positive reviews.
- SKIBIDI — instant reward.
- A Game of Changes — instant reward, Steam achievements, +1 Steam library, Steam Trading Cards.
- Далее присутствуют дополнительные Steam/GOG/Epic Promo, включая признаки Steam achievements, Steam library counter, Trading Cards, reviews и Removed from Steam.

Источник:
https://givee.club/en

## 2. Подтверждение разделения Promo и Raffle

Публичная страница продолжает явно разделять:
- Promo → instant reward;
- Raffle → chance to win.

Для Collector это подтверждает необходимость двух отдельных reward flows. Нельзя считать Raffle просто отложенным Promo.

## 3. Актуальный Promo-пример

Promo #1508 Stickman Killing Zombie публично показывает:
- 3000 Steam cdkeys;
- instant giveaway;
- Steam achievements;
- Steam Trading Cards;
- обязательные действия:
  - Confirm account email;
  - Steam profile level 1+;
  - play free game 30 minutes;
  - play Steam demo 30 minutes;
  - три отдельные Wishlist строки;
  - Follow game;
  - Join Discord server;
  - Follow curator;
  - Join GameScrapper Steam group;
- финальная кнопка: Get cdkey.

Источник:
https://givee.club/en/event/1508

Важное наблюдение: одинаковая игра может использоваться в разных task instances. Нельзя дедуплицировать задания только по AppID/URL.

## 4. FAQ и задержки проверки

Актуальный FAQ Givee подтверждает, что проверка некоторых Steam-задач может зависеть от задержки синхронизации Steam:

- Steam Level/privacy может обновляться через несколько минут;
- Wishlist validation может не увидеть изменение сразу;
- playtime может обновляться с задержкой;
- Givee рекомендует проверять Recent Activity в Steam;
- публичность Steam-профиля влияет на проверку.

Источник:
https://givee.club/ru/faq

Это подтверждает проектное состояние WAITING_VERIFICATION и необходимость повторной проверки вместо немедленного FAILED.

## 5. CAPTCHA

Публичное исследование проекта уже зафиксировало разделение:
- reCAPTCHA v3 для login/registration;
- hCaptcha для финальной формы события.

Эта веб-проверка не выполняла реальные POST-запросы, не отправляла CAPTCHA и не проверяла серверный reward flow.

Следовательно:
- CAPTCHA provider layer остаётся в архитектурном плане;
- конкретная серверная семантика токена остаётся UNKNOWN;
- никакой обход CAPTCHA или антибот-защиты не реализуется.

## 6. GiveawayCompanion — актуальная проверка

Публичный репозиторий longnull/GiveawayCompanion доступен и указывает MIT License.

README прямо перечисляет поддержку Givee:
- confirm tasks;
- join Steam group;
- add to Steam wishlist;
- follow a game on Steam.

README также содержит disclaimer о возможном нарушении Terms of Service сайтов.

Источник:
https://github.com/longnull/GiveawayCompanion

Вывод проекта не меняется:
- GiveawayCompanion = технический reference;
- не runtime dependency;
- код не копируется без отдельного анализа;
- похожая функциональность не считается реализованной в Collector.

## 7. Что ещё неизвестно

Публичная веб-проверка не раскрывает:
- внутренние Givee action IDs;
- полный backend contract /action/check/{action.id};
- серверную семантику response.result;
- серверную обработку финального actions payload;
- точный reward response для Promo;
- фактический механизм Raffle winner selection/delivery;
- допустимые retry semantics серверной проверки.

Эти значения не подменяются догадками.

## 8. Решение по этапу 1

Публичная часть Stage 1 практически завершена.

Остаётся безопасно получить авторизованный технический снимок одной реальной раздачи без выполнения действий:
- внутренние task identifiers, если они видимы;
- target/action metadata;
- состояние уже выполненных задач;
- текст/состояние кнопок verification;
- reward state.

Не нужны:
- пароль;
- cookies;
- Steam Guard codes;
- MaFile;
- CAPTCHA tokens;
- другие секреты.

После этого Stage 1 можно закрывать и окончательно зафиксировать Stage 2/3.

## 9. Следующий шаг

Следующий этап — завершить/зафиксировать GiveawayCompanion review и затем выбрать технологический стек на основании уже собранных фактов.

До этого:
- Playwright/Selenium не выбираем;
- Task Engine не создаём;
- реальные task handlers не реализуем;
- реальные reward POST не отправляем.

