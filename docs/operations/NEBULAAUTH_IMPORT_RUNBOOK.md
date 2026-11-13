# NebulaAuth MaFile Import Runbook

## Before export
1. Открыть NebulaAuth 2.0.0.
2. Разблокировать его собственным мастер-паролем.
3. Проверить выбранный account и Steam ID.
4. Экспортировать стандартный .maFile JSON или ZIP.
5. Включать только нужные поля.
6. Не экспортировать лишние identity/revocation fields без необходимости.

## Warning
Стандартный export может быть plaintext, даже если внутреннее хранилище NebulaAuth зашифровано. Не загружать export в GitHub, чат, email или public cloud.

## One-account test
Проверить schema, SteamID64, shared_secret type/presence, session data shape, duplicates, encryption, read-back и отсутствие plaintext в permanent storage. Не печатать secret или Guard code.

## Changes
Изменённый shared_secret/session tokens для существующего SteamID64 → NEEDS_REVIEW. Не перезаписывать молча.

## Bulk import
Только после полного цикла на одном account и успешных backup/restore tests. Количество определять по уникальным SteamID64.

Оригиналы NebulaAuth не удалять до независимой проверки Collector import и recovery.