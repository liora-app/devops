# ADR-007: Веб-чат з AI — сторінка `/chat/` у `web-client` (Vite + TypeScript + three.js)

## Status

Proposed — 2026-10-07. Стане Accepted після merge. Замінює рішення власника від 2026-10-05
«веб = Expo for web з коду мобілки» (журнал рішень). Поправляє [ADR-003](ADR-003-org-and-repos.md),
[ADR-005](ADR-005-backend-stack.md) (open item про base path) і [ADR-006](ADR-006-web-landing.md).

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
    з `credentials: 'same-origin'` і `Content-Type: application/json` на кожному JSON-запиті. Ніяких
    нативних `<form>`, `EventSource` (він не вміє POST) і `mode: 'same-origin'`, бо в них
    `Origin: null` і 403 `csrf_failed`;
  - стрім ходу читається через `fetch` і `ReadableStream`, коментар `: ping` пропускається, текст
    потрапляє в DOM лише через `textContent`;
  - вхід — top-level перехід на `/api/v1/auth/google/start?next=/chat/`.
- **Cookies.** Сторінка сама cookies не ставить і не читає. Сесійний cookie (`__Host-liora_session`,
  `Path=/`) зʼявляється лише після входу, `liora_oauth` — лише на час входу. Через `Path=/` браузер
  надсилає сесійний cookie і на запити до `/`.
- **Транскрипт живе лише в памʼяті сторінки** (ADR-005: сервер його не зберігає). Ні localStorage,
  ні sessionStorage, ні IndexedDB. Якщо закрити вкладку з незбереженою розмовою, `beforeunload`
  попереджає. У сховищі браузера можуть бути лише ключі вподобань (`liora:motion`, `liora:sky`).
- **Заголовки `/chat/` ставить власний Caddy `web-client`** (`web-client/deploy/Caddyfile`).
  Edge-Caddy (`devops/caddy/Caddyfile`) лишається як є:
  - `Cache-Control: no-store`;
  - CSP: `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self';
    font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`.
    `form-action 'none'` узгоджене з CSRF: нативна форма й так отримала б 403;
  - ці самі заголовки дзеркалить `preview.headers` у `vite.config.ts`, бо e2e у CI ганяються проти
    `vite preview`.
- **Лендінг `/` лишається без форм, cookies і звернень до API.** Правило ADR-006 тепер стосується
  лише сторінки `/`. Тест: `/` робить 0 запитів на `/api/`.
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
  - `app/auth/deps.py:46` (`check_origin`: `Origin` обовʼязковий, не `null`, з `allowed_origins`);
  - `app/config.py:131-133` (`__Host-liora_session` лише на https) і `app/config.py:144-146`
    (`allowed_origins` = origin `PUBLIC_BASE_URL` + `CORS_ORIGINS`);
  - `app/api/auth.py:42-50` (сесійний cookie, `Path=/`) і `app/api/auth.py:39,121-122` (`liora_oauth`,
    `Path=/api/v1/auth/google`, `max_age` 1200 с);
  - `app/auth/redirect.py:21-32` (редирект = шлях `WEB_APP_URL` + `next`).
- `devops/caddy/Caddyfile:31` — `Referrer-Policy "no-referrer"` на кожній відповіді.
- `web-client/vite.config.ts` — поки одна сторінка (`index.html`); `assetsInlineLimit: 0` уже
  розрахований на строгу CSP.
- `mobile-client` — лише каркас (`6255f1b chore: bootstrap mobile-client repository skeleton`).
