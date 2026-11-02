# ADR-014: Власна CSP для просторового острова на `/island/`

## Status

Proposed — 2026-11-02. Стане Accepted після merge (devops#58). Це свідомий виняток із правила
[ADR-007](ADR-007-web-chat-in-web-client.md) «CSP одна на весь сайт». Решта сайту лишається на
політиці ADR-007 дослівно, а в самому ADR-007 є позначка «Виняток ADR-014». Реалізація вже на
проді: web-client#50 (squash `5f18f92`), заголовки перевірено `curl` проти проду 2026-11-02. Цей
ADR фіксує рішення, його межі й умови перегляду; нової зміни коду він не вносить.

## Context

- Просторовий острів — окремий застосунок Vite + TypeScript + three.js r186 у
  `web-client/spatial-island-local/` зі своїм `package-lock.json`: пʼять 3D-локацій на скролі і
  демо-розмова, що живе лише в браузері. Це демо, а не частина продукту: без входу, без звернень до
  API, без сховища браузера й cookies (у `src` немає `fetch`, XHR, WebSocket, EventSource,
  `localStorage`, `sessionStorage`, IndexedDB чи `document.cookie`).
- web-client#50 збирає острів в окремому стейджі Docker (`ISLAND_BASE=/island/`) і кладе його в
  `/srv/island` того самого образу `caddy:2`, що віддає `/` і `/chat/`. Edge-Caddy
  (`devops/caddy/Caddyfile`) CSP не ставить і окремого маршруту для острова не має: `/island/*`
  потрапляє в загальний `handle` → `web-client:8080`, як лендинг.
- Політика ADR-007 острів не пускає:
  - компаньйон — GLB з обовʼязковим `EXT_meshopt_compression` (`extensionsRequired`). Його декодує
    `MeshoptDecoder` з three.js через `WebAssembly.instantiate`, а `script-src 'self'` без
    `'wasm-unsafe-eval'` компіляцію WebAssembly блокує;
  - текстура WebP вшита в GLB (`EXT_texture_webp`, bufferView). `GLTFLoader` робить з неї `blob:` URL
    і читає його через `ImageBitmapLoader` → `fetch()` (`connect-src`), а в Safari < 17 і
    Firefox < 98 — через `<img>` (`img-src`). Той самий `img-src blob:` потрібен процедурній плитці
    зерна (`url(blob:…)` у CSS-змінній): `data:` URI політика не пускає;
  - голосове введення в демо-розмові просить мікрофон (`getUserMedia`), а `Permissions-Policy` сайту
    має `microphone=()`.
- ADR-007 тримає одну політику на `/` і `/chat/`, бо чат має сесійний cookie, ходить у `/api/v1` і
  тримає в памʼяті чутливий транскрипт. Будь-яке послаблення спільної політики лягло б і на чат.

## Decision

- **`/island` і `/island/*` мають власні CSP і `Permissions-Policy`, решта сайту — політику ADR-007
  дослівно.** Обидві ставить власний Caddy `web-client` (`deploy/Caddyfile`) двома matcher-ами, що
  не перетинаються: `@site` = `not path /island /island/*` і `@island` = `path /island /island/*`.
  Тож кожна відповідь, зокрема 308 з `/island` на `/island/`, отримує рівно одну політику.
- CSP острова:
  `default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; img-src 'self' blob:;
  font-src 'self'; connect-src 'self' blob:; media-src 'self' blob:; object-src 'none'; base-uri 'none';
  form-action 'none'; frame-ancestors 'none'`.
- `Permissions-Policy` острова: `camera=(), microphone=(self), geolocation=(), payment=(), usb=()`.
  На сайті — те саме, але `microphone=()`.
- Кожне послаблення відносно ADR-007 і хто ним користується (web-client @ `5f18f92`):
  - `script-src 'wasm-unsafe-eval'` дозволяє лише компіляцію WebAssembly; `eval`, `new Function` та
    inline-скрипти, як і раніше, заборонені. Користувач — декодер meshopt
    (`src/gl/companion.ts:3`, `:314`). Він працює в головному потоці, без `useWorkers()`;
  - `connect-src blob:` — основний шлях текстури GLB: `URL.createObjectURL` у `GLTFLoader`, далі
    `fetch()` в `ImageBitmapLoader`;
  - `img-src blob:` — фолбек `TextureLoader` для тієї ж текстури (Safari < 17, Firefox < 98) і
    плитка зерна (`src/main.ts:85-93`);
  - `media-src 'self' blob:` — запас під локальне аудіо, **споживача в коді немає**. Фоновий звук
    острова — осцилятори Web Audio (`src/ui/sound.ts`), мікрофон іде як `MediaStream` в
    `AudioContext` (`src/ui/voice.ts`). Жоден із цих шляхів `media-src` не контролює: директива
    стосується лише завантаження за URL в `<audio>` і `<video>`. Відносно `default-src 'self'` вона
    додає тільки `blob:`;
  - `microphone=(self)` — голосове введення в демо-розмові (`src/ui/voice.ts`). Мікрофон вмикається
    лише натисканням кнопки, і браузер однаково питає дозвіл. Камера, геолокація, платежі й USB
    заборонені, як на сайті.
- **Межі винятку** — усе інше як в ADR-007:
  - без inline-скриптів і стилів, без `data:` і `'unsafe-eval'`, без сторонніх джерел: усі джерела
    `'self'` (плюс `blob:` вище). `object-src`, `base-uri`, `form-action`, `frame-ancestors` —
    `'none'`. Vite збирає острів з `assetsInlineLimit: 0`;
  - острів не звертається до API. Це властивість коду острова, а не CSP: `connect-src 'self'`
    пускає й same-origin `/api/v1`. Тому будь-яке звернення острова до API переглядає цей ADR
    (нижче), а не проходить як дрібна зміна;
  - edge-Caddy для острова нічого не змінює: HSTS, `X-Content-Type-Options: nosniff` і
    `Referrer-Policy: no-referrer` ті самі, що для сайту;
  - `preview.headers` у `spatial-island-local/vite.config.ts` дзеркалить CSP острова для
    локального `vite preview`, як `vite.config.ts` сайту за ADR-007.
- Кешування — за ADR-006: `/island/assets/*` (з відбитком Vite) — `immutable`, решта острова —
  `no-cache`.

## Consequences

- (+) Лендинг і чат зберігають політику ADR-007 байт у байт: `curl` на `/` 2026-11-02 показує ту
  саму CSP і `microphone=()`.
- (+) Модель острова — 0,6 MB (622 356 байт). Нового сервісу, контейнера чи маршруту на edge немає:
  острів їде звичайним `deploy.sh web-client` (ADR-004).
- (−) Дві політики замість однієї. Кожна зміна CSP сайту тепер окремо вирішує, чи стосується вона
  острова, а matcher-и `@site` і `@island` мусять і далі не перетинатися.
- (−) **Острів відповідає й на `app.*`**: `https://app.tryliora.duckdns.org/island/` дає 200 з CSP
  острова (`curl` 2026-11-02). Блок `app.{$SITE_ADDRESS}` в edge-Caddy проксіює в `web-client:8080`
  усе, крім `/api/*` і `/chat*` (`/` переписує на `/chat/index.html`). Там острів ділить origin із
  чатом: сесійний cookie (`__Host-liora_session`, `Path=/`) іде і на `/island/`, а
  `connect-src 'self'` пускає `/api/v1`. Самі послаблення (`'wasm-unsafe-eval'`, `blob:`) XSS не
  відкривають, але межу «без API» на `app.*` тримає лише код острова. Пропонована мітигація (ще не
  зроблена) — окрема зміна в `devops/caddy/Caddyfile`: у блоці `app.*` переводити `/island*` на
  основний хост через 308, дзеркально до `/chat*`.
- (−) У Chromium голосове введення йде через `webkitSpeechRecognition`, а він шле аудіо на сервіс
  розпізнавання постачальника браузера. Запит робить браузер, а не сторінка, тож CSP цього не
  контролює. «Без сторонніх джерел» стосується запитів сторінки, а не цього каналу. Острів
  попереджає про це при вмиканні («Розпізнавання може використовувати сервіс браузера; аудіо на
  сервер Liora не надсилається»), мікрофон вмикається лише натисканням.
- (−) `media-src blob:` поки не має споживача — це зайве послаблення, доки директиву не звужено до
  `'self'` (або не прибрано) окремою зміною web-client.
- (−) `preview.headers` острова розходяться з продом: у `Permissions-Policy` немає `usb=()`, хоча
  коментар у `deploy/Caddyfile` називає їх дзеркалом. Виправить окрема зміна web-client (ще не
  зроблена): додати `, usb=()` у `preview.headers` `spatial-island-local/vite.config.ts`.

## Alternatives considered

- **Одна послаблена політика на весь сайт** — rejected: `'wasm-unsafe-eval'`, `blob:` і мікрофон
  потрібні лише демо, а лягли б і на лендинг, і на чат із сесією й транскриптом.
- **GLB без meshopt** — rejected: геометрія моделі важить 1 372 624 байти без стиснення проти
  502 360 зі стисненням (сума 10 bufferViews `EXT_meshopt_compression` у GLB), тобто вся модель —
  ~1,5 MB замість 0,6 MB, у 2,4 раза більша. Решту скорочення з 16 MB (зменшення сітки з 1,99 млн до
  60 тис. трикутників і WebP, web-client#50) meshopt не дає, тож його вклад скромніший, ніж
  «16 → 0,6 MB». А `'wasm-unsafe-eval'` дозволяє лише WebAssembly, не `eval` JS. Якщо колись треба
  буде прибрати `'wasm-unsafe-eval'`, найдешевший шлях — перепакувати GLB без
  `EXT_meshopt_compression`. `blob:` (текстура, вшита в GLB, і плитка зерна) і `microphone=(self)`
  при цьому лишаються, тож виняток як такий не зникає.
  **Draco** замість meshopt нічого не спрощує: `DRACOLoader` декодує у воркері з `blob:` URL
  (`worker-src blob:`), а WASM-декодер потребує ще й `'wasm-unsafe-eval'`.
- **Окремий піддомен або контейнер для острова** — rejected зараз: ще один блок і сертифікат на
  edge, сервіс у compose й деплой заради демо-сторінки. Перевага — власний origin без сесійного
  cookie й без `/api` поруч. Це розвʼязало б і проблему `app.*` вище, тому варіант стоїть першим,
  якщо острів вийде зі стадії демо.

## Умови перегляду

Переглядаємо цей ADR (і повертаємо острів під політику ADR-007 або виносимо на окремий origin), якщо:

- острів отримає доступ до API, вхід, акаунти або будь-які дані людини поза памʼяттю сторінки;
- зʼявиться сторонній контент (CDN, шрифти, аналітика, вбудовування) або нове послаблення. Наприклад,
  `MeshoptDecoder.useWorkers()` створює воркер з `blob:` URL і потребуватиме `worker-src blob:`;
- острів вийде зі стадії демо: стане частиною продукту, а не окремою сторінкою-показом.

## Поправки до чинних ADR

- **ADR-007, «Заголовки ставить власний Caddy `web-client`»:** «CSP одна на весь сайт» — виняток:
  `/island` і `/island/*` мають власні CSP і `Permissions-Policy` (позначка «Виняток ADR-014» у
  тексті ADR-007). Для `/` і `/chat/` правило не змінюється.

## Sources

- devops#58; web-client#50, squash `5f18f92`:
  - `deploy/Caddyfile` — matcher-и `@site` і `@island`, кешування `/island/assets/*`;
  - `Dockerfile` — стейдж `island`, `ISLAND_BASE=/island/`, `COPY --from=island … /srv/island`;
  - `spatial-island-local/src/gl/companion.ts:3`, `:314` (`MeshoptDecoder`, без `useWorkers`);
    `src/main.ts:85-93` (плитка зерна, `URL.createObjectURL`); `src/ui/voice.ts` (`getUserMedia`,
    `webkitSpeechRecognition`, повідомлення про сервіс браузера); `src/ui/sound.ts` (осцилятори
    Web Audio); `vite.config.ts` (`preview.headers`, `assetsInlineLimit: 0`);
  - `spatial-island-local/public/models/companion.glb` — 622 356 байт; `extensionsRequired`:
    `EXT_meshopt_compression`, `EXT_texture_webp`, `KHR_mesh_quantization`; 10 bufferViews meshopt —
    502 360 байт стиснено, 1 372 624 після декодування (`byteStride × count`).
- three 0.186.1: `examples/jsm/libs/meshopt_decoder.module.js:30` (`WebAssembly.instantiate`) і
  `:114` (воркери з `blob:`); `examples/jsm/loaders/GLTFLoader.js:2654` (фолбек на `TextureLoader`) і
  `:3368` (`URL.createObjectURL`); `src/loaders/ImageBitmapLoader.js:173` (`fetch`);
  `examples/jsm/loaders/DRACOLoader.js:426` (воркер з `blob:`).
- MDN, [Using the Web Speech API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API):
  «By default, using speech recognition on a web page involves a server-based recognition engine.
  Your audio is sent to a web service for recognition processing». Тобто типово розпізнавання
  серверне. Острів не ставить `processLocally = true` (`git grep processLocally` по
  `spatial-island-local/src` @ `5f18f92` нічого не знаходить).
- `devops/caddy/Caddyfile` @ `1a89cca` — блоки `app.{$SITE_ADDRESS}` і `{$SITE_ADDRESS}`, CSP не ставить.
- `curl -sD-` проти проду, 2026-11-02: `/` — CSP ADR-007 і `microphone=()`; `/island/` і `/island`
  (308 → `/island/`) — CSP острова і `microphone=(self)`; `https://app.tryliora.duckdns.org/island/` —
  200 з CSP острова.
