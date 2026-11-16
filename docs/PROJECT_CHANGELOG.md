# PROJECT_CHANGELOG — журнал восстановления контекста

## 2026-11-16

### CI / Stage 4
- Проверены GitHub Actions permissions: разрешены все actions/reusable workflows.
- Проверены Actions policies: ограничивающих policies нет.
- Проверены Workflow permissions: Read repository contents and packages.
- Проверены Runners: self-hosted runners не настроены; это нормально для `ubuntu-latest`.
- Проверен Actions billing usage: лимиты не выглядят исчерпанными.
- Ручной запуск workflow показал прямое сообщение GitHub: billing аккаунта заблокирован, поэтому Actions не могут выполняться.
- Вывод: не менять код Stage 4 из-за этой ошибки; сначала устранить billing lock.
- PR #29 содержит только диагностический `workflow_dispatch`; не мерджить до проверки после разблокировки.

### Контекст проекта
- Stage 1 Givee research: публичная механика и значительная часть client-side verification исследованы; backend action IDs/payload/reward flow остаются UNKNOWN.
- Stage 2 GiveawayCompanion: исследован, MIT, только reference.
- Stage 3 stack: Python 3.13 + Playwright + httpx + sqlite3 + pytest + GitHub Actions + CAPTCHA provider interface/2Captcha adapter + isolated account contexts.
- Stage 4 code skeleton: готов, но CI stop criterion не выполнен.

## Правило
Каждый существенный следующий результат записывается сюда с датой, изменёнными файлами/PR и причиной. PROJECT_STATUS отражает текущее состояние, PROJECT_MEMORY — долговременный контекст, roadmap — план.
