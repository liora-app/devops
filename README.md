# ai-psychology

> AI-психологія. Опис продукту — TBD: зафіксувати в `docs/adr/` разом із вибором стеку.

## Статус

Каркас репозиторію: процес, CI, автодеплой і документація вже налаштовані, стек ще не обраний.
Стек обирається наступним ADR у `docs/adr/`, до цього коду в репо немає.
Автодеплой на AWS EC2 чекає на сервер — [docs/runbooks/deploy.md](docs/runbooks/deploy.md).

## Структура

```
.
├── .github/
│   ├── ISSUE_TEMPLATE/        # форми: bug / feature / task
│   ├── workflows/
│   │   ├── ci.yml             # на PR: pre-commit на всіх файлах + gitleaks по всій історії
│   │   ├── deploy.yml         # merge у main → SSH на EC2 → deploy/deploy.sh (спить до DEPLOY_ENABLED)
│   │   └── pr-title.yml       # назва PR — Conventional Commits
│   ├── CODEOWNERS
│   ├── dependabot.yml         # оновлення GitHub Actions раз на місяць
│   └── pull_request_template.md
├── deploy/
│   └── deploy.sh              # виконується на сервері: docker compose up -d --build + health check
├── docs/
│   ├── adr/                   # Architecture Decision Records
│   ├── research/              # дослідження, порівняння, нотатки з джерелами
│   └── runbooks/              # як діяти в конкретній ситуації
├── .editorconfig
├── .gitattributes             # LF у репо, також на Windows
├── .gitleaks.toml
├── .pre-commit-config.yaml
├── CLAUDE.md                  # правила для AI-асистентів у цьому репо
└── CONTRIBUTING.md            # гілки, коміти, PR, дошка
```

## Швидкий старт

```bash
git clone https://github.com/s1ronw/ai-psychology.git
cd ai-psychology
pre-commit install            # pre-commit + commit-msg хуки
pre-commit run --all-files    # перевірка, що все зелене
```

Потрібно: `git`, `pre-commit` (`uv tool install pre-commit` або `pipx install pre-commit`).

## Як ми працюємо

- Задачі — **Issues** + дошка **GitHub Projects** «ai-psychology».
- Кожна зміна — гілка `type/<issue>-slug` → PR → squash-merge у `main`.
- Деталі — [CONTRIBUTING.md](CONTRIBUTING.md). Архітектурні рішення — [docs/adr](docs/adr/README.md).
