# ADR-004: Деплой через `devops`: dispatch → SSH → збірка на хості

## Status

Accepted — 2026-10-05. Замінює [ADR-002](ADR-002-auto-deploy-ec2.md): збірка на хості
і тригер по SSH лишаються, а відповідальність переїжджає в `devops` (ADR-003).

## Context

Після розділення на репо (ADR-003) код сервісів живе в `server` і `web-client`, а
compose і деплой — у `devops`, як у Mapiqo (`main-deploy` через `repository_dispatch`).
Сервер буде на AWS EC2 пізніше. GitHub Free рахує кожен job як мінімум хвилину,
org-level secrets на private-репо недоступні.

## Decision

- `server` / `web-client`: merge у `main` (крім docs) → `deploy-dispatch.yml` (1 job на
  `ubuntu-slim`) → `repository_dispatch` у `devops` з `{service, sha}`. Токен —
  fine-grained PAT `DEVOPS_DISPATCH_TOKEN`: лише репо `devops`, Contents: write. Це repo-секрет
  у кожному з двох репо.
- `devops/.github/workflows/deploy.yml`: 1 job на `ubuntu-slim` → SSH на хост →
  `cd <root>/<service> && git reset --hard <sha>` → `devops/deploy/deploy.sh <service>` →
  `docker compose up -d --build <service>`. Merge у сам `devops` перезбирає весь стек.
- На хості — три клони (`devops`, `server`, `web-client`) в `/opt/liora`, кожен зі
  своїм read-only deploy key. Compose у `devops` збирає `../server` і `../web-client`.
- Усе спить, доки `DEPLOY_ENABLED` (repo-variable в кожному з трьох репо) ≠ `true`.
- `concurrency: deploy` без cancel; відкат — `workflow_dispatch` (`service`, `sha`).

## Consequences

- (+) Один деплой-пайплайн і один набір SSH-секретів (тільки в `devops`).
- (+) Немає registry, а отже ні лімітів трафіку GHCR, ні IAM для ECR.
- (−) Деплой сервісу коштує ~2 хв (dispatch + deploy) замість ~1.
- (−) PAT треба ротувати (термін дії fine-grained PAT).
- (−) Збірка йде на хості (мінімум t3.small) і конкурує з продом за ресурси.

## Alternatives considered

- **Кожен сервіс деплоїть себе сам по SSH** — rejected: SSH-секрети в трьох репо замість
  одного, а compose розмазаний по репо.
- **Build в Actions → registry → `compose pull`** (як Mapiqo) — rejected: 2–5+ хв на збірку, а
  GHCR для private на Free дає 1 GB трафіку на місяць.
- **AWS SSM через OIDC замість SSH** — відкладено (як і в ADR-002): закриває порт 22, але
  потребує IAM. Міняє лише транспорт у `deploy.yml`.
