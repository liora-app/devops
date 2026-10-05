# Architecture Decision Records (ADRs)

Короткі записи архітектурних рішень і їхнього обґрунтування.
Нове рішення — новий файл із наступним номером: `ADR-NNN-short-slug.md`.
Застаріле ADR не видаляємо: лишається в індексі зі статусом `Superseded by ADR-NNN`.

| # | Title | Status |
|---|---|---|
| 001 | [Організація репозиторію](ADR-001-repo-organization.md) | Accepted |
| 002 | [Автодеплой на AWS EC2: збірка на хості, SSH](ADR-002-auto-deploy-ec2.md) | Accepted |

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
