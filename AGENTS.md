# Guide for coding agents

A home edition of _På spåret_: one laptop, one TV, one host and up to ten phones. See
[README.md](README.md) for what it does and how to run it.

## Commands

Use mise. It provides the pinned Python, Node, uv and pnpm, so don't install tools globally.

- `mise run test`: seconds. Run it after every backend change.
- `mise run lint`: run it before you finish. `mise run format` fixes most of it.
- `mise run e2e`: a minute or two, needs Docker. Run it after changes to a screen or the protocol.
  A single test: `mise run e2e -- --grep "brake"`.
- `mise run dev`: live reload, with data in `.data/`.

## Map

| Where                            | What                                                           |
| -------------------------------- | -------------------------------------------------------------- |
| `backend/src/sparet/engine.py`   | The rules, as a state machine. No I/O and no async.            |
| `backend/src/sparet/views.py`    | What each kind of screen is allowed to see                     |
| `backend/src/sparet/hub.py`      | The running game, WebSockets, actions and the question timer   |
| `backend/src/sparet/main.py`     | HTTP endpoints, login and static files                         |
| `backend/src/sparet/models.py`   | Game content, as saved and exported                            |
| `backend/src/sparet/matching.py` | Suggests whether a typed answer is right                       |
| `frontend/src/{tv,play,host}/`   | The three screens, loaded separately                           |
| `frontend/src/lib/types.ts`      | TypeScript copy of the views and the content. Keep it in step. |
| `e2e/tests/night.ts`             | Helpers that play a whole game night                           |
| `scripts/make_horns.py`          | Makes the teams' horns. Listed in `HORNS` in `engine.py`.      |
| `scripts/sample/`                | Sources for the sample game's pictures and melodies            |

## How it works

- The server owns the state. Every change goes through a method on `Live`, is saved to SQLite and
  then sent as a complete view to every screen. There are no partial updates.
- Screens connect to `/ws`, say who they are in the first message and then send actions:
  `{id, action, ...}`. Each gets a reply with `error` set or null.
- A round goes `intro`, `clue`/`braked` or `question`, then `judging`, `reveal`, `scores`.
- Clues and questions have a `deadline`. When it passes, `Hub` calls `next` as if the host had. A brake
  stops the clue's clock and keeps what was left in `time_left`.
- Music questions with `same_song` belong to the question before them. `QuizRound.groups` puts them
  together, and each group is one step: asked, answered, judged and revealed at once.

## Rules that must hold

1. **No secrets before the reveal.** Answers, coming clues and other teams' guesses must not be in the
   data sent to the TV or phones, even if they aren't drawn. Build views up from nothing in
   `views.py`, and never filter down the full state. `tests/test_views.py` guards this.
2. **The server decides who braked first.** That depends on the engine being synchronous and on the
   server running as one process. Don't add workers or `await` inside the engine.
3. **`next` carries the `step` it was pressed on**, so a double click never skips a clue. The same goes
   for answers.
4. **The host has the last word.** Matching only suggests. Scores are calculated from the verdicts, not
   stored, so a verdict can be changed after the reveal.
5. **No Spotify API or SDK.** Their developer policy forbids quiz games. Plain links only.
6. **It works on plain HTTP and without internet.** Phones open `http://192.168.…`, where browsers turn
   off features such as `crypto.randomUUID` and the clipboard. Bundle fonts and other files.
7. **Nothing borrowed from SVT or other rights holders:** no logos, music, pictures or questions.
8. Saved games must keep loading. Give new fields in `models.py` and `engine.py` a default.

## Conventions

- Everything the players and host see is in Swedish: short, warm, no jargon. Code, comments, tests,
  docs, logs and terminal output are in English.
- Errors meant for people are raised as `GameError` or `MediaError` with a Swedish message.
- On the TV, sizes are in `rem`, which scales with the screen. Check that ten teams fit.
- In Playwright, find things by role and label. Use `data-testid` only where there is no good label.

## Adding a kind of round

1. Add a model and its checks in `models.py`, then rules in `engine.py` and views in `views.py`.
2. Add the types, a label in `lib/labels.ts`, the three screens and the editor.
3. Test the rules in `test_engine.py`, secrecy in `test_views.py` and one full round in `e2e/`.

The map game, where teams place a pin, is the most wanted one.

## Adding a theme

Add its name to `Game.theme` in `models.py`, to `Theme` in `lib/types.ts` and to `THEMES` in
`lib/labels.ts`, and describe it in `tv/themes.ts`. Effects must not show before the reveal who was right.

## Versions to keep in step

- Python, Node, uv and pnpm: `mise.toml`, `Dockerfile`, `e2e/Dockerfile` and `package.json`.
- Playwright: `e2e/package.json` and the image in `e2e/Dockerfile`.
