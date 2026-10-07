# Deploy runbook (AWS EC2)

Як працює ([ADR-004](../adr/ADR-004-deploy-via-devops-dispatch.md)):

- merge у `main` репо `server` чи `web-client` → `deploy-dispatch.yml` →
  `repository_dispatch` у `devops` з `{service, sha}`;
- `devops/.github/workflows/deploy.yml` → SSH на хост → `git reset --hard <sha>` у
  `/opt/liora/<service>` → `devops/deploy/deploy.sh <service>` →
  `docker compose up -d --build <service>`;
- merge у сам `devops` перезбирає весь стек.

До хоста підключені `devops`, `server` і `web-client`; стек — крок 7. `web-client` — це лендінг на `/`
(ADR-006): статичний контейнер, edge-Caddy проксіює на нього все, крім `/api/*`. Веб-чат `/chat/`
(ADR-007, 2026-10-07) — друга сторінка того самого контейнера, окремого сервісу чи маршруту в
edge-Caddy немає.

Поки `DEPLOY_ENABLED` не `true`, усі deploy-jobs мають статус `skipped` і хвилин не витрачають.

Локальні команди нижче — для Git Bash (bash), не для PowerShell чи `sh`.

## Prerequisites

- EC2 **Ubuntu 24.04** з **2 GB RAM**: `t3.small` (x86) або дешевший `t4g.small` (arm64).
  Збірка йде на хості: на 1 GB (t3.micro) можливий OOM, тому в кроці 1 ще й swap.
- Диск gp3 від 30 GB, **encrypted** (ключ `aws/ebs`): образи й build-кеш Docker.
- Security Group: `22/tcp` з `0.0.0.0/0` (у раннерів GitHub немає фіксованих IP), вхід лише по
  ключу; `80/tcp`, `443/tcp` — коли буде веб.
- Elastic IP або DNS-імʼя, щоб адреса не змінювалась після рестарту інстансу.
- В організації дозволені deploy keys, інакше крок 2 падає з
  `HTTP 422: Deploy keys are disabled for this repository`. Перевірка й увімкнення (потрібен `admin:org`):
  `gh api orgs/liora-app --jq .deploy_keys_enabled_for_repositories`,
  `gh api -X PATCH orgs/liora-app -F deploy_keys_enabled_for_repositories=true`.
- Акаунт AWS без кредитів Free plan платить з першої години, тому заведи AWS Budgets з алертом на email.
- Усі `gh`-команди — від акаунта організації: на початку сесії
  `export GH_TOKEN=$(gh auth token --user s1ronw)`. Без цього `gh` піде від активного акаунта й
  отримає 404 на приватних репо.

## 0. Перший вхід: звір ключ хоста

Відбитки ключів хоста cloud-init пише в system log: EC2 → інстанс → Actions → Monitor and
troubleshoot → Get system log → блок `BEGIN SSH HOST KEY FINGERPRINTS`. Додавай хост у
`known_hosts` (і пізніше в `DEPLOY_KNOWN_HOSTS`) лише тоді, коли відбиток ED25519 збігся.
`<host>` — те саме значення, що піде в `DEPLOY_HOST`; якщо SSH не на 22, додай `-p <port>`.

```bash
ssh-keyscan -t ed25519 <host> > ~/liora_hostkey
ssh-keygen -lf ~/liora_hostkey            # той самий SHA256:…, що й у system log?
cat ~/liora_hostkey >> ~/.ssh/known_hosts
```

## 1. Хост: Docker, swap і користувач `deploy`

