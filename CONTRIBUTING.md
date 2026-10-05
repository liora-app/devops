# Як вносити зміни

Правила єдині для всіх репо організації `liora-app`: `devops`, `server`, `web-client`,
`mobile-client`, `desktop-client`, `tests` ([ADR-003](docs/adr/ADR-003-org-and-repos.md)). Цей файл — канонічний;
в інших репо README посилається сюди.

## Потік роботи

1. **Issue** — кожна задача починається з issue (форма: bug / feature / task).
   Issue відкривай у тому репо, де буде зміна. Issue з форми сам потрапляє на дошку організації
   «Liora»; розбери його в **Backlog** або **Todo** і постав Priority / Size.
   Зміна на кілька репо (наприклад API + UI) — один issue, по PR у кожному репо з `Refs <org>/<repo>#N`.
2. **Гілка** від свіжого `main`:

   ```
   <type>/<issue>-<short-slug>
   ```

   `feat/12-chat-history`, `fix/31-empty-session-crash`, `docs/7-adr-stack`, `chore/4-ci-cache`.
   Типи — ті самі, що в комітах (нижче).
3. **Коміти** — [Conventional Commits](https://www.conventionalcommits.org/):

   ```
   type(scope): subject
   ```

   Типи: `feat`, `fix`, `docs`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`, `style`.
   Scope — необовʼязковий, але бажаний (`feat(chat): …`). Subject — наказовий спосіб, без крапки.
   Перевіряє локальний `commit-msg` хук.
4. **PR** у `main` за шаблоном (Summary / Why / How to verify). Назва PR — теж Conventional
   Commits: вона стає комітом після squash-merge (перевіряє `PR title` workflow).
   Незавершений PR — префікс `[WIP]` у назві (draft PR недоступні на free private репо).
5. **Merge** — тільки **Squash and merge**, коли CI зелений. Гілка видаляється автоматично.

## Дошка (GitHub Projects)

| Колонка | Що означає |
|---|---|
| Backlog | Записано, ще не взято в план |
| Todo | Заплановано на поточний спринт |
| In Progress | Хтось працює, є гілка |
| In Review | Відкритий PR, чекає на ревʼю / CI |
| Done | Змерджено або закрито |

Поля: **Priority** (P0 — горить, P1 — цей спринт, P2 — колись), **Size** (XS–XL),
**Sprint** (ітерація 1 тиждень, з понеділка).

## Захист `main`

На free-плані у private-репо немає branch protection, тому захист — на боці процесу:

- локальний хук `no-commit-to-branch` не дає комітити в `main`;
- CI (`checks / pre-commit + gitleaks`, `PR title`) запускається на кожному PR — спільний для
  всіх репо, живе в `devops/.github/workflows/reusable-*.yml`;
- мерджимо тільки зелені PR.

## Секрети

- Секрети — тільки в `.env` (gitignored). Шаблон зі всіма змінними — `.env.example`
  (зʼявляється з першою змінною); нова змінна документується в тому ж PR, що її вводить,
  значення — плейсхолдер `REPLACE_ME`.
- `gitleaks` перевіряє staged-зміни локально та всю історію в CI.

## Рішення

Усе, що змінює архітектуру, стек або домовленості з цього файлу — новий ADR у
[`docs/adr/`](docs/adr/README.md) у тому ж PR.
