# ai-psychology — правила для AI-асистентів

Цей файл завантажується в Claude / Cursor / Copilot у цьому репо. Прочитай до того, як щось пропонувати.

## Продукт

AI-психологія. Опис продукту, користувачі й межі — TBD (зафіксувати в ADR разом зі стеком).

## Стек

**Ще не обраний.** Не вводь мову, фреймворк чи залежність без ADR у `docs/adr/`
(наступний номер — у `docs/adr/README.md`). Коли стек обрано — онови цю секцію таблицею
«шар → вибір» і додай відповідні екосистеми в `.github/dependabot.yml`.

## Структура

- `.github/` — CI, шаблони issue/PR, dependabot, CODEOWNERS.
- `docs/adr/` — архітектурні рішення (`ADR-NNN-slug.md`, шаблон у `docs/adr/README.md`).
- `docs/research/` — дослідження з джерелами; `docs/runbooks/` — інструкції «що робити, коли X».

## Git

- Гілки: `<type>/<issue>-<slug>` (`feat/12-chat-history`). Комітів у `main` напряму немає.
- Коміти й назви PR — Conventional Commits `type(scope): subject`, англійською.
- PR за шаблоном: Summary / Why / How to verify. Merge — squash.
- Деталі — `CONTRIBUTING.md`.

## Деплой

- Merge у `main` → `.github/workflows/deploy.yml` → SSH на EC2 → `deploy/deploy.sh`
  (`docker compose up -d --build` на хості). Рішення — ADR-002, налаштування — `docs/runbooks/deploy.md`.
- Вмикається змінною `DEPLOY_ENABLED=true`; відкат — `gh workflow run deploy.yml -f ref=<sha>`.
- `.env` прода живе тільки на хості. Нова змінна → `.env.example` + runbook.
- Хвилини Actions обмежені (Free, private): не додавай jobs і тригерів без потреби, образи
  в Actions не збирай.

## Definition of Done

1. CI зелений (`pre-commit`, `gitleaks`, `PR title`).
2. Секція «How to verify» в PR містить реальні команди й результат.
3. Нові змінні оточення — у `.env.example`.
4. Рішення, що змінює архітектуру чи домовленості, — новий ADR у тому ж PR.
5. Немає `TODO`/`FIXME` без посилання на issue.

## Безпека й дані

- Продукт працює з чутливими розмовами користувачів: жодних реальних діалогів, імен чи
  контактів у репо, фікстурах, логах і промптах — тільки синтетичні дані.
- Секрети — тільки в `.env`; ніколи в коді, комітах, issue чи PR.
- Не логувати вміст користувацьких повідомлень на рівні DEBUG і нижче без маскування.

## Коли не впевнений

- Перевір `docs/adr/` — там причини рішень.
- Рішення не знайдено — запропонуй ADR, а не код.
