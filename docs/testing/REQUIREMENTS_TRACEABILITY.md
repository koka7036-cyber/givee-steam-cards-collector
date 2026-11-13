# Матрица связи требований и проверок

**Статус:** базовая матрица. Ссылки на код и результаты тестов добавляются по мере реализации.

| ID | Требование | Документ | Проверка | Состояние |
|---|---|---|---|---|
| GSC-001 | Обнаружение Promo/Raffle | PRODUCT_SPEC, раздел 3 | Интеграционный тест обнаружения | Требует реализации |
| GSC-002 | Соответствие AppID игре | PRODUCT_SPEC, раздел 4 | Тест определения AppID | Требует исследования |
| GSC-003 | Карточки YES/NO/UNKNOWN | PRODUCT_SPEC, раздел 4 | Тест проверки карточек | Требует исследования |
| GSC-004 | Настраиваемые фильтры | PRODUCT_SPEC, раздел 5 | Модульные тесты фильтров | Требует реализации |
| GSC-005 | Динамический анализ заданий | PRODUCT_SPEC, раздел 6 | Набор тестовых заданий | Требует исследования |
| GSC-006 | Остановка при неизвестном обязательном задании | PRODUCT_SPEC, раздел 7 | Тест механизма выполнения | Требует реализации |
| GSC-007 | Проверка до SUCCESS | PRODUCT_SPEC, разделы 8–10 | Интеграционный тест Givee | Требует исследования |
| GSC-008 | Раздельное получение Promo/Raffle | PRODUCT_SPEC, раздел 11 | Интеграционные тесты наград | Требует исследования |
| GSC-009 | Подготовка Givee-аккаунта | PRODUCT_SPEC, раздел 12 | Сквозной тест подготовки | Требует реализации |
| GSC-010 | Настройка «Показывать» | PRODUCT_SPEC, раздел 12 | Повторное чтение настройки | Требует исследования |
| GSC-011 | Изоляция аккаунтов | PRODUCT_SPEC, раздел 14 | Межаккаунтные тесты | Требует реализации |
| VAULT-001 | Мастер-пароль без recovery key | MAFILE_VAULT_SPEC, раздел 7 | Криптографические тесты | Требует реализации |
| VAULT-002 | Отдельные зашифрованные объекты | MAFILE_VAULT_SPEC, разделы 6 и 8 | Тесты хранения и шифрования | Требует реализации |
| VAULT-003 | Guard и сохранённые сессии | MAFILE_VAULT_SPEC, раздел 3 | Тестовый MaFile | Структура неизвестна |
| VAULT-004 | Служебный ключ DPAPI | MAFILE_VAULT_SPEC, раздел 10 | Интеграционный тест Windows | Требует прототипа |
| VAULT-005 | Смена мастер-пароля | MAFILE_VAULT_SPEC, раздел 9 | Тесты отказов и прерывания | Не доказано |
| VAULT-006 | 30-дневный retention | MAFILE_VAULT_SPEC, раздел 13 | Тест удаления и восстановления | Не доказано |
| VAULT-007 | Ежедневные снимки | MAFILE_VAULT_SPEC, раздел 14 | Тесты резервирования | Требует реализации |
| VAULT-008 | Ежемесячное восстановление | MAFILE_VAULT_SPEC, раздел 15 | Интеграционный тест восстановления | Требует реализации |
| GIT-001 | Работа только через GitHub | ADR-0005 | Проверка процесса PR | Принято |
| GIT-002 | Отсутствие секретов в репозитории | SECURITY.md | Проверка PR и secret scanning | Обязательное |

Правило: не помечать требование как VERIFIED или COMPLETE без ссылки на проверяемый результат теста или подтверждение.

| GSC-012 | Учёт конфиденциального разрешения личной автоматизации | PRODUCT_SPEC, раздел 24; SOURCE_EVIDENCE_AND_TERMS, раздел 5 | Сверка со словами владельца без публикации переписки | USER_REPORTED_CONFIDENTIAL |
| GSC-013 | Поддержка внешнего CAPTCHA-поставщика и SMS/телефонных сценариев | PRODUCT_SPEC, разделы 2.1 и 9 | Проверка адаптеров и согласованного потока | Запланировано; детали интеграции требуют реализации |
| GSC-014 | Повторяющиеся задания одного типа с разными целями | GIVEE_RESEARCH, раздел 10.2 | Fixtures Raffle #1513 и тест Task Parser | OBSERVED; требует реализации |
| GSC-015 | Отложенная проверка Steam Level/Wishlist/Playtime | GIVEE_RESEARCH, раздел 10.3 | Интеграционные тесты ожидания и повторного чтения | DOCUMENTED; требуется реализация |


| GSC-016 | Сохранение повторяющихся строк заданий как отдельных экземпляров | GIVEE_RESEARCH, разделы 10.6–10.9 | Тестовые fixtures Promo #1508/#1491 и Raffle #1510/#1513 | OBSERVED; требует реализации |
| GSC-017 | Раздельные Promo/Raffle reward flow | GIVEE_RESEARCH, раздел 10.9 | Интеграционные тесты мгновенной награды и регистрации в Raffle | OBSERVED; требует реализации |
| GSC-018 | Ожидание и повторная проверка Givee | GIVEE_RESEARCH, раздел 10.10 | Тест pending, timeout, повторного чтения и проверки результата | Клиентское поведение OBSERVED; backend UNKNOWN |
| GSC-019 | Steam Cards YES/NO/UNKNOWN с источником доказательства | GIVEE_RESEARCH, разделы 10.6–10.9 и 10.18 | Fixtures восьми AppID; Steam Store categories id=29 + SteamDB cross-check | YES: 2792610, 2629330, 467090, 5495900; NO: 1818810, 4097890, 3522760, 5327880; UNKNOWN при недостоверном ответе |
| REF-001 | GiveawayCompanion как референс без обязательной runtime-зависимости | GIVEAWAY_COMPANION_REVIEW, раздел 8 | Проверка состава проекта и лицензионных уведомлений | Решение документировано; код не заимствован |

| GSC-020 | Парсер расширенного набора типов заданий (без Discord) | GIVEE_RESEARCH, разделы 10.15 и 10.21 | Fixtures: timed F2P/demo, Wishlist, Follow game, curator, Steam groups | OBSERVED; Discord исключён из области Collector |
| GSC-021 | Отделение метаданных игры от task instances | GIVEE_RESEARCH, раздел 10.15 | Тесты Steam Cards/Achievements/Reviews/Library counter как независимых полей | OBSERVED; требует реализации |

| GSC-022 | Разделение CAPTCHA по назначению: reCAPTCHA v3 для входа/регистрации и hCaptcha для финальной отправки события | GIVEE_RESEARCH, разделы 10.10.1 и 10.16 | Fixtures main.js auth/register AJAX + event-form h-captcha для Promo/Raffle | OBSERVED на уровне клиентского HTML/JS; серверная проверка UNKNOWN |

| GSC-023 | Раздельная обработка одиночной и групповой проверки задач | GIVEE_RESEARCH, разделы 10.10.1 и 10.17 | Fixtures одиночного action и groupCheck: action.wait, POST timeout 30s, pending polling, лимит 300s и groupCount × 50, критическая ошибка | Клиентская логика OBSERVED; серверная семантика UNKNOWN |

| GSC-024 | Steam Cards checker по Steam Store AppDetails | GIVEE_RESEARCH, раздел 10.18 | Тест success/category id=29, mismatch AppID/name, missing categories, timeout, rate limit и fallback | Источник исследован; checker не реализован |


| GSC-025 | Сопоставление task instances с конкретными Steam targets Promo #1508 | GIVEE_RESEARCH, раздел 10.21 | Fixtures: Raid of Lust 4596170 (F2P), Island Sort Demo 5426450, Cowgirl Milk Cafe 4529690 (Wishlist + Follow), NebulArena 3634320, Island Sort 5329820, curator 46580216, group gamescrapper | Targets получены от владельца; AppDetails проверен; обработчики не реализованы |
| GSC-026 | Полное исключение Discord из Collector | PRODUCT_SPEC, раздел 3.1; GIVEE_RESEARCH, разделы 10.20–10.21 | Проверка отсутствия Discord OAuth, linking, server membership и Discord task handlers | Решение владельца; не реализовывать |


| GSC-027 | Разделение task verification и финального получения награды/регистрации | PRODUCT_SPEC, разделы 10–11; GIVEE_RESEARCH, раздел 10.10.1 | Проверка, что `data-result` собирается в hidden field `actions`, а финальный event-form использует POST и hCaptcha; Promo CTA Get cdkey, Raffle CTA Register entry | Client-side flow OBSERVED для четырёх событий; backend response и reward delivery UNKNOWN |

| GSC-028 | Разделение Steam state reader, Steam action и Givee task confirmation | GIVEAWAY_COMPANION_REVIEW, раздел 10; GIVEE_RESEARCH, раздел 10.23 | Fixtures: `rgWishlist`, `rgFollowedApps`, `rgOwnedApps`, Group joined/approval states, distinct operation response checks | Наблюдения стороннего source code; Collector handlers не реализованы, endpoints не считаются стабильным API |

| GSC-029 | Исследовательская матрица типов заданий, targets и внешних свидетельств | TASK_CAPABILITY_MATRIX, разделы 1–6; GIVEE_RESEARCH, разделы 10.15, 10.21, 10.23 | Fixtures Promo #1508: Email, Steam Level, F2P/Demo Playtime, три Wishlist, Follow Game, Follow Curator, Steam Group; проверка раздельных Task instances и статуса NOT_IMPLEMENTED | Исследование документировано; task handlers и тесты Collector не реализованы |


| GSC-030 | Единая модель Task Instance и раздельные event reward/task targets | TASK_DATA_MODEL, разделы 2–7; PRODUCT_SPEC, раздел 6 | Fixture validation восьми Promo/Raffle: количества строк, повторения, Action ID vs AppID, неизвестные targets, requiredness UNKNOWN, event metadata отдельно от tasks | Модель описана и вручную сверена; автоматический Parser и unit tests ещё не реализованы |

| GSC-031 | Отделение event-level reward instructions от task rows | TASK_DATA_MODEL, разделы 2 и 2.1; GIVEE_RESEARCH, раздел 10.25 | Fixture страницы The Descendant #1: Install game guide не создаёт Task Instance и не переводит reward state в CLAIMED | Публичный HTML исследован; фактическая Steam activation не проверялась |

| GSC-032 | Разделение event ended, winner selection и reward delivery | TASK_DATA_MODEL, разделы 2 и 2.2; GIVEE_RESEARCH, раздел 10.26 | Fixture завершённой Raffle #920: event_status=ENDED не переводит winner/reward delivery в подтверждённое состояние | Публичный HTML подтверждает только окончание события; победители и доставка ключа UNKNOWN |
