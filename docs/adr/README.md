# Architecture Decision Records (ADRs)

Короткі записи архітектурних рішень і їхнього обґрунтування — для **всієї організації**
`liora-app` (ADR-003). Рішення лише одного репо можуть жити в його `docs/adr`.
Нове рішення — новий файл із наступним номером: `ADR-NNN-short-slug.md`.
Застаріле ADR не видаляємо: лишається в індексі зі статусом `Superseded by ADR-NNN`.

| # | Title | Status |
|---|---|---|
| 001 | [Організація репозиторію](ADR-001-repo-organization.md) | Superseded by ADR-003 (частково) |
| 002 | [Автодеплой на AWS EC2: збірка на хості, SSH](ADR-002-auto-deploy-ec2.md) | Superseded by ADR-004 |
| 003 | [Організація `liora-app` з окремими репо](ADR-003-org-and-repos.md) | Accepted |
| 004 | [Деплой через `devops`: dispatch → SSH → збірка на хості](ADR-004-deploy-via-devops-dispatch.md) | Superseded by ADR-017 |
| 005 | [Бекенд: стек, модель сесії, вхід, LLM, дані, деплой](ADR-005-backend-stack.md) | Partially superseded by ADR-008 (доступ), ADR-017 (продакшен) |
| 006 | [Веб-лендінг: Vite + TypeScript + three.js у `web-client`](ADR-006-web-landing.md) | Proposed |
| 007 | [Веб-чат з AI: `/chat/` у `web-client`](ADR-007-web-chat-in-web-client.md) | Partially superseded by ADR-008 (доступ), ADR-017 (продакшен) |
| 008 | [Вхід через Google без allowlist](ADR-008-open-google-signup.md) | Accepted |
| 009 | [Артнапрям лендингу зі збереженням нейронної сцени](ADR-009-landing-art-direction.md) | Partially superseded by ADR-011 (сцена) |
| 010 | [Суцільна стрічка замість нейронної сцени](ADR-010-landing-ribbon.md) | Superseded by ADR-011 |
| 011 | [Світлове поле та контурний портрет у переході](ADR-011-contour-portrait-transition.md) | Accepted |
| 012 | [Теми, подача чату, щоденник і вправи](ADR-012-themes-chat-journal-tools.md) | Accepted — 2026-10-22 |
| 013 | [«Аврора»: небо, скло і перемикач персонажа](ADR-013-aurora-art-direction.md) | Proposed |
| 014 | [Власна CSP для просторового острова на `/island/`](ADR-014-island-csp.md) | Accepted |
| 015 | [Справжній чат у просторовому острові](ADR-015-island-real-chat.md) | Accepted |
| 016 | [«Аврора»: маскот Figma й вилучення острова](ADR-016-aurora-figma-mascot.md) | Accepted |
| 017 | [Спільний реліз вебклієнта та FastAPI на Vercel](ADR-017-vercel-production.md) | Accepted |
| 018 | [Опційні згоди і памʼять із тез](ADR-018-optional-consents-and-memory.md) | Proposed |

## Template

```markdown
# ADR-NNN: <Title>

## Status

<Proposed | Accepted | Rejected | Deprecated | Superseded by ADR-XXX> — YYYY-MM-DD

## Context

<Яку проблему вирішуємо? Які обмеження й сили діють?>

## Decision

<Що вирішили — конкретно.>

## Consequences

- (+) <що виграємо>
- (−) <що втрачаємо / ризики і як їх мітигуємо>

## Alternatives considered

- **<Варіант>** — rejected: <чому>.
```
