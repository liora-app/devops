# Deploy runbook (AWS EC2)

Як працює: merge у `main` → `.github/workflows/deploy.yml` → SSH на хост →
`git reset --hard <sha>` у `/opt/ai-psychology` → `deploy/deploy.sh` →
`docker compose up -d --build`. Чому так — [ADR-002](../adr/ADR-002-auto-deploy-ec2.md).

Поки не виконано крок 4, workflow має статус `skipped` і хвилин не витрачає.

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
sudo install -d -o deploy -g deploy /opt/ai-psychology
```

## 2. Хост → GitHub: read-only deploy key (клон private-репо)

```bash
sudo -iu deploy
ssh-keygen -t ed25519 -N "" -C "ai-psychology-host-pull" -f ~/.ssh/github_pull
cat ~/.ssh/github_pull.pub
cat >> ~/.ssh/config <<'EOF'
Host github.com
  IdentityFile ~/.ssh/github_pull
  IdentitiesOnly yes
EOF
```

Скопіюй вивід `cat` (рядок `ssh-ed25519 …`) → GitHub: репо → Settings → Deploy keys → Add
(**без** «Allow write access»). Або з локальної машини, спершу забравши `.pub` з хоста:

```bash
scp ubuntu@<host>:/home/deploy/.ssh/github_pull.pub .    # або: ssh ubuntu@<host> 'sudo cat /home/deploy/.ssh/github_pull.pub' > github_pull.pub
GH_TOKEN=$(gh auth token --user s1ronw) gh repo deploy-key add github_pull.pub -R s1ronw/ai-psychology -t ec2-pull
```

(`scp` під `ubuntu` спрацює, лише якщо `/home/deploy` читабельний для нього; інакше — варіант із `sudo cat`.)

Далі на хості:

```bash
ssh-keyscan github.com >> ~/.ssh/known_hosts
git clone git@github.com:s1ronw/ai-psychology.git /opt/ai-psychology
```

## 3. Хост: `.env`

`/opt/ai-psychology/.env` створюєш руками на хості, у git він не потрапляє. Шаблон —
`.env.example`. Для health-check після деплою додай:

```
HEALTHCHECK_URL=http://127.0.0.1:<port>/<health-path>
```

## 4. GitHub Actions → хост: ключ і змінні

Локально (окремий ключ тільки для деплою):

```bash
ssh-keygen -t ed25519 -N "" -C "ai-psychology-actions-deploy" -f deploy_actions
# публічний — у authorized_keys користувача deploy. Під deploy ще не зайти
# (створений без пароля й ключа), тому кладемо через AWS-користувача ubuntu:
ssh ubuntu@<host> "sudo -H -u deploy sh -c 'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys'" < deploy_actions.pub
ssh -i deploy_actions deploy@<host> 'docker ps'      # перевірка: вхід є, docker без sudo

export GH_TOKEN=$(gh auth token --user s1ronw); R=s1ronw/ai-psychology
gh secret set DEPLOY_HOST        -R $R --body "<elastic-ip-or-dns>"
gh secret set DEPLOY_USER        -R $R --body "deploy"
gh secret set DEPLOY_SSH_KEY     -R $R < deploy_actions
ssh-keyscan -t ed25519 <host> | gh secret set DEPLOY_KNOWN_HOSTS -R $R
gh variable set DEPLOY_PATH      -R $R --body "/opt/ai-psychology"   # необовʼязково, це дефолт
gh variable set DEPLOY_ENABLED   -R $R --body "true"
rm deploy_actions deploy_actions.pub
```

`DEPLOY_PORT` (variable) — тільки якщо SSH не на 22.

## 5. Перший деплой і перевірка

```bash
gh workflow run deploy.yml -R s1ronw/ai-psychology
gh run watch -R s1ronw/ai-psychology $(gh run list -R s1ronw/ai-psychology --workflow deploy.yml --limit 1 --json databaseId --jq '.[0].databaseId')
```

Поки в репо нема `compose.yaml`, лог закінчиться рядком «nothing to deploy» — це успіх.

## Rollback

```bash
gh workflow run deploy.yml -R s1ronw/ai-psychology -f ref=<previous-sha>
```

Наступний merge у `main` знову задеплоїть `main`.

## Вимкнути деплой

```bash
gh variable set DEPLOY_ENABLED -R s1ronw/ai-psychology --body "false"
```

## Open items

- Перехід з SSH на AWS SSM через OIDC (закритий порт 22, без ключів у GitHub) — коли зʼявиться
  прод із даними користувачів (ADR-002).
- TLS і reverse proxy — разом зі стеком.
