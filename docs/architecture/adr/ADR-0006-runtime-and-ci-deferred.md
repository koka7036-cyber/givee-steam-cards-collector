# ADR-0006: Runtime and CI Deferred

Статус: отложено.

Известно историческое Windows/Python 3.15.1 окружение, но browser stack, HTTP client, DB driver и test setup не выбраны. Совместимость зависимостей не подтверждена.

Не добавлять application code, lockfiles или CI до завершения Givee research и утверждения reproducible runtime. После выбора стека добавить GitHub Actions с pinned dependencies и подходящими Windows/Linux runners.