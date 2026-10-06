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

## 0. Перший вхід: звір ключ хоста

Відбитки ключів хоста cloud-init пише в system log: EC2 → інстанс → Actions → Monitor and
troubleshoot → Get system log → блок `BEGIN SSH HOST KEY FINGERPRINTS`. Додавай хост у
`known_hosts` (і пізніше в `DEPLOY_KNOWN_HOSTS`) лише тоді, коли відбиток ED25519 збігся:

```bash
ssh-keyscan -t ed25519 <host> > hostkey
ssh-keygen -lf hostkey                    # той самий SHA256:…, що й у system log?
cat hostkey >> ~/.ssh/known_hosts
```

## 1. Хост: Docker, swap і користувач `deploy`

```bash
# під ubuntu (ключ з AWS)
sudo apt-get update && sudo apt-get -y upgrade       # є /var/run/reboot-required → sudo reboot
curl -fsSL https://get.docker.com | sudo sh          # Docker Engine + compose plugin
sudo adduser --disabled-password --gecos "" deploy
sudo usermod -aG docker deploy
sudo install -d -o deploy -g deploy /opt/liora

# swap 2 GB: без нього збірка на 2 GB RAM впирається в OOM
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 2. Хост → GitHub: deploy key на кожне репо

GitHub не дозволяє один deploy key на кілька репо, тому на кожне репо, що живе на хості, свій
ключ і свій host-alias. Зараз це `devops` і `server`; `web-client` додамо, коли визначимося, яке
репо збирає веб (рішення «веб — Expo for web»).

Ключ GitHub для `known_hosts` бери з офіційного API, а не з `ssh-keyscan`. Локально:
`gh api meta --jq '.ssh_keys[]' | grep ed25519`, відбиток —
`SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU`.

```bash
sudo -iu deploy
for repo in devops server; do
  ssh-keygen -t ed25519 -N "" -C "liora-host-$repo" -f ~/.ssh/gh_$repo
  printf 'Host gh-%s\n  HostName github.com\n  User git\n  IdentityFile ~/.ssh/gh_%s\n  IdentitiesOnly yes\n\n' "$repo" "$repo" >> ~/.ssh/config
done
echo "github.com <ssh-ed25519 AAAA… з gh api meta>" >> ~/.ssh/known_hosts
for repo in devops server; do echo "== $repo"; cat ~/.ssh/gh_$repo.pub; done
```

Кожен `.pub` → GitHub: `liora-app/<repo>` → Settings → Deploy keys → Add
(**без** «Allow write access»). Або з локальної машини, вставивши вивід у файли `gh_<repo>.pub`:

```bash
export GH_TOKEN=$(gh auth token --user s1ronw)
for repo in devops server; do
  gh repo deploy-key add gh_$repo.pub -R liora-app/$repo -t ec2-pull
done
```

Далі на хості (під `deploy`):

```bash
for repo in devops server; do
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

Локально (окремий ключ тільки для деплою), у тимчасовій теці, а не в клоні репо:

```bash
cd "$(mktemp -d)"
ssh-keygen -t ed25519 -N "" -C "liora-actions-deploy" -f deploy_actions
# Під deploy ще не зайти (без пароля й ключа), тому кладемо ключ через AWS-користувача ubuntu:
ssh ubuntu@<host> "sudo -H -u deploy sh -c 'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys'" < deploy_actions.pub
ssh -i deploy_actions deploy@<host> 'docker ps'      # перевірка: вхід є, docker без sudo

export GH_TOKEN=$(gh auth token --user s1ronw); R=liora-app/devops
gh secret set DEPLOY_HOST        -R $R --body "<elastic-ip-or-dns>"
gh secret set DEPLOY_USER        -R $R --body "deploy"
gh secret set DEPLOY_SSH_KEY     -R $R < deploy_actions
grep -v '^#' hostkey | gh secret set DEPLOY_KNOWN_HOSTS -R $R   # hostkey, звірений у кроці 0
rm deploy_actions deploy_actions.pub
```

`DEPLOY_ROOT` (за замовчуванням `/opt/liora`) і `DEPLOY_PORT` (якщо SSH не на 22) —
необовʼязкові variables у `devops`. GitHub маскує значення секретів у логах, тому слово `deploy`
(значення `DEPLOY_USER`) у логах ранів виглядає як `***`. Це косметика.

## 5. `server` → `devops`: dispatch-токен і ввімкнення

Org-level secrets на Free недоступні private-репо, тому токен кладемо в кожне підключене репо
окремо. Зараз це лише `server`; `web-client` — разом із кроком 2 для нього.

1. GitHub → Settings → Developer settings → Fine-grained tokens → Generate:
   Resource owner **liora-app**, Repository access **Only `devops`**,
   Permissions → **Contents: Read and write**. Термін дії: 366 днів (ліміт організації), у
   календар — нагадування ротувати. (Якщо організація вимагає approval fine-grained токенів —
   схвали в org Settings → Personal access tokens.) Токен не вставляй у чати, issue чи PR:
   `gh secret set` сам попросить значення.
2. Кладемо токен і перевіряємо його без merge: dispatch тим самим токеном на поточний `main`.

```bash
export GH_TOKEN=$(gh auth token --user s1ronw)
gh secret set DEVOPS_DISPATCH_TOKEN -R liora-app/server            # вставити токен
read -rs PAT                                                        # той самий токен, без луни
GH_TOKEN="$PAT" gh api repos/liora-app/devops/dispatches -f event_type=deploy \
  -f "client_payload[service]=server" \
  -f "client_payload[sha]=$(gh api repos/liora-app/server/commits/main --jq .sha)"
unset PAT
gh run list -R liora-app/devops --workflow deploy.yml --event repository_dispatch --limit 1
```

3. Ран зелений → вмикаємо деплой:

```bash
gh variable set DEPLOY_ENABLED -R liora-app/server --body "true"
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
