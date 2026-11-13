# Architecture — Givee Steam Cards Collector

Статус: предварительная проектная архитектура. Не является доказанной реализацией.

## Слои
- Discovery: Givee discovery → event analyzer → AppID resolver → Steam Cards checker → filter engine.
- Processing: Task Parser → Capability Registry → Task Engine → handler → Givee verification → Reward Engine.
- Accounts: Account Manager → Givee/Steam identity → isolated browser/session state → Vault object reference.
- Persistence: SQLite operational state, audit и связи. Secrets — только в MaFile Vault.
- Security: secret provider, CAPTCHA adapter, Vault, DPAPI maintenance, safe logging.
- Operations: Backup Manager, Restore Manager, scheduler, monitoring, recovery.

## Диаграмма
~~~mermaid
flowchart TD
    U[User] --> A[Collector]
    A --> D[Discovery]
    D --> E[Event Analyzer]
    E --> S[Steam AppID Resolver]
    S --> C[Trading Cards Checker]
    C --> F[Filter Engine]
    F --> P[Task Parser]
    P --> R[Capability Registry]
    R --> T[Task Engine]
    T --> H[Task Handlers]
    H --> V[Givee Verification]
    V --> W[Reward Engine]
    A --> AC[Account Manager]
    AC --> M[MaFile Vault]
    M --> CR[Crypto Core]
    M --> ST[Vault Storage]
    ST --> BK[Backup and Restore]
    A --> DB[SQLite State]
    A --> LG[Safe Audit Logs]
~~~

## Принципы
Одно назначение на компонент. Discovery не выполняет задачи. Parser не выполняет действия. Task Engine не объявляет SUCCESS без внешней проверки. Reward Engine отделён от Task Engine. Vault отделён от SQLite. Неизвестное обязательное действие останавливает flow. Browser stack выбирается после исследования Givee. Не создавать пустые модули заранее.

## SQLite
Кандидат entities: accounts, events, event_accounts, tasks, task_attempts, rewards, verification_attempts, audit_log. Не хранить MaFile, tokens, cookies, master password или CAPTCHA key.

## Idempotency
event_id + account_id; event_id + account_id + task_id; event_id + account_id + reward_id. Неопределённый результат — read-before-retry.

## Runtime
Исторически сообщалось Windows/Python 3.15.1, Git, VS Code. Проверить заново перед зависимостями. Browser/HTTP/database/test stack не выбран. Не добавлять CI до воспроизводимого runtime. Windows DPAPI tests требуют Windows runner.

## Recovery
Перед external action сохранить намерение, проверить preconditions, выполнить, подтвердить внешний результат, сохранить outcome. После падения между action и persistence сначала проверить внешнее состояние.

## ADR
Существенные решения оформляются в docs/architecture/adr. Никакое проектное решение не считается реализацией до теста.