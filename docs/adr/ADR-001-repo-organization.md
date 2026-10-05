# ADR-001: Організація репозиторію

## Status

Superseded by ADR-003 (частина «один репозиторій») — 2026-10-05. Git-процес, захист `main`
хуками і бюджет хвилин — чинні.

## Context

Новий проєкт, стек ще не обраний. Процес має бути як у Mapiqo та в робочих репо
(Conventional Commits, гілки за типом, PR із Summary/Why, ADR, runbooks, gitleaks,
pre-commit, dependabot), але з урахуванням обмежень репо: **private, персональний
акаунт, GitHub Free**.

Що free-план не дає private-репо (docs.github.com, «GitHub's plans» → GitHub Pro):
protected branches, rulesets, required reviewers, code owners, auto-linked references.
Code scanning (CodeQL) і secret scanning для private-репо потребують платних GitHub
Code Security / Secret Protection. Draft PR недоступні.

## Decision

- **Один репозиторій** `s1ronw/ai-psychology`, private. Коли зʼявиться стек — частини
  (наприклад `server/`, `web-client/`) живуть у ньому ж окремими теками, а не окремими репо.
- **Git-процес**: гілки `<type>/<issue>-<slug>`, Conventional Commits, PR за шаблоном,
  тільки squash-merge, автовидалення гілок після merge.
- **Захист `main` без branch protection**: локальний `no-commit-to-branch` (pre-commit),
  CI на кожному PR, мерджимо тільки зелені.
- **CI** (`.github/workflows/`): `pre-commit` на всіх файлах (ті самі хуки, що локально),
  `gitleaks` по всій історії (gitleaks-action — ліцензія для персонального акаунта не
  потрібна), `PR title` за Conventional Commits.
  **Бюджет хвилин**: Free дає private-репо 2 000 хв/міс, кожен job округлюється вгору до
  хвилини — тому один job на PR (на `push` у `main` — лише коли змінились хуки, щоб
  пересіяти кеш, видимий усім PR), кеш хук-середовищ, `PR title` без
  `synchronize` на `ubuntu-slim`, Dependabot раз на місяць одним згрупованим PR.
- **Секрети**: замість платного secret scanning — gitleaks локально (staged) і в CI (історія).
- **Залежності**: Dependabot alerts (безкоштовні для private) + version updates для GitHub
  Actions; нові екосистеми додаються разом зі стеком.
- **Задачі**: Issues з формами + дошка GitHub Projects «ai-psychology»
  (Backlog → Todo → In Progress → In Review → Done, поля Priority / Size / Sprint;
  спринт — 1 тиждень, з понеділка).
- **Документація**: `docs/adr`, `docs/research`, `docs/runbooks`; `CLAUDE.md` для AI-асистентів.

## Consequences

- (+) Той самий процес, що в Mapiqo й на роботі, без платного плану.
- (+) Локальні хуки й CI використовують одні й ті ж ревізії (`.pre-commit-config.yaml`).
- (−) Нічого не заважає серверно запушити в `main` в обхід хуків — захист тримається на
  дисципліні. Мітигація: локальний `no-commit-to-branch`; CI на `push` у `main` свідомо не
  ганяємо заради хвилин — `main` отримує тільки squash-merge зелених PR.
- (−) CODEOWNERS не створює автоматичних запитів на ревʼю, поки репо private на Free.

## Alternatives considered

- **GitHub-організація з окремими репо (як Mapiqo: server / web-client / devops / tests)** —
  rejected: стек не обраний, ділити нема чого; один репо дешевше підтримувати. Переглянути,
  коли зʼявиться окрема команда або деплой-інфраструктура.
- **Public-репо** (дає branch protection безкоштовно) — rejected: код і історія стали б
  публічними з першого дня.
- **CodeQL** — rejected на зараз: недоступний для private на Free.
- **Merge commits (як у Mapiqo)** — rejected: squash + перевірена назва PR дає лінійну
  історію Conventional Commits.
