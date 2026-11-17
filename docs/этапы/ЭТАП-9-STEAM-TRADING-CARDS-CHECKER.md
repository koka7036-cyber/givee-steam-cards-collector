# Этап 9 — Steam Trading Cards Checker

## Цель

Надёжно определять, поддерживает ли конкретный Steam AppID Steam Trading Cards.

## Исследование

Для Steam Store найден storefront endpoint:

`https://store.steampowered.com/api/appdetails`

В данных приложения присутствует массив `categories`; категория с `id=29` имеет описание `Steam Trading Cards`. Это позволяет проверять наличие карточек по структурированным данным, а не по названию игры или свободному тексту страницы.

Публичная главная Givee сейчас показывает среди активных раздач, например:

- Cinema Tycoon — Steam Trading Cards;
- Mossmingle — Steam Trading Cards;
- S. Chess — Steam Trading Cards;
- Stickman Killing Zombie — Steam Trading Cards.

Для Cinema Tycoon подтверждён AppID `5080410`, для Mossmingle — `5495900`, для Stickman Killing Zombie — `2792610`. Givee также показывает эти игры в активном списке с индикатором Steam Trading Cards. 

Независимые источники подтверждают соответствующие AppID: SteamRaw показывает Cinema Tycoon `5080410` и Mossmingle `5495900`; SteamDB показывает Stickman Killing Zombie `2792610`.

## Реализовано

- `SteamCardsChecker`;
- `SteamCardsResult`;
- проверка через `store.steampowered.com/api/appdetails`;
- проверка категории `id=29`;
- fallback-проверка точного описания `Steam Trading Cards`;
- консервативный результат `UNKNOWN` через `has_trading_cards=None`, если данные недоступны;
- unit-тесты для положительного, отрицательного, неизвестного и некорректного AppID случаев;
- live integration test для трёх текущих Givee-игр с Trading Cards.

## Намеренно не сделано

- массовый опрос Steam;
- агрессивные retry;
- обход rate limits;
- использование Steam Web API key;
- автоматическое выполнение Givee-заданий;
- получение reward.

## Следующий шаг

После успешного live integration test зафиксировать минимальный Filter Engine:

`Steam AND Trading Cards`

Затем добавить конфигурируемые дополнительные критерии, не привязывая фильтр только к названию раздачи.
