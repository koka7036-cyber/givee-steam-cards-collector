# ADR-0002: Account Isolation

Статус: принято.

Каждый Givee/Steam account имеет отдельные identifiers, link state, cookies, browser profile, session state, Vault object reference, settings, history, results and operation locks.

Один SteamID64 не выполняет конфликтующие auth operations параллельно. Разные Steam accounts могут обрабатываться параллельно в пределах configurable limit.

Последствия: ниже риск смешения cookies, sessions, rewards и histories. Нужны межаккаунтные isolation tests.

Точная browser/profile strategy определяется после исследования Givee и runtime.