```bash
ssh -i <aws-key> ubuntu@<host>
sudo apt-get update && sudo apt-get -y upgrade       # є /var/run/reboot-required → sudo reboot
curl -fsSL https://get.docker.com | sudo sh          # Docker Engine + compose plugin
sudo adduser --disabled-password --comment "" deploy
sudo usermod -aG docker deploy
sudo install -d -o deploy -g deploy /opt/liora

# swap 2 GB: без нього збірка на 2 GB RAM впирається в OOM
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 1b. Хост: посилення (sshd, Docker, оновлення, fail2ban)

Порт 22 відкритий світу, тож другий рубіж — на хості. Під `ubuntu`, по одному блоку. Перш ніж
перезапускати sshd, тримай відкритою ще одну SSH-сесію.

```bash
# sshd: root не входить навіть з ключем; deploy — лише одна неінтерактивна команда від Actions.
# Файл сортується першим, а в sshd виграє перше значення. `Match all` закриває Match-блок.
sudo tee /etc/ssh/sshd_config.d/10-liora.conf >/dev/null <<'EOF'
PermitRootLogin no
MaxAuthTries 3
LoginGraceTime 30
Match User deploy
    AllowTcpForwarding no
    AllowAgentForwarding no
    AllowStreamLocalForwarding no
    X11Forwarding no
    PermitTTY no
    PermitTunnel no
Match all
EOF
sudo sshd -t && sudo systemctl reload ssh
sudo sshd -T -C user=deploy,host=x,addr=203.0.113.10 | grep -E '^(permittty|allowtcpforwarding) '

# Docker: ротація логів контейнерів і live-restore (контейнери живуть під час рестарту dockerd)
echo '{"log-driver":"local","log-opts":{"max-size":"10m","max-file":"3"},"live-restore":true}' \
  | sudo tee /etc/docker/daemon.json >/dev/null
sudo systemctl restart docker && sudo docker info --format '{{.LoggingDriver}} {{.LiveRestoreEnabled}}'

# unattended-upgrades за замовчуванням не чіпає репозиторій Docker
printf '%s\n' 'Unattended-Upgrade::Allowed-Origins {' '    "Docker:${distro_codename}";' '};' \
  | sudo tee /etc/apt/apt.conf.d/52liora-unattended >/dev/null
sudo unattended-upgrade --dry-run --debug 2>&1 | grep -i 'allowed origins'   # є o=Docker

# fail2ban. В Ubuntu 24.04 sshd пише в журнал під ssh.service, а jail за замовчуванням слухає
# sshd.service і без цього override не бачить жодної спроби.
sudo apt-get install -y fail2ban
printf '%s\n' '[sshd]' 'journalmatch = _SYSTEMD_UNIT=ssh.service + _COMM=sshd' \
  | sudo tee /etc/fail2ban/jail.d/liora-sshd.local >/dev/null
sudo systemctl restart fail2ban && sudo fail2ban-client status sshd
```

Перевірка fail2ban: одна спроба `ssh nosuchuser@<host>` має збільшити `Total failed`. Ключу
Actions у кроці 4 додатково ставимо опцію `restrict`.

## 2. Хост → GitHub: deploy key на кожне репо

GitHub не дозволяє один deploy key на кілька репо, тому на кожне репо, що живе на хості, свій
ключ і свій host-alias.

Ключ GitHub для `known_hosts` бери з офіційного API, а не з `ssh-keyscan`. Локально:
`gh api meta --jq '.ssh_keys[]' | grep ed25519`, відбиток —
`SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU`.

```bash
sudo -iu deploy
for repo in devops server web-client; do
  ssh-keygen -t ed25519 -N "" -C "liora-host-$repo" -f ~/.ssh/gh_$repo
  printf 'Host gh-%s\n  HostName github.com\n  User git\n  IdentityFile ~/.ssh/gh_%s\n  IdentitiesOnly yes\n\n' "$repo" "$repo" >> ~/.ssh/config
done
echo "github.com <ssh-ed25519 AAAA… з gh api meta>" >> ~/.ssh/known_hosts
for repo in devops server web-client; do echo "== $repo"; cat ~/.ssh/gh_$repo.pub; done
```

Кожен `.pub` → GitHub: `liora-app/<repo>` → Settings → Deploy keys → Add
(**без** «Allow write access»). Це основний шлях. Або з локальної машини, вставивши вивід у
файли `gh_<repo>.pub`. Ключ, доданий через `gh`, привʼязаний до OAuth-токена `gh` акаунта s1ronw
і зникне, якщо цей токен відкличуть:

```bash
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

Репо, що додається пізніше (так підключали `web-client`): ті самі три блоки з одним `repo` у циклі;
рядок GitHub у `known_hosts` уже є. Checkout має існувати **до** merge у `devops`, що додає сервіс у
`compose.yaml`: деплой `devops` збирає весь стек, зокрема `../<repo>`.

## 3. Хост: `.env`

`/opt/liora/devops/.env` створюєш руками на хості, у git він не потрапляє. Його читає
`compose.yaml` з `devops`. Шаблон — `devops/.env.example`. Файл має зʼявитися **до** merge, який
додає `compose.yaml`: без нього `deploy.sh` завершиться помилкою. Створюй одразу з правами 600:

```bash
sudo -u deploy install -m 600 /dev/null /opt/liora/devops/.env
```

Для health-check після деплою додай:

```
HEALTHCHECK_URL=http://127.0.0.1:<port>/<health-path>
```

## 4. `devops` → хост: SSH-ключ Actions

Локально (окремий ключ тільки для деплою), у тимчасовій теці, а не в клоні репо:

```bash
cd "$(mktemp -d)"
ssh-keygen -t ed25519 -N "" -C "liora-actions-deploy" -f deploy_actions
# Під deploy ще не зайти (без пароля й ключа), тому кладемо ключ через AWS-користувача ubuntu.
# `restrict` вимикає forwarding, pty і ~/.ssh/rc саме для цього ключа:
(printf 'restrict '; cat deploy_actions.pub) | \
  ssh -i <aws-key> ubuntu@<host> "sudo -H -u deploy sh -c 'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys'"
ssh -i deploy_actions -o IdentitiesOnly=yes deploy@<host> 'docker ps'   # вхід є, docker без sudo

R=liora-app/devops
gh secret set   DEPLOY_HOST        -R $R --body "<elastic-ip-or-dns>"
gh variable set DEPLOY_USER        -R $R --body "deploy"     # не секрет: як секрет маскує «deploy» у логах
gh secret set   DEPLOY_SSH_KEY     -R $R < deploy_actions
test -s ~/liora_hostkey && grep -v '^#' ~/liora_hostkey | gh secret set DEPLOY_KNOWN_HOSTS -R $R   # звірений у кроці 0
rm deploy_actions deploy_actions.pub
```

`DEPLOY_ROOT` (за замовчуванням `/opt/liora`) і `DEPLOY_PORT` (якщо SSH не на 22) —
необовʼязкові variables у `devops`. `deploy.yml` читає `DEPLOY_USER` спершу з variables, потім зі
старого секрету. Поки секрет `DEPLOY_USER` існує, слово `deploy` у логах маскується як `***`:
`gh secret delete DEPLOY_USER -R liora-app/devops`.

## 5. Ввімкнення `devops` і перший деплой

```bash
R=liora-app/devops
gh variable set DEPLOY_ENABLED -R $R --body "true"
gh workflow run deploy.yml -R $R -f service=devops
sleep 5   # ран зʼявляється в списку не одразу
gh run watch -R $R --exit-status $(gh run list -R $R --workflow deploy.yml --limit 1 --json databaseId --jq '.[0].databaseId')
```

Поки в `devops` нема `compose.yaml`, лог закінчиться рядком «nothing to deploy» (або
«nothing to \*\*\*», поки існує секрет `DEPLOY_USER`, див. крок 4). Це успіх.

## 6. `server` → `devops`: dispatch-токен і ввімкнення

Org-level secrets на Free недоступні private-репо, тому токен кладемо в кожне підключене репо
окремо: у `server` і в `web-client`. Команди нижче — для `server`; для `web-client` ті самі з
`-R liora-app/web-client` і `client_payload[service]=web-client`. Перевірити `web-client` без коміту:
`gh workflow run deploy-dispatch.yml -R liora-app/web-client` (лише з `main`).

1. GitHub → Settings → Developer settings → Fine-grained tokens → Generate:
   Resource owner **liora-app**, Repository access **Only `devops`**,
   Permissions → **Contents: Read and write**. Термін дії: 366 днів (ліміт організації), у
   календар — нагадування ротувати. (Якщо організація вимагає approval fine-grained токенів —
   схвали в org Settings → Personal access tokens.) Токен не вставляй у чати, issue чи PR:
   `gh secret set` сам попросить значення.
2. Кладемо токен і перевіряємо його без merge: dispatch тим самим токеном. Увага: це справжній
   деплой поточного `main` репо `server`, тож `devops` уже має бути ввімкнений (крок 5).

```bash
gh secret set DEVOPS_DISPATCH_TOKEN -R liora-app/server             # вставити токен
read -rsp 'PAT: ' PAT; echo                                          # той самий токен, без луни
GH_TOKEN="$PAT" gh api repos/liora-app/devops/dispatches -f event_type=deploy \
  -f "client_payload[service]=server" \
  -f "client_payload[sha]=$(gh api repos/liora-app/server/commits/main --jq .sha)"
unset PAT
sleep 5
gh run list -R liora-app/devops --workflow deploy.yml --event repository_dispatch --limit 1
```

3. Ран зелений → вмикаємо автодеплой `server`:

```bash
gh variable set DEPLOY_ENABLED -R liora-app/server --body "true"
```

Тест у п. 2 перевіряє токен і `devops`, але не сам `deploy-dispatch.yml` у `server`. Його можна
запустити вручну, без коміту (лише з `main`):

```bash
gh workflow run deploy-dispatch.yml -R liora-app/server
```

## 7. Стек бекенду: `compose.yaml` (ADR-005)

`compose.yaml` піднімає `caddy` (80/443, TLS від Let's Encrypt), `postgres`, одноразовий `migrate`
(Alembic від `liora_migrator`) і `server` (API, `127.0.0.1:8000`). Поки `.env` не заповнений,
`compose up` падає з помилкою `required variable … is missing`, а не стартує напівготовим.

Порядок (кожен крок — після попереднього):

1. Змерджити `devops` CI (`python-tests`), потім `server` (з `@main` у його `ci.yml`). Деплой
   `server` ще нічого не запускає: у `devops` нема `compose.yaml`, лог скаже «nothing to deploy».
2. AWS → Security Group `liora-host-sg`: відкрити `80/tcp`, `443/tcp`, `443/udp` з `0.0.0.0/0`.
   Без 80 Let's Encrypt не видасть сертифікат.
3. DNS: `tryliora.duckdns.org` → Elastic IP (уже так, 2026-10-06).
4. Заповнити `/opt/liora/devops/.env` на хості (600, власник `deploy`). Генерувати значення на
   хості, у чат і в git не вставляти. Паролі лише hex: вони йдуть у URL бази даних.

```bash
sudo -iu deploy
cd /opt/liora/devops
umask 077
{
  echo "SITE_ADDRESS=tryliora.duckdns.org"
  echo "PUBLIC_BASE_URL=https://tryliora.duckdns.org"
  echo "WEB_APP_URL=https://tryliora.duckdns.org"
  echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)"
  echo "LIORA_APP_PASSWORD=$(openssl rand -hex 24)"
  echo "LIORA_MIGRATOR_PASSWORD=$(openssl rand -hex 24)"
  echo "SESSION_SECRET=$(openssl rand -hex 32)"
  echo "LOG_SALT=$(openssl rand -hex 32)"
  echo "AUTH_ALLOWED_EMAILS=<email-и команди через кому>"
  echo "HEALTHCHECK_URL=http://127.0.0.1:8000/api/v1/healthz"
} >> .env
# Ключ LLM — окремо, без луни в історії shell:
read -rsp 'LLM_API_KEY: ' k; echo; echo "LLM_API_KEY=$k" >> .env; unset k
```

   Необовʼязкові: `LLM_BASE_URL`, `LLM_CHAT_MODEL`, `LLM_SUMMARY_MODEL` (за замовчуванням Ollama
   Cloud, `gemma4:31b`), `LLM_MAX_CONCURRENCY` (Free = 1, Pro = 3), `GOOGLE_CLIENT_ID_WEB`,
   `GOOGLE_CLIENT_SECRET`, `GOOGLE_CLIENT_IDS`, `POLICY_VERSION`.
   `AUTH_DEV_LOGIN` у проді не задавати: з `APP_ENV=prod` сервер із ним не стартує.

5. Змерджити `devops` з `compose.yaml`. Merge у `devops` перезбирає весь стек. Перша збірка на
   t4g.small займає кілька хвилин. Перевірка на хості:

```bash
cd /opt/liora/devops && docker compose ps            # migrate: Exited (0); інші: healthy
curl -fsS http://127.0.0.1:8000/api/v1/healthz        # {"status":"ok","db":"ok"}
curl -fsS https://tryliora.duckdns.org/api/v1/healthz # з будь-якої машини
```

**Google-вхід** (коли буде потрібен). Google Cloud Console → APIs & Services:

- OAuth consent screen: User type External, статус **Testing**, test users — команда. Scopes:
  лише `openid` і `.../auth/userinfo.email`.
- Credentials → OAuth client ID, тип Web application. Authorized redirect URI:
  `https://tryliora.duckdns.org/api/v1/auth/google/callback`.
- `client_id` → `GOOGLE_CLIENT_ID_WEB`, `client_secret` → `GOOGLE_CLIENT_SECRET` у `.env` на хості.
  Потім `docker compose up -d server`.
- Перед публічним запуском потрібен власний домен (верифікація бренду OAuth).

**Локальна перевірка всього стеку** (Docker Desktop, без TLS):

```bash
export POSTGRES_PASSWORD=x LIORA_APP_PASSWORD=x LIORA_MIGRATOR_PASSWORD=x   SESSION_SECRET=local LOG_SALT=local PUBLIC_BASE_URL=http://localhost:8088 SITE_ADDRESS=:80   CADDY_HTTP_BIND=127.0.0.1:8088 CADDY_HTTPS_BIND=127.0.0.1:8443 SERVER_HOST_PORT=8002
docker compose -f compose.yaml -f compose.local.yaml up -d --build --wait
curl http://localhost:8088/api/v1/healthz
```

## Rollback

Команди на хості виконуй як `deploy` (`sudo -iu deploy`): репо в `/opt/liora` і docker належать
йому. Спершу перевір, чи відкат перетинає міграцію БД. Ця перевірка правильна лише **до** спроби
відкату: deploy робить `git reset --hard <sha>`, і після нього вивід завжди порожній.

```bash
git -C /opt/liora/server diff --stat <previous-sha>..HEAD -- migrations/versions
```

Якщо вивід не порожній, старий код не знає нової ревізії, і `migrate` впаде. Тоді **до**
відкату, поки `liora-server:local` ще містить новий код, опусти схему до ревізії старого
коміту (`down_revision` першої нової міграції):

```bash
cd /opt/liora/devops && docker compose run --rm migrate alembic downgrade <revision>
```

Downgrade може видалити дані нових колонок чи таблиць; поки в базі лише синтетика, це
прийнятно. Далі сам відкат:

```bash
export GH_TOKEN=$(gh auth token --user s1ronw)
gh workflow run deploy.yml -R liora-app/devops -f service=server -f sha=<previous-sha>
```

Наступний merge у `main` цього репо знову задеплоїть його `main`.

**Відкат уже впав** (`docker compose ps -a`: `migrate` Exited (1), `server` Created, API дає
502): HEAD уже на старому sha, а `liora-server:local` зібрано зі старого коду, тож ні перевірка, ні
downgrade вище не спрацюють. Спершу знову задеплой версію з міграцією — `upgrade head` тоді нічого
не робить, і `server` підніметься. Її sha видно в `git -C /opt/liora/server reflog -3`:

```bash
gh workflow run deploy.yml -R liora-app/devops -f service=server -f sha=<sha-з-міграцією>
```

Далі downgrade і відкат, як описано вище.

## Вимкнути деплой

```bash
export GH_TOKEN=$(gh auth token --user s1ronw)
gh variable set DEPLOY_ENABLED -R liora-app/devops --body "false"   # зупиняє все
```

## Open items

- Перехід з SSH на AWS SSM через OIDC — коли зʼявиться прод із даними користувачів (ADR-004).
- Бекапи Postgres (нічний зашифрований `pg_dump` у R2 + повторне застосування `deletion_log`) —
  до першого тесту на реальних людях (ADR-005, open items).
- Ротація `DEVOPS_DISPATCH_TOKEN` до кінця терміну дії.
