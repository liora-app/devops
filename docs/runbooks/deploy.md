# Deploy runbook (AWS EC2)

Як працює ([ADR-004](../adr/ADR-004-deploy-via-devops-dispatch.md)):

- merge у `main` репо `server` або `web-client` → `deploy-dispatch.yml` → `repository_dispatch`
  у `devops` з `{service, sha}`;
- `devops/.github/workflows/deploy.yml` → SSH на хост → `git reset --hard <sha>` у
  `/opt/liora/<service>` → `devops/deploy/deploy.sh <service>` →
  `docker compose up -d --build <service>`;
- merge у сам `devops` перезбирає весь стек.

Поки не виконано крок 5, усі deploy-jobs мають статус `skipped` і хвилин не витрачають.

## Prerequisites

- EC2 **Ubuntu 24.04**, мінімум **t3.small** (2 GB RAM). Збірка йде на хості, на t3.micro
  можливий OOM.
- Security Group: `22/tcp` — SSH; `80/tcp`, `443/tcp` — коли буде веб.
- Elastic IP або DNS-імʼя, щоб адреса не змінювалась після рестарту інстансу.

## 1. Хост: Docker і користувач `deploy`

```bash
# під ubuntu (ключ з AWS)
curl -fsSL https://get.docker.com | sudo sh          # Docker Engine + compose plugin
sudo adduser --disabled-password --gecos "" deploy
sudo usermod -aG docker deploy
sudo install -d -o deploy -g deploy /opt/liora
```

## 2. Хост → GitHub: deploy key на кожне репо

GitHub не дозволяє один deploy key на кілька репо, тому заводимо три ключі й три host-aliases.

```bash
sudo -iu deploy
for repo in devops server web-client; do
  ssh-keygen -t ed25519 -N "" -C "liora-host-$repo" -f ~/.ssh/gh_$repo
  printf 'Host gh-%s\n  HostName github.com\n  User git\n  IdentityFile ~/.ssh/gh_%s\n  IdentitiesOnly yes\n\n' "$repo" "$repo" >> ~/.ssh/config
done
ssh-keyscan github.com >> ~/.ssh/known_hosts
for repo in devops server web-client; do echo "== $repo"; cat ~/.ssh/gh_$repo.pub; done
```

Кожен `.pub` → GitHub: `liora-app/<repo>` → Settings → Deploy keys → Add
(**без** «Allow write access»). Або з локальної машини, вставивши вивід у файли `gh_<repo>.pub`:

```bash
export GH_TOKEN=$(gh auth token --user s1ronw)
for repo in devops server web-client; do
  gh repo deploy-key add gh_$repo.pub -R liora-app/$repo -t ec2-pull
done
```

Далі на хості (під `deploy`):

```bash
for repo in devops server web-client; do
  git clone gh-$repo:liora-app/$repo.git /opt/liora/$repo
done
```

## 3. Хост: `.env`

`/opt/liora/devops/.env` створюєш руками на хості, у git він не потрапляє. Його читає
`compose.yaml` з `devops`. Шаблон — `devops/.env.example`. Для health-check після деплою додай:

```
HEALTHCHECK_URL=http://127.0.0.1:<port>/<health-path>
```

## 4. `devops` → хост: SSH-ключ Actions

Локально (окремий ключ тільки для деплою):

```bash
ssh-keygen -t ed25519 -N "" -C "liora-actions-deploy" -f deploy_actions
# Під deploy ще не зайти (без пароля й ключа), тому кладемо ключ через AWS-користувача ubuntu:
ssh ubuntu@<host> "sudo -H -u deploy sh -c 'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys'" < deploy_actions.pub
ssh -i deploy_actions deploy@<host> 'docker ps'      # перевірка: вхід є, docker без sudo

export GH_TOKEN=$(gh auth token --user s1ronw); R=liora-app/devops
gh secret set DEPLOY_HOST        -R $R --body "<elastic-ip-or-dns>"
gh secret set DEPLOY_USER        -R $R --body "deploy"
gh secret set DEPLOY_SSH_KEY     -R $R < deploy_actions
ssh-keyscan -t ed25519 <host> | gh secret set DEPLOY_KNOWN_HOSTS -R $R
rm deploy_actions deploy_actions.pub
```

`DEPLOY_ROOT` (за замовчуванням `/opt/liora`) і `DEPLOY_PORT` (якщо SSH не на 22) —
необовʼязкові variables у `devops`.

## 5. `server` / `web-client` → `devops`: dispatch-токен і ввімкнення

Org-level secrets на Free недоступні private-репо, тому токен кладемо в кожен репо окремо.

1. GitHub → Settings → Developer settings → Fine-grained tokens → Generate:
   Resource owner **liora-app**, Repository access **Only `devops`**,
   Permissions → **Contents: Read and write**. Термін дії: рік, у календар — нагадування ротувати.
   (Якщо організація вимагає approval fine-grained токенів — схвали в org Settings → Personal access tokens.)
2. Кладемо токен і вмикаємо деплой:

```bash
export GH_TOKEN=$(gh auth token --user s1ronw)
for repo in server web-client; do
  gh secret set DEVOPS_DISPATCH_TOKEN -R liora-app/$repo     # вставити токен
  gh variable set DEPLOY_ENABLED      -R liora-app/$repo --body "true"
done
gh variable set DEPLOY_ENABLED -R liora-app/devops --body "true"
```

## 6. Перший деплой і перевірка

```bash
export GH_TOKEN=$(gh auth token --user s1ronw); R=liora-app/devops
gh workflow run deploy.yml -R $R -f service=devops
gh run watch -R $R $(gh run list -R $R --workflow deploy.yml --limit 1 --json databaseId --jq '.[0].databaseId')
```

Поки в `devops` нема `compose.yaml`, лог закінчиться рядком «nothing to deploy». Це успіх.

## Rollback

```bash
gh workflow run deploy.yml -R liora-app/devops -f service=server -f sha=<previous-sha>
```

Наступний merge у `main` цього репо знову задеплоїть його `main`.

## Вимкнути деплой

```bash
gh variable set DEPLOY_ENABLED -R liora-app/devops --body "false"   # зупиняє все
```

## Open items

- Перехід з SSH на AWS SSM через OIDC — коли зʼявиться прод із даними користувачів (ADR-004).
- TLS і reverse proxy — разом зі стеком (`compose.yaml` у `devops`).
- Ротація `DEVOPS_DISPATCH_TOKEN` до кінця терміну дії.
