# Этап 9 — Steam Trading Cards Checker

## Цель

Надёжно определять, поддерживает ли конкретный Steam AppID Steam Trading Cards.

## Исследование

Для Steam Store найден публичный endpoint:

`https://store.steampowered.com/api/appdetails`

Он не требует ключа для запроса app details. В данных приложения присутствует массив `categories`; категория с `id=29` имеет описание `Steam Trading Cards`. Это позволяет проверять наличие карточек по структурированным данным, а не по названию игры или свободному тексту страницы.

Важное ограничение: это storefront endpoint Steam, а не официальный Steam Web API из документации Steamworks. Поэтому клиент должен быть изолирован и иметь консервативную обработку ошибок.

Исследование также подтверждено на актуальных данных: Givee сейчас показывает, например, Mossmingle и Cinema Tycoon как игры с Steam Trading Cards; SteamDB и другие публичные источники также отражают категорию Steam Trading Cards для этих AppID.

## Реализовано

- `SteamCardsChecker`;
- результат `SteamCardsResult`;
- проверка через `store.steampowered.com/api/appdetails`;
- проверка категории `id=29`;
- fallback-проверка точного описания `Steam Trading Cards`;
- консервативный результат `UNKNOWN` через `has_trading_cards=None`, если данные недоступны;
- unit-тесты для положительного, отрицательного, неизвестного и некорректного AppID случаев.

## Намеренно не сделано

- массовый опрос Steam;
- агрессивные retry;
- обход rate limits;
- использование Steam Web API key;
- автоматическое выполнение Givee-заданий;
- получение reward.

## Следующий шаг

Проверить этот checker на нескольких реальных AppID, полученных из текущих Givee-событий, затем определить минимальный Filter Engine, который будет выбирать только Steam + Trading Cards + заданные пользователем дополнительные критерии.
