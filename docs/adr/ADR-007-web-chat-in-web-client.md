# ADR-007: Веб-чат з AI — сторінка `/chat/` у `web-client` (Vite + TypeScript + three.js)

## Status

Proposed — 2026-10-07. Стане Accepted після merge. Замінює рішення власника від 2026-10-05
«веб = Expo for web з коду мобілки» (журнал рішень). Поправляє [ADR-003](ADR-003-org-and-repos.md),
[ADR-005](ADR-005-backend-stack.md) (open item про base path) і [ADR-006](ADR-006-web-landing.md).

> Частково замінено [ADR-008](ADR-008-open-google-signup.md), 2026-10-08: allowlist і вимогу запрошення прибрано. Решта рішень нижче залишається чинною.

> Поправка [ADR-012](ADR-012-themes-chat-journal-tools.md), 2026-10-20: ключі вподобань у сховищі браузера тепер `liora:motion`, `liora:sky` і `liora:theme` (`light` | `dark`, відсутній = як у системі). Транскрипт, як і раніше, лише в памʼяті сторінки.

## Context

- Лендінг (`web-client`, ADR-006) уже на проді на `/`. Власник хоче сторінку чату з AI у тому самому
  візуалі: клік по кулі на лендінгу відкриває AI, а пізніше там стоятиме 3D-персонаж зі змінним
  заднім фоном.
- Рішення 2026-10-05: веб = Expo for web (react-native-web) з однієї кодової бази з iOS/Android,
  окремої Vite-кодової бази немає. Тому ADR-006 писав «застосунок (Expo web) отримає свій шлях
  пізніше», а ADR-005 лишив відкритим base path вебзастосунку.
- `mobile-client` — порожній каркас: шаблони, CI і `CLAUDE.md`, коду застосунку немає, UI-стек для
  Expo не обраний. Веб через Expo означав би спершу зібрати мобільний застосунок.
- Бекенд готовий (ADR-005): `/api/v1` на тому самому хості, клієнт тримає транскрипт і щоходу шле всю
  історію, `POST /chat/turn` відповідає SSE.
- Що в коді `server` визначає, як має ходити браузер:
  - CSRF для cookie-запитів, що змінюють стан, перевіряє лише `Origin`. Він має бути присутнім, не
    `null` і дослівно збігатися з origin `PUBLIC_BASE_URL` або записом `CORS_ORIGINS`
    (`check_origin`). Edge-Caddy на кожну відповідь шле `Referrer-Policy: no-referrer`, а з ним
    нативна `<form method=post>` чи `fetch` у режимі `same-origin` / `no-cors` відправляють
    `Origin: null` і отримують 403 `csrf_failed`.
  - Сесійний cookie — httpOnly, SameSite=Lax, `Path=/`. На https він зветься `__Host-liora_session`,
    на http (локальний стек) — `liora_session`. Ставить його сервер після входу. Тимчасовий
    `liora_oauth` (`Path=/api/v1/auth/google`, до 20 хв) зʼявляється, коли людина лише починає вхід.
  - Редирект після входу збирається як origin і шлях `WEB_APP_URL` плюс `next`, а `next` — лише
    відносний шлях цього ж застосунку.
  - Вхід поки за allowlist `AUTH_ALLOWED_EMAILS`: кого в ньому немає, отримує 403 `not_invited`, а
    після Google — редирект з `?auth_error=not_invited` (ADR-005).
- Окреме рішення власника 2026-10-07 — відкрити чат усім, хто має Google-акаунт, з явною згодою.
  Воно вмикається пізніше (фаза 3) окремою зміною в `server`, не цим ADR.

## Decision

- **`/chat/` — друга сторінка тієї ж multi-page збірки Vite у `web-client`** (`chat/index.html`
  поруч з `index.html`). Стек той самий, що в ADR-006: Vite, TypeScript, three.js, self-hosted шрифти.
  Той самий three.js-шар, і куля стоїть у слоті майбутнього 3D-персонажа. UI-фреймворку й нових
  залежностей цей ADR не додає. Окремого app-репо немає. `mobile-client` лишається мобільним
  застосунком (Expo), його UI-стек ще відкритий.
- **Логіка — у `web-client/src/chat/core/*` без фреймворку**: API-клієнт, розбір SSE, стан сесії,
  мапа помилок за `error.code`. Це чистий TypeScript без DOM і three.js, щоб логіку можна було
  перенести в мобілку. Екрани живуть у `src/chat/ui/*`.
- **Як сторінка ходить в API:**
  - лише same-origin `/api/v1`, лише через `fetch()` у режимі за замовчуванням (`cors`),
    з `credentials: 'same-origin'` і `Content-Type: application/json` на кожному JSON-запиті.
    Нативна `<form>` і `fetch` з `mode: 'same-origin'` чи `'no-cors'` не підходять: вони шлють
    `Origin: null` і отримують 403 `csrf_failed`. `EventSource` не підходить з іншої причини: він
    шле лише GET, а `POST /chat/turn` — це POST;
  - стрім ходу читається через `fetch` і `ReadableStream`, коментар `: ping` пропускається, текст
    потрапляє в DOM лише через `textContent`;
  - вхід — top-level перехід на `/api/v1/auth/google/start?next=/chat/`.
