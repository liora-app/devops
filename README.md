# devops — liora-app

> **Liora** — AI-аватар психолога. Опис продукту — TBD (в ADR разом зі стеком).

Це центральний репо організації [`liora-app`](https://github.com/liora-app): тут
лежать деплой, спільний CI і рішення для всіх репо ([ADR-003](docs/adr/ADR-003-org-and-repos.md)).

## Репо організації

| Репо | Що там |
|---|---|
| **devops** (цей) | Compose і деплой на AWS EC2, reusable workflows, ADR, runbooks, CONTRIBUTING |
| [server](https://github.com/liora-app/server) | Backend |
| [web-client](https://github.com/liora-app/web-client) | Web frontend |
| [mobile-client](https://github.com/liora-app/mobile-client) | Мобільний застосунок (Google Play / App Store) |
| [desktop-client](https://github.com/liora-app/desktop-client) | Десктопний застосунок (Windows / macOS / Linux) |
| [tests](https://github.com/liora-app/tests) | E2E-, performance- і API-тести, тест-документація |

Задачі всіх репо ведуться на одній дошці організації — **GitHub Projects «Liora»**.

## Статус

Стек не обраний, тому коду ще немає. Процес, CI й автодеплой уже налаштовані.
Деплой чекає на сервер — [docs/runbooks/deploy.md](docs/runbooks/deploy.md).

## Структура

```
.
├── .github/
│   ├── ISSUE_TEMPLATE/              # форми: bug / feature / task → дошка організації
│   ├── workflows/
│   │   ├── reusable-checks.yml      # спільний CI: pre-commit + gitleaks (викликають усі репо)
│   │   ├── reusable-pr-title.yml    # спільна перевірка назви PR (Conventional Commits)
│   │   ├── ci.yml / pr-title.yml    # те саме для самого devops
│   │   └── deploy.yml               # dispatch від server/web-client → SSH на EC2 (спить до DEPLOY_ENABLED)
│   ├── CODEOWNERS
│   ├── dependabot.yml               # оновлення GitHub Actions раз на місяць
│   └── pull_request_template.md
├── deploy/
│   └── deploy.sh                    # виконується на сервері: docker compose up -d --build <service>
├── docs/
│   ├── adr/                         # Architecture Decision Records для всієї організації
│   ├── research/
│   └── runbooks/                    # deploy.md — налаштування EC2, секрети, відкат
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
