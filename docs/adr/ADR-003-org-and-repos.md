# ADR-003: Організація `liora-app` з окремими репо

## Status

Accepted — 2026-10-05. Замінює [ADR-001](ADR-001-repo-organization.md) у частині «один репозиторій»;
решта ADR-001 (git-процес, захист `main` хуками, бюджет хвилин) чинна.

## Context

Продукт — **Liora**, AI-аватар психолога. Організація — `liora-app` (імʼя `ai-psychology` на GitHub
зайняте; `liora` — теж).

Проєкт організовуємо так само, як Mapiqo: GitHub-організація, в якій кожна частина живе в
окремому репо. Обмеження GitHub Free для організацій (docs.github.com):

- private-репо не отримують branch protection, rulesets і code owners;
- org-level secrets і variables **недоступні private-репо** («Organization-level secrets and
  variables are not accessible by private repositories for GitHub Free»);
- репо `.github` зі спільними шаблонами має бути **public**;
- reusable workflows з private-репо можна відкрити для інших репо організації;
- організація має власні 2 000 хв Actions на місяць;
- gitleaks-action вимагає ліцензійний ключ для репо організації.

## Decision

| Репо | Що там |
|---|---|
| `devops` | Цей репо: compose і деплой на EC2, **спільні reusable workflows**, ADR для всієї організації, runbooks, CONTRIBUTING |
| `server` | Backend |
| `web-client` | Web frontend: лендінг на `/` ([ADR-006](ADR-006-web-landing.md)) і веб-чат з AI на `/chat/` ([ADR-007](ADR-007-web-chat-in-web-client.md)) — уточнено 2026-10-07 |
| `mobile-client` | Мобільний застосунок (Google Play / App Store), Expo; UI-стек ще відкритий. Веб із цього коду не збираємо ([ADR-007](ADR-007-web-chat-in-web-client.md)) — уточнено 2026-10-07 |
| `desktop-client` | Десктопний застосунок (Windows / macOS / Linux) — додано 2026-10-05 |
| `tests` | E2E-, performance- і API-тести (Postman), тест-документація |

- **Поправка 2026-10-07 ([ADR-007](ADR-007-web-chat-in-web-client.md)).** План рішення 2026-10-05 —
  один app-репо з Expo for web замість пари `web-client` + `mobile-client` — не прийнято. Пара
  лишається: веб (лендінг і чат) — у `web-client`, мобілка — у `mobile-client`.
- Усі репо private. Процес однаковий (ADR-001): гілки `<type>/<issue>-<slug>`, Conventional
  Commits, squash-merge, pre-commit.
- **CI в одному місці:** `devops/.github/workflows/reusable-checks.yml` і `reusable-pr-title.yml`.
  Кожен репо викликає їх через `uses: liora-app/devops/...@main`. Access level
  репо `devops` — `organization`.
- **gitleaks** у CI запускається як бінарник з пінованим sha256 замість gitleaks-action,
  тому ліцензія не потрібна.
- **Шаблони issue і PR, CODEOWNERS та dependabot копіюються в кожен репо**, а не в public `.github`,
  щоб жоден репо організації не був публічним.
- **Секрети й змінні — на рівні репо** (org-level на Free недоступні).
- **Одна дошка** GitHub Projects на рівні організації, до неї привʼязані всі 5 репо.
- **ADR для всієї організації** живуть у `devops/docs/adr`. Рішення, що стосуються лише
  одного репо, можуть лежати в його `docs/adr`.
- **Мобільні збірки** робимо не на GitHub macOS-раннерах (вони рахуються з множником ×10 від
  хвилин Linux), а через EAS Build або Fastlane на зовнішніх білдерах. Рішення — окремим ADR разом зі стеком.
- **Десктопні збірки** (інсталятори Windows / macOS / Linux) так само не ганяємо на GitHub
  Windows/macOS-раннерах без окремого рішення: тариф $0.010 і $0.062 за хвилину проти $0.006 у Linux.
  Підпис коду й нотаризація — секрети поза репо; канал розповсюдження — ADR разом зі стеком.

## Consequences

- (+) 1-в-1 зі структурою Mapiqo: окремі історії, issues і права на кожну частину.
- (+) Логіка CI змінюється в одному файлі для всіх репо.
- (−) Зміна «API + UI» — це два PR у двох репо. Привʼязуємо їх до одного issue на дошці.
- (−) Шаблони дубльовані в 5 репо: змінюємо скриптом або вручну в усіх.
- (−) Секрети деплою дублюються: `DEVOPS_DISPATCH_TOKEN` у `server` і `web-client`.
- (−) `@main` у `uses:` без пінування: зміна в `devops` одразу впливає на всі репо. Тому міняємо
  тільки через PR із зеленим CI самого `devops`.

## Alternatives considered

- **Одне репо з теками** (ADR-001) — rejected: користувач обрав структуру Mapiqo.
- **Public `.github` для спільних шаблонів** — rejected: це був би єдиний публічний репо.
- **Репо під особистим акаунтом** (`s1ronw/liora-server` …) — rejected: не 1-в-1 з
  Mapiqo, а хвилини Actions ділились би з іншими приватними репо.