- **Cookies.** Сторінка сама cookies не ставить і не читає. Сесійний cookie (`__Host-liora_session`,
  `Path=/`) зʼявляється лише після входу, `liora_oauth` — лише на час входу. Через `Path=/` браузер
  надсилає сесійний cookie і на запити до `/`.
- **Транскрипт живе лише в памʼяті сторінки** (ADR-005: сервер його не зберігає). Ні localStorage,
  ні sessionStorage, ні IndexedDB. Якщо закрити вкладку з незбереженою розмовою, `beforeunload`
  попереджає. У сховищі браузера можуть бути лише ключі вподобань (`liora:motion`, `liora:sky`).

  > Поправка [ADR-013](ADR-013-aurora-art-direction.md) (2026-10-22): до ключів вподобань додано `liora:character` (лише `off`; без ключа персонаж
  > увімкнений). Єдиний writer — `web-client/src/ui/character.ts`.

- **Заголовки ставить власний Caddy `web-client`** (`web-client/deploy/Caddyfile`). Edge-Caddy
  (`devops/caddy/Caddyfile`) лишається як є:
  - CSP одна на весь сайт, і на `/`, і на `/chat/`: `default-src 'self'; script-src 'self';
    style-src 'self'; img-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none';
    base-uri 'none'; form-action 'none'; frame-ancestors 'none'`. `form-action 'none'` узгоджене з
    CSRF: нативна форма й так отримала б 403;

    > Виняток [ADR-014](ADR-014-island-csp.md) (2026-11-02): `/island` і `/island/*` (просторовий острів) мають власні CSP і `Permissions-Policy`; для решти сайту — політика вище дослівно.

  - `Cache-Control: no-store` — лише на `/chat/`. `/` і `/assets/` зберігають кешування з ADR-006
    (`no-cache` і `immutable`);
  - `preview.headers` у `vite.config.ts` дзеркалить CSP, бо e2e у CI ганяються проти `vite preview`.
    `preview.headers` — один набір заголовків на всі відповіді, без привʼязки до шляху. Тому CSP у
    preview збігається з продом, а `no-store` там лягає й на `/` та `/assets/`. Тестам це не шкодить.
- **Лендінг `/` лишається без форм і звернень до API і сам cookies не ставить і не читає.** Після входу
  браузер шле httpOnly-cookie сесії (`Path=/`) і на `/`. Правило ADR-006 тепер стосується лише
  сторінки `/`. Тест: `/` робить 0 запитів на `/api/`.
- **Помилка входу, що повернулася на `/`, переходить у чат.** Якщо flow-cookie `liora_oauth` немає або
  він прострочений, сервер ще не знає `next` і веде на `/?auth_error=state_mismatch` (`next_path = "/"`
  стоїть до `read_flow`). Тому `/`, отримавши `?auth_error=`, сам на клієнті переводить людину на
  `/chat/?auth_error=…` (`location.replace`), без звернень до API. Повідомлення про помилку показує
  вже чат.
- **`WEB_APP_URL` на проді лишається `https://tryliora.duckdns.org`** (голий origin). Редирект — це
  шлях `WEB_APP_URL` плюс `next`, тож `next=/chat/` веде на `/chat/`. Шлях `/chat` у `WEB_APP_URL` дав
  би `/chat/chat/`. Локально `WEB_APP_URL` — `http://localhost:8088`, той самий origin, що в Caddy
  локального стеку (`compose.local.yaml`).
- **Доступ до фази 3 — за запрошенням** (allowlist, ADR-005). Відкритий доступ вмикає окрема зміна в
  `server`: прапорець `AUTH_OPEN_SIGNUP`, за замовчуванням вимкнений, зі своїм записом. Чат показує
  `not_invited` (і 403, і `?auth_error=not_invited`) окремим зрозумілим екраном «доступ поки за
  запрошенням», а не загальною помилкою.
- **Тести живуть у `web-client`.** `chat.spec.ts` з синтетичним SSE через `page.route` іде в CI (той
  самий вхід `e2e-tests`). Новий тег `@stack` ганяється лише локально, проти compose-стеку на
  `http://localhost:8088`, з `POST /api/v1/auth/dev`, 1 воркером і без `@gpu`. Адреса саме
  `localhost`, а не `127.0.0.1`, бо CSRF порівнює origin сторінки з `PUBLIC_BASE_URL` дослівно.
  Ні CI (`vite preview` без API), ні прогін після деплою проти проду (там немає
  `POST /api/v1/auth/dev`: dev-роутер монтується лише з `AUTH_DEV_LOGIN` у `dev`/`test`) тести
  `@stack` не підхоплюють. Це тримають два запобіжники:
  - `scripts/ci-e2e.sh` відкидає обидва теги: `--grep-invert "@gpu|@stack"`;
  - кожен тест `@stack` викликає `test.skip`, якщо не задано `E2E_STACK=1`. Тож «повний набір після
    деплою проти проду (`E2E_BASE_URL`)» з ADR-006 тепер іде без `@stack`.

  Локальний запуск `@stack`:
  `E2E_STACK=1 E2E_BASE_URL=http://localhost:8088 npx playwright test --grep @stack --grep-invert @gpu --workers=1`.

