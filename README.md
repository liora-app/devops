# devops — liora-app

> **Liora** — застосунок для саморефлексії з ШІ. [Сайт](https://liora-web-sigma.vercel.app/) · [Чат](https://liora-web-sigma.vercel.app/chat/)

Це центральний репо організації [`liora-app`](https://github.com/liora-app): тут
лежать деплой, спільний CI і рішення для всіх репо ([ADR-003](docs/adr/ADR-003-org-and-repos.md)).

## Репо організації

| Репо | Що там |
|---|---|
| **devops** (цей) | Деплой на Vercel, локальний Compose, reusable workflows, ADR, runbooks, CONTRIBUTING |
| [server](https://github.com/liora-app/server) | Backend |
| [web-client](https://github.com/liora-app/web-client) | Web frontend |
| [mobile-client](https://github.com/liora-app/mobile-client) | Мобільний застосунок (Google Play / App Store) |
| [desktop-client](https://github.com/liora-app/desktop-client) | Десктопний застосунок (Windows / macOS / Linux) |
| [tests](https://github.com/liora-app/tests) | E2E-, performance- і API-тести, тест-документація |

Задачі всіх репо ведуться на одній дошці організації — **GitHub Projects «Liora»**.

## Статус

Зміни коду в `main` репозиторіїв `web-client` та `server` запускають [Deploy](https://github.com/liora-app/devops/actions/workflows/deploy.yml). Один реліз містить обидві частини. [Перевірка та відкат](docs/runbooks/deploy.md) · [ADR-017](docs/adr/ADR-017-vercel-production.md).

## Структура

```
.
├── .github/
│   ├── ISSUE_TEMPLATE/              # форми: bug / feature / task → дошка організації
│   ├── workflows/
│   │   ├── reusable-checks.yml      # спільний CI: pre-commit + gitleaks (викликають усі репо)
│   │   ├── reusable-pr-title.yml    # спільна перевірка назви PR (Conventional Commits)
│   │   ├── ci.yml / pr-title.yml    # те саме для самого devops
│   │   └── deploy.yml               # спільний реліз на Vercel
│   ├── CODEOWNERS
│   ├── dependabot.yml               # оновлення GitHub Actions раз на місяць
│   └── pull_request_template.md
├── deploy/
│   ├── vercel.json                  # маршрути й заголовки
│   ├── package.py                   # перевірка та складання файлів
│   └── smoke.py                     # перевірка робочого домену
├── docs/
│   ├── adr/                         # Architecture Decision Records для всієї організації
│   ├── research/
│   └── runbooks/                    # deploy.md — налаштування, перевірка та відкат
├── .pre-commit-config.yaml
├── CLAUDE.md
└── CONTRIBUTING.md                  # процес для всіх репо організації
```

## Швидкий старт (усі репо поруч, як `mapiqo/`)

```bash
mkdir liora && cd liora
for r in devops server web-client mobile-client desktop-client tests; do
  gh repo clone liora-app/$r
  (cd $r && pre-commit install)
done
```

Потрібно: `git`, `gh`, `pre-commit` (`uv tool install pre-commit`).
