# Security Policy

Проект может обрабатывать чувствительные Givee/Steam account data, MaFile, session tokens, CAPTCHA credentials и локальный Vault.

## Не публиковать
Пароли, API keys, shared_secret, Guard codes, access_token, refresh_token, cookies, MaFile exports, browser profiles, DPAPI material, неочищенные логи и приватные URL с секретными параметрами.

Private repository не является secrets vault.

## Сообщение об уязвимости
Использовать GitHub Private Vulnerability Reporting, если он включён. Иначе сообщить владельцу приватным способом. Не публиковать уязвимые детали вместе с секретами.

## Реакция
Проверить проблему, оценить влияние, не раскрывать секреты, подготовить узкое исправление, добавить regression test и описать результат без чувствительных данных.

## Ограничения
DPAPI CurrentUser не защищает от malware в той же Windows user context. Backup на разделе того же физического SSD не защищает от физического отказа накопителя.