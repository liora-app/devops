# liora-app / devops — правила для AI-асистентів

Цей файл завантажується в Claude / Cursor / Copilot у цьому репо. Прочитай до того, як щось пропонувати.

`devops` — центральний репо організації `liora-app` (ADR-003): деплой, спільний CI
(reusable workflows), ADR і runbooks для **всіх** репо (`server`, `web-client`, `mobile-client`, `desktop-client`, `tests`).
Зміна в `reusable-*.yml` одразу діє в усіх репо (`uses: …@main`) — тільки через PR із зеленим CI.

## Продукт

**Liora** — AI-аватар психолога. Опис продукту, користувачі й межі — TBD (зафіксувати в ADR разом зі стеком).

## Стек

**Ще не обраний.** Не вводь мову, фреймворк чи залежність без ADR у `docs/adr/`
(наступний номер — у `docs/adr/README.md`). Коли стек обрано — онови цю секцію таблицею
«шар → вибір» і додай відповідні екосистеми в `.github/dependabot.yml`.

## Структура

- `.github/workflows/reusable-*.yml` — спільний CI організації; `deploy.yml` — деплой (ADR-004).
- `.github/` — також шаблони issue/PR, dependabot, CODEOWNERS (копії є в кожному репо).
- `deploy/deploy.sh` — виконується на сервері.
- `docs/adr/` — архітектурні рішення (`ADR-NNN-slug.md`, шаблон у `docs/adr/README.md`).
- `docs/research/` — дослідження з джерелами; `docs/runbooks/` — інструкції «що робити, коли X».

## Git

- Гілки: `<type>/<issue>-<slug>` (`feat/12-chat-history`). Комітів у `main` напряму немає.
- Коміти й назви PR — Conventional Commits `type(scope): subject`, англійською.
- PR за шаблоном: Summary / Why / How to verify. Merge — squash.
- Деталі — `CONTRIBUTING.md`.

## Деплой

- `server`/`web-client` merge у `main` → `repository_dispatch` `{service, sha}` → `deploy.yml` → SSH на EC2 →
  `deploy/deploy.sh <service>` (`docker compose up -d --build` на хості). Рішення — ADR-004,
  налаштування — `docs/runbooks/deploy.md`.
- Вмикається repo-variable `DEPLOY_ENABLED=true` (зараз у `devops` і `server`; `web-client` до хоста
  не підключено); відкат — `gh workflow run deploy.yml -f service=<s> -f sha=<sha>`, а якщо
  він перетинає міграцію БД — спершу downgrade за `docs/runbooks/deploy.md` (розділ Rollback).
  Org-level secrets на Free недоступні private-репо.
- `.env` прода живе тільки на хості. Нова змінна → `.env.example` + runbook.
- `compose.yaml`: порти сервісів публікуй лише як `127.0.0.1:<port>:<port>`; назовні — тільки reverse
  proxy на 80/443. Docker обходить файрвол хоста, ufw там немає, єдиний бар'єр — Security Group.
- Сторонні actions у workflow — тільки за commit SHA з коментарем версії (`@<sha> # vX.Y.Z`);
  Dependabot оновлює піни.
- Хвилини Actions обмежені (Free, private): не додавай jobs і тригерів без потреби, образи
  в Actions не збирай.

## Definition of Done

1. CI зелений (`checks / pre-commit + gitleaks`, `PR title`).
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
