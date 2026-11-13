# Исходные материалы, достоверность и терминология

## 1. Исходные материалы

### «Исследование Givee Steam Cards.txt»

Содержит исходный план проекта с этапами 0–27. Последовательность сохранена в файле IMPLEMENTATION_ROADMAP.md. План не считается отчётом о выполненной реализации.

### «Подготовка окружения проекта.txt»

Содержит сведения о подготовке окружения, пользовательское сообщение о допустимости CAPTCHA-сервиса и требования хранить API-ключ только в защищённой конфигурации backend/runtime.

Сообщение о разрешении Givee использовать внешний CAPTCHA solver помечается USER_REPORTED. Независимая проверка не выполнена.

## 2. Метки достоверности

- OBSERVED — непосредственно наблюдалось;
- DOCUMENTED — подтверждено официальной документацией;
- USER_REPORTED — сообщено пользователем;
- INFERRED — логический вывод;
- UNKNOWN — неизвестно;
- REVALIDATION_REQUIRED — необходимо повторно проверить перед реализацией.

## 3. Терминология

- **Promo** и **Raffle** — разные типы событий Givee.
- **SteamID64** — идентификатор аккаунта Steam.
- **Givee Account ID** — идентификатор аккаунта Givee.
- **MaFile** — экспортируемая структура данных Steam Guard/аккаунта; точная схема проверяется на тестовом экспорте.
- **Vault Object ID** — случайный внутренний идентификатор объекта Vault, не равный SteamID64.
- **Key Envelope** — зашифрованный конверт корневого ключа.
- **DEK** — ключ шифрования данных отдельного аккаунта.
- **VRK** — корневой ключ Vault.
- **KEK** — ключ, защищающий корневой ключ.
- **Tombstone** — запись о том, что объект окончательно удалён и не должен возвращаться при восстановлении.

## 4. Правило

Нельзя повышать USER_REPORTED или INFERRED до OBSERVED/DOCUMENTED без новых доказательств. Неизвестные факты остаются неизвестными и не используются как основание для автоматических действий.

## 5. Конфиденциальные подтверждения поддержки

Владелец проекта сообщил о полученных конфиденциальных ответах поддержки Valve и Givee, разрешающих личную автоматизацию в ранее обсуждённом объёме, включая Steam-задания, CAPTCHA/SMS/телефонные сценарии и ранее обсуждавшиеся антибот-проверки.

Метка: USER_REPORTED_CONFIDENTIAL.

Правила обращения:
- не просить владельца публиковать переписку;
- не сохранять тексты писем, номера обращений, имена сотрудников, email-адреса или личные данные;
- не называть сообщение публичным изменением соглашения Steam или Givee;
- сохранять ранее утверждённые функции в области проекта;
- не додумывать неописанные технические детали;
- при необходимости ссылаться только на публичные документы отдельно от конфиденциального сообщения.

## 6. Публичные источники повторной проверки 13.11.2026

- Главная Givee: https://givee.club/ru — активные Promo и Raffle.
- Пример Raffle #1513: https://givee.club/en/event/1513 — повторяющиеся задания с разными целями, требование сохранять задачи до выбора победителей.
- FAQ Givee: https://givee.club/ru/faq — публичность Steam-профиля и возможные задержки проверки Level, Wishlist и Playtime.
- Steam Subscriber Agreement: https://store.steampowered.com/agreement/?l=english — публичная формулировка раздела 4.C и исключение expressly permitted в контексте раздела 4.B.

Эти публичные источники не содержат конфиденциальную переписку владельца.

## 7. Публичные клиентские источники Givee — проверка 13.11.2026

Прочитаны без входа в аккаунт и без отправки запросов:

- `https://givee.club/assets/user/js/event-actions.js?3110251215` — обработчики одиночной и групповой проверки, публичные клиентские маршруты и сбор массива `data-result`.
- `https://givee.club/assets/user/js/main.js?timestamp=1205242052` — AJAX-обработчик форм входа/регистрации и отдельный reCAPTCHA v3 поток.
- `https://givee.club/ru/event/1508` — Promo #1508, форма `/ru/event/enter/1508`, CTA «Получить ключ».
- `https://givee.club/en/event/1491` — Promo #1491, форма `/en/event/enter/1491`, CTA Get cdkey.
- `https://givee.club/en/event/1510` — Raffle #1510, форма `/en/event/enter/1510`, CTA Register entry.
- `https://givee.club/en/event/1513` — Raffle #1513, форма `/en/event/enter/1513`, CTA Register entry.

Наблюдаемая client-side форма использует скрытое поле `actions` и hCaptcha widget. Серверная обработка этих полей не исследована. Никакие формы или action-check endpoints не отправлялись.


## 8. Авторизованный DOM и action ID Promo #1508 — 14.11.2026

Выполнен read-only осмотр авторизованной страницы Promo #1508. В href восьми Steam task rows обнаружены Givee routes /ru/action/go/{id} и ID: 7236, 7237, 7243, 7253, 7238, 7239, 7241, 7242. Два условия — email confirmation и Steam Level — не имели отдельного action/go ID в просмотренном DOM.

Связь этих ID с Steam targets построена по порядку строк на странице и списку Steam URL, ранее переданному владельцем (см. GIVEE_RESEARCH.md, разделы 10.21 и 10.24). Это ORDERED_CROSS_REFERENCE, не прямое подтверждение server payload. Targets отдельно сверены с Steam AppDetails в ранее сохранённом исследовании.

Для /ru/action/go/7236 выполнен один анонимный GET: результатом стала страница входа /ru/account/auth, целевой Steam URL не был виден без авторизации. Другие action IDs публично не разрешались.

Предел исследования: не нажимались кнопки и не открывались task links из авторизованной страницы; не отправлялись POST /action/check/{id} и event-entry формы; CAPTCHA не проходилась; Steam/Givee состояние аккаунта не изменялось. Секреты и session data не извлекались и не сохранялись.

Метки: OBSERVED_DOM_ID, USER_PROVIDED_URLS, ORDERED_CROSS_REFERENCE, REVALIDATION_REQUIRED.


## 9. Публичная инструкция The Descendant (#1) — 14.11.2026

Источник: https://givee.club/en/event/1 (анонимный read-only HTML scrape).

Страница содержит Reward description, Steam Store link для AppID 351940 и отдельный блок How to get a free Steam copy с GIF и текстом Install game. В полученном публичном HTML не обнаружены task rows Givee, маршруты `/action/go/{id}` / `/action/check/{id}`, event-form или CTA Promo/Raffle.

Инструкция интерпретирована как event-level reward instruction, а не Task Instance. Сам Steam Install game action не открывался и не нажимался; факт добавления игры к аккаунту и серверное подтверждение награды неизвестны.

Метки: OBSERVED_PUBLIC_HTML, DOCUMENTED_PAGE_INSTRUCTION, UNKNOWN_REWARD_CONFIRMATION.


## 10. Завершённая Raffle #920 — 14.11.2026

Источник: https://givee.club/en/event/920 (анонимный публичный HTML scrape).

В HTML наблюдался `<div class="event-ended">Attention! This raffle has ended.</div>`. В извлечённой видимой области не обнаружены winner list, индивидуальный registration status или reward delivery/claim confirmation. Не нажимались ссылки и не выполнялись account actions.

Подтверждён только `event_status=ENDED`. Выбор победителей, участие конкретного аккаунта и доставка ключа остаются UNKNOWN.

Метки: OBSERVED_PUBLIC_HTML, EVENT_STATUS_ENDED, WINNER_STATUS_UNKNOWN, REWARD_DELIVERY_UNKNOWN.
