# ADR-002: Автодеплой на AWS EC2 — збірка на хості, тригер по SSH

## Status

Superseded by ADR-004 — 2026-10-05

## Context

Сервер буде в AWS (EC2), але з'явиться пізніше; стек ще не обраний. Ліміт Actions на Free для
private-репо — 2 000 хв/міс, кожен job округлюється вгору до хвилини. GitHub Environments
(environment secrets, protection rules) на Free доступні тільки public-репо. Зразок — Mapiqo:
SSH на EC2, `docker compose`, env-файл живе тільки на хості.

## Decision

- Merge у `main` (крім docs-only змін) → `.github/workflows/deploy.yml` → 1 job на `ubuntu-slim` →
  SSH на хост → `git reset --hard <sha>` → `deploy/deploy.sh` → `docker compose up -d --build`.
- **Образ збирається на хості**, не в Actions.
- Workflow спить, доки `vars.DEPLOY_ENABLED != 'true'`: job `skipped`, раннер не стартує.
- Секрети — repo-level (`DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY`, `DEPLOY_KNOWN_HOSTS`),
  host key запінений. `.env` — тільки на хості.
- Без сторонніх deploy-actions: чистий `ssh`.
- `concurrency: deploy` без `cancel-in-progress`; відкат — `workflow_dispatch` з `ref=<sha>`.
- `docker image prune -f`, ніколи `system prune -a` (урок Mapiqo: так стирались живі образи).

## Consequences

- (+) ~1 хвилина Actions на деплой; до появи сервера — 0.
- (+) Немає registry: ні лімітів трафіку GHCR, ні IAM для ECR.
- (−) Хост має тягнути збірку (мінімум t3.small); збірка конкурує з продом за CPU/RAM.
- (−) Порт 22 відкритий, приватний ключ деплою лежить у GitHub secrets.
  Мітигація: окремий користувач `deploy`, окремий ключ, запінений host key.
- (−) Відкат = повторна збірка старого SHA, а не миттєвий перемикач на готовий образ.

## Alternatives considered

- **Build в Actions → registry → `compose pull` (як Mapiqo)** — rejected: 2–5+ хв на деплой;
  GHCR для private на Free — 500 MB і 1 GB трафіку на місяць; ECR вимагає IAM + OIDC.
- **AWS SSM Run Command через OIDC** — відкладено: закриває порт 22 і прибирає ключ із GitHub,
  але потребує IAM-ролі, OIDC-провайдера, SSM-агента. Перехід міняє лише транспорт у
  `deploy.yml`, `deploy/deploy.sh` лишається. Переглянути до запуску з реальними користувачами.
- **ECS / App Runner** — rejected: зайва складність і вартість для одного сервісу на старті.
