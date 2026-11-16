# Этап 7 — Event Analyzer

**Статус:** реализация в работе  
**Ветка:** `feature/stage-7-event-analyzer-2026-11-17`

## Цель

Извлекать структурированные признаки конкретной страницы раздачи Givee в read-only режиме.

## Что подтверждено исследованием

На текущем публичном Givee:

- главная страница различает `Promo instant reward` и `Raffle chance to win`;
- на странице Promo встречается блок `Get a free Steam cdkey`;
- на странице Raffle встречается блок `Enter this raffle to win a free Steam cdkey`;
- страницы содержат ссылки на Steam Store вида `/app/{AppID}`;
- страницы содержат ссылки на SteamDB вида `/app/{AppID}`;
- встречаются признаки `Supports Steam achievements`, `Drops Steam trading cards`, `Adds +1 to Steam library counter`, рейтинги отзывов, `AAA game`, `Removed from Steam`;
- для раздач с заданиями присутствует таблица действий;
- для Raffle дополнительно присутствуют количество ключей, число участников и таймер;
- для Promo в наблюдаемой странице есть кнопка/действие получения ключа после выполнения условий;
- некоторые страницы показывают предупреждение о взрослом контенте.

## Реализация

Добавлен read-only `GiveeEventAnalyzer`, который извлекает:

- `event_id`;
- URL;
- заголовок страницы;
- тип события: `PROMO`, `RAFFLE`, `UNKNOWN`;
- количество Steam cdkeys;
- название игры;
- Steam AppID;
- Steam Store URL;
- SteamDB URL;
- наблюдаемые индикаторы игры;
- тексты заданий.

Analyzer не нажимает кнопки, не открывает task links и не выполняет CAPTCHA.

## Тестирование

Добавлен read-only публичный интеграционный тест, который ищет на текущей публичной странице Givee по одному событию Promo и Raffle и передаёт их через Analyzer. Тест не выполняет задания и не нажимает reward-действия.

Unit-тесты покрывают:

- Promo;
- Raffle;
- reward count;
- game title;
- Steam AppID;
- Steam Store/SteamDB;
- игровые индикаторы;
- задачи.

## Что пока не фиксируем

Не извлекаем backend action ID, внутренние task IDs, reward payload и результат выполнения. Это будет исследоваться отдельно до Task Parser/Execution.

## Стоп-критерий

Stage 7 можно считать завершённым после:

1. успешного unit-теста;
2. read-only проверки на реальной странице Promo;
3. read-only проверки на реальной странице Raffle;
4. подтверждения, что Analyzer не выполняет действия.

На текущем шаге реализация и тесты подготовлены; реальная CI-проверка ещё не выполнена.