## Consequences

- (+) Чат і лендінг мають один візуал, один three.js-шар і одну збірку. Клік по кулі — звичайне
  посилання на `/chat/`. 3D-персонаж згодом стає в слот сцени чату (`GLTFLoader`, ADR-006).
- (+) Веб-чат зʼявляється приблизно за тиждень, а не за 2–3, і не чекає на стек мобілки.
- (+) Нового сервісу, контейнера чи маршруту в edge-Caddy немає: `/chat/` їде звичайним
  `deploy.sh web-client` (ADR-004).
- (−) Екрани чату для мобілки пишуться окремо, спільна лише логіка `src/chat/core`. Поки
  `mobile-client` порожній, `core` живе в `web-client`. Як його ділити (пакет чи копія), вирішимо
  разом зі стеком мобілки.
- (−) Повернення до Expo for web для вебу означає переписати веб-екрани чату.
- (−) `web-client` більше не «статика без API»: після входу є cookies, сторінка ходить у `/api/v1` і
  тримає в памʼяті чутливий транскрипт. Мітигація: CSP і `no-store` на `/chat/`, тест «у сховищі лише
  дозволені ключі», `/` без звернень до API.
- (−) Лендінг теж отримує строгу CSP, тож усе, що вона може зачепити, перевіряємо в `web-client`
  разом із чатом. Наприклад, запис `probe.style.cssText` у `src/gl/scene.ts:503`
  (`web-client@24c685a`) переводимо на `style.setProperty`.
- (−) Текст футера лендінгу «Ця сторінка не використовує файли cookie й аналітику»
  (`web-client@24c685a`, `index.html:551`) після входу стає неточним: браузер шле на `/` cookie сесії.
  Текст міняємо в тому самому PR `web-client`, що додає чат.
- (−) `@stack` ганяється лише локально (бюджет хвилин Actions), тож поломку інтеграції з живим API CI
  не зловить. У CI — лише моки SSE.

## Alternatives considered

- **Expo for web зараз (рішення 2026-10-05)** — rejected: 2–3 тижні замість ~1, бо `mobile-client`
  порожній і UI-стек не обраний; 3D-персонаж через `expo-gl` / react-three-fiber складніший;
  візуальної єдності з лендінгом (Vite + three.js) досягти важче.
- **Окреме репо для вебзастосунку** — rejected: немає спільного коду ні з лендінгом (сцена, шрифти,
  кольори), ні з мобілкою. До того ж це ще один репо зі своїм CI, деплоєм і секретами.

## Sources

- Рішення власника 2026-10-07 (журнал рішень): «/chat/ у web-client»; відкритий доступ — окремо, у
  фазі 3. Рішення 2026-10-05 «веб = Expo for web» тепер superseded.
- `server` @ `64b768b`:
  - `app/auth/deps.py:28` (`UNSAFE_METHODS`: CSRF лише для POST, PUT, PATCH, DELETE) і
    `app/auth/deps.py:46` (`check_origin`: `Origin` обовʼязковий, не `null`, з `allowed_origins`);
  - `app/config.py:131-133` (`__Host-liora_session` лише на https) і `app/config.py:144-146`
    (`allowed_origins` = origin `PUBLIC_BASE_URL` + `CORS_ORIGINS`);
  - `app/api/auth.py:45-54` (сесійний cookie, `Path=/`);
  - `app/api/auth.py:39,108-116` (`liora_oauth`: `path=_FLOW_PATH` = `/api/v1/auth/google`,
    `max_age=FLOW_TTL_S * 2`) і `app/auth/google.py:25-26` (`FLOW_COOKIE = "liora_oauth"`,
    `FLOW_TTL_S = 600`, тобто `max_age` 1200 с);
  - `app/api/auth.py:130-133` (`next_path = "/"` до `read_flow`) і `app/auth/google.py:120-122`
    (без flow-cookie — `state_mismatch`);
  - `app/main.py:170-171` (dev-роутер лише з `dev_login_enabled`);
  - `app/auth/redirect.py:21-32` (редирект = шлях `WEB_APP_URL` + `next`).
- `devops/caddy/Caddyfile:31` — `Referrer-Policy "no-referrer"` на кожній відповіді.
- `web-client` @ `24c685a`:
  - `vite.config.ts` — поки одна сторінка (`index.html`); `assetsInlineLimit: 0` уже розрахований на
    строгу CSP;
  - `scripts/ci-e2e.sh:9` — у CI зараз `--grep-invert @gpu`;
  - `index.html:551` — футер про cookies; `src/gl/scene.ts:503` — `probe.style.cssText`.
- Vite 8.3.3, `node_modules/vite/dist/node/index.d.ts:878` і `:2019` — `PreviewOptions` бере
  `headers?: OutgoingHttpHeaders` з `CommonServerOptions`: один набір, без привʼязки до шляху.
- `mobile-client` — лише каркас (`6255f1b chore: bootstrap mobile-client repository skeleton`).
