# På spåret hemma

A quiz night at home in the style of the Swedish TV show _På spåret_: a train rolls towards an
unknown city, the clues get easier, the points drop, and the first team to pull the brake gets to
answer.

It runs on one laptop. The TV shows the game, each team plays on a phone, and the host runs the
evening from a view of their own. The game itself is in Swedish.

> A hobby project for private use, not connected to SVT. All artwork, sounds and sample questions
> were made for this project.

## Play

You need [Docker](https://docs.docker.com/get-docker/). With [mise](https://mise.jdx.dev/) installed:

```bash
mise run up
```

It prints the addresses and the host code (_värdkod_ on the login page).

| Screen | Address                      | Who                          |
| ------ | ---------------------------- | ---------------------------- |
| Host   | `http://127.0.0.1:8000/host` | You. Log in with the code.   |
| TV     | `http://127.0.0.1:8000/tv`   | Everyone. No answers here.   |
| Phones | the QR code on the TV        | One phone per team, up to 10 |

Without mise, `docker compose up --build` works too. The host code is then in the log, and you enter
the laptop's Wi-Fi address in the host view under _Anslutning_ to get a QR code.

### Before the guests arrive

1. Connect the TV as an **extended** display. A mirrored one shows the host's answers to everybody.
2. Open the TV view there and press _Starta tv-vyn med ljud_. Browsers play no sound before a click.
3. Connect the phones to the same Wi-Fi as the laptop. Guest networks often block devices from
   reaching each other, so try one phone first.
4. Allow incoming connections if the laptop's firewall asks.

Everything is saved as you play. If the laptop restarts mid-game, start it again and carry on.

### The rounds

| Round        | How it works                                                                   |
| ------------ | ------------------------------------------------------------------------------ |
| **Resa**     | Find the city. Clues for 10, 8, 6, 4 and 2 points. One answer per team.        |
| **Frågor**   | Everybody answers on their phone, with or without a timer.                     |
| **Musik**    | Like _Frågor_, with a Spotify link, your own sound file or a note to yourself. |
| **Vem där?** | Find the person. Up to five clues with text, a picture or both.                |

In _Resa_ and _Vem där?_ each clue lasts 120 seconds, and then the train moves on by itself. The clock
stops while a team that has braked is answering. Change the time for a round in the editor under _Tid
per ledtråd_, or set it to 0 for no limit. The host can always move on earlier.

The clock for a question in _Frågor_ and _Musik_ starts as soon as the question is shown.

The app suggests which answers are right and forgives small typos. The host decides.

_Provresan_ is a sample game with every kind of round. Make your own under _Mina spel_, and use
_Exportera_ and _Importera_ to back up a game or move it to another computer.

Each team chooses a horn on their phone in the lobby or between rounds. The TV plays it when they pull
the brake, so you can hear who it was. If nobody gets the answer right, a sad trombone plays.

### Themes

Choose a theme for the game in the editor, under _Tema_. It changes how the TV looks and sounds, never
the rules. _Nyår_ is a starry winter night: rockets when a team gets the city or person right, one that
fizzles out when nobody does, and a finale at the end. Start the game again after changing the theme.

### Music from Spotify

Paste a link to a track. During the game, _Öppna i Spotify_ opens it in the Spotify app on the device
where you press it. You start and pause the music yourself, so keep the Spotify window away from the
TV: it shows the title.

A song can have up to five questions, for example title and artist: press _Lägg till delfråga_ in the
editor. They are shown, answered and revealed together, and each gives its own points.

It is only a link. Spotify's [developer policy](https://developer.spotify.com/policy) doesn't allow
quiz games to use its API, so don't add an integration without written approval from them.

### Settings

Optional. Copy `.env.example` to `.env`.

| Variable     | Meaning                                                                 |
| ------------ | ----------------------------------------------------------------------- |
| `HOST_PIN`   | Your own host code. Otherwise one is generated the first time and kept. |
| `PUBLIC_URL` | The address for the phones. `mise run up` finds it by itself.           |
| `PORT`       | The port on the laptop, 8000 by default.                                |

`mise run down` stops the game and keeps your data. It lives in the Docker volume `pa-sparet_data`.

The game is meant for a home network. It has no HTTPS, so don't put it on the internet as it is.

## Develop

```bash
mise install
```

```bash
mise run setup
```

| Command           | What it does                                                            |
| ----------------- | ----------------------------------------------------------------------- |
| `mise run dev`    | Live reload on <http://127.0.0.1:5183>. The host code is in the output. |
| `mise run test`   | Fast tests of rules, secrecy, storage and the API                       |
| `mise run e2e`    | Plays the real container in Chromium and WebKit with Playwright         |
| `mise run lint`   | Formatting, lint rules and types                                        |
| `mise run format` | Formats everything                                                      |

Pass arguments to Playwright after `--`, for example `mise run e2e -- --grep brake`. The report ends
up in `e2e/playwright-report`.

The backend is Python with FastAPI and SQLite, and the frontend is Svelte with TypeScript. How it
fits together is described in [AGENTS.md](AGENTS.md).
