# Випуск Liora на Vercel

[Продакшен](https://liora-web-sigma.vercel.app/) · [Чат](https://liora-web-sigma.vercel.app/chat/) · [Перевірка API та БД](https://liora-web-sigma.vercel.app/api/v1/healthz) · [Запуски Deploy](https://github.com/liora-app/devops/actions/workflows/deploy.yml)

## Що запускає реліз

Кожен push у `main` репозиторію `web-client` або `server`, зокрема після squash-merge,
надсилає подію до `devops`. Зміни лише в документації та шаблонах задач пропускаються.
У `devops` реліз запускають зміни в `deploy/` або `.github/workflows/deploy.yml`.
Гілки розробки та відкриття PR запускають перевірки без публікації у Production.

Зелена дія в репозиторії компонента підтверджує доставку події. Результат самого релізу
дивіться в `devops → Actions → Deploy → production`. Крок перевірки звіряє ідентифікатор
`X-Liora-Release`, обидві сторінки, підключені JS і CSS, заголовки, стан бази й API,
захист приватних маршрутів та повернення Google OAuth. Він не входить у чийсь акаунт,
не надсилає реальних повідомлень і не зберігає записів у щоденнику.

## Повторний запуск та відкат

1. Перевірте журнал помилки в [Actions](https://github.com/liora-app/devops/actions/workflows/deploy.yml)
   та стан збірки у проєкті `liora-web`. Якщо збірка Vercel не вдалася, перевірте, який реліз лишився
   на домені. Помилка перевірки після публікації може означати, що домен уже перемкнуто.
2. Щоб зупинити нові публікації, виставте `DEPLOY_ENABLED=false` у `devops`. Перевірте чергу
   та поточний запуск. Цей прапорець не зупиняє сайт або вже запущену команду деплою.
3. За потреби у Vercel відкрийте `liora-web → Deployments`, перевірте сумісність попереднього
   успішного релізу зі схемою БД і виконайте Instant Rollback. Перевірте відкриття сайту й чату,
   `/api/v1/healthz` та адресу повернення після входу. Відкат не повертає вміст бази.
4. Виправте код у відповідному репозиторії через PR. Після перевірок поверніть
   `DEPLOY_ENABLED=true` і запустіть новий реліз із поточних гілок.
   Якщо Vercel призупинив автоматичне призначення домену після відкату, відновіть його в панелі.

```sh
gh workflow run deploy.yml --ref main -R liora-app/devops
gh run list --workflow deploy.yml -R liora-app/devops --limit 4
curl -fsS https://liora-web-sigma.vercel.app/api/v1/healthz
```

## Доступи

- Усі три репозиторії мають змінну Actions `DEPLOY_ENABLED=true`. У `server` та `web-client`
  секрет `DEVOPS_DISPATCH_TOKEN` має право створити `repository_dispatch` лише для `devops`.
  Для заміни використовуйте токен з обмеженим доступом до цього репозиторію та Contents write.
  Перевірте термін дії при помилці 401 або 403. Не вставляйте значення в команди чи журнали.
- У `devops` середовище `production` дозволяє лише гілку `main`. Додайте змінні
  `VERCEL_ORG_ID` та `VERCEL_PROJECT_ID`. Секрет `SERVER_READ_KEY` відповідає ключу
  розгортання з правом тільки читати `server`. Під час ротації заведіть нову пару, замініть
  значення через захищену форму середовища й відкличте попередній ключ після перевірки.
  Приватний код не можна зберігати в артефактах або кешах публічного репозиторію.
- У [Vercel CLI OIDC](https://vercel.com/docs/cli/oidc) політика `liora-production-main`
  стосується тільки проєкту `liora-web` і команди `deploy`. Видавець — `https://token.actions.githubusercontent.com`,
  аудиторія — `https://github.com/liora-app`, репозиторій — `liora-app/devops` і його числовий ID,
  гілка — `refs/heads/main`, середовище — `production`. Значення `workflow_ref` дорівнює
  `liora-app/devops/.github/workflows/deploy.yml@refs/heads/main`. Дозволені події —
  `repository_dispatch`, `push`, `workflow_dispatch`. Персональний токен Vercel у GitHub не потрібен.
- Зміни workflow проходять рев'ю як зміни продакшену. Не додавайте до завдання `production`
  команди зі сторонніх PR чи довільних параметрів події. Вебзбірка працює в окремому завданні.

## Налаштування застосунку

Проєкт `liora-web` використовує пресет Other, регіон `fra1`, Python 3.13 і публічний каталог
`public`. Публікується тільки новий каталог, створений `deploy/package.py`. Окремий Git-деплой
для одного компонента не вмикайте. Він замінив би спільну збірку неповною версією.

У Vercel Production встановіть як Sensitive `LIORA_DATABASE_URL`, `SESSION_SECRET`,
`LOG_SALT`, `GOOGLE_CLIENT_ID_WEB`, `GOOGLE_CLIENT_SECRET`, `CLOUDFLARE_ACCOUNT_ID`
і `CLOUDFLARE_AI_TOKEN`. У Preview цих значень немає. Після зміни перевипустіть застосунок.
Google OAuth має повертати на `https://liora-web-sigma.vercel.app/api/v1/auth/google/callback`.
Після зміни домену перевіряйте також вебадреси в Google Auth Platform і налаштування клієнта.

Для Neon потрібне пряме з'єднання з TLS від ролі `liora_app`. На **новій** базі запустіть
міграції від власника схеми та застосуйте `server/db/vercel.sql`. Перевірте права на таблиці.
На чинній базі випуск коду не повторює початкове налаштування й не запускає DDL.
Перед зміною схеми окремо перевірте сумісність двох сусідніх релізів.

Для ручної перевірки після зміни моделі або авторизації використайте лише синтетичну
розмову за актуальною згодою. Дочекайтеся тексту та завершення потоку, створіть чернетку
тез без збереження. Помилка `llm_quota` означає вичерпану квоту провайдера.
При `llm_busy` модель тимчасово зайнята.

## Локальна перевірка

Розмістіть `devops`, `server` і `web-client` у сусідніх каталогах. У `devops` підготуйте
локальний `.env` із власними тестовими значеннями за зразком `.env.example`.
Docker Compose і Caddy працюють лише на інтерфейсі loopback. Використовуйте тестові дані.

```sh
docker compose -f compose.yaml -f compose.local.yaml up -d --build --wait
curl -fsS http://localhost:8088/api/v1/healthz
docker compose -f compose.yaml -f compose.local.yaml down
```

Щоб перевірити пакет, зберіть `web-client/dist` командами `npm ci --ignore-scripts`
і `npm run build`. У `devops` виконайте команду нижче з новим порожнім шляхом.
Каталог призначення ще не повинен існувати. Команда не публікує код.

```sh
uv run --no-project --python 3.13 python -I deploy/package.py ../server ../web-client/dist ../release-check
```
