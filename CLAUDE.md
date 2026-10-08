# liora-app / devops — правила для AI-асистентів

Цей файл завантажується в Claude / Cursor / Copilot у цьому репо. Прочитай до того, як щось пропонувати.

`devops` — центральний репо організації `liora-app` (ADR-003): деплой, спільний CI
(reusable workflows), ADR і runbooks для **всіх** репо (`server`, `web-client`, `mobile-client`, `desktop-client`, `tests`).
Зміна в `reusable-*.yml` одразу діє в усіх репо (`uses: …@main`) — тільки через PR із зеленим CI.

## Продукт

**Liora** — застосунок для структурованої саморефлексії з AI-співрозмовником: сесія-розмова,
3–5 тез, щоденник, огляд за тиждень. Не терапія і не медична допомога (research 2026-10-05).
Вхід відкритий для всіх із підтвердженою Google адресою (ADR-008, рішення 2026-10-08).
Для тестів використовуємо лише синтетичні діалоги.

## Стек

| Шар | Вибір | Рішення |
|---|---|---|
| Бекенд (`server`) | Python 3.13, FastAPI, SQLAlchemy async + Alembic, uv | ADR-005 |
| БД | Postgres 18 у compose, ролі `liora_migrator` / `liora_app` | ADR-005 |
| LLM | Ollama Cloud через OpenAI-сумісний клієнт, провайдер — у env | ADR-005, рішення 2026-10-05 |
| Вхід | Google OAuth code flow з підтвердженою поштою; непрозорі токени сесій | ADR-005, ADR-008 |
| Проксі / TLS | Caddy 2 (`/api/*` → `server`) | ADR-005 |
| Лендінг (`web-client`, `/`) | Vite + TypeScript + three.js, статичний `dist/`; сторінка `/` без звернень до API і форм, сама cookies не ставить і не читає (після входу браузер шле на `/` httpOnly-cookie сесії, `Path=/`) | ADR-006, ADR-007 |
| Веб-чат (`web-client`, `/chat/`) | Друга сторінка тієї ж збірки Vite; логіка API/SSE/стану — `src/chat/core` без фреймворку; лише same-origin `/api/v1` через `fetch`; CSP спільна з `/`, `no-store` лише на `/chat/` | ADR-007 (2026-10-07) |
| Мобілка (`mobile-client`) | Expo (React Native); UI-стек ще відкритий | research 2026-10-05, ADR-007; стек — окремим ADR (ADR-003) |
| Деплой | EC2 + SSH + `docker compose` на хості | ADR-004 |

Нова мова, фреймворк чи інфраструктурна залежність — через ADR у `docs/adr/`
(наступний номер — у `docs/adr/README.md`). Python-залежності `server` — через `uv add` з
перевіркою версії в PyPI.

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
- Вмикається repo-variable `DEPLOY_ENABLED=true` (у `devops`, `server` і `web-client`; лендінг
  `web-client` — статичний контейнер на `/`, ADR-006); відкат — `gh workflow run deploy.yml -f service=<s> -f sha=<sha>`, а якщо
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
