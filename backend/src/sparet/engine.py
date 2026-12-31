"""The rules of the game.

`Live` is the whole state of one game night. Every function here is synchronous and free
of I/O. The server runs them one at a time on the event loop, which is what makes
"who braked first" well defined.
"""

import secrets
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from .matching import suggest
from .models import Game, JourneyRound, Question, QuizRound, game_problems, new_id

MAX_TEAMS = 10
MAX_NAME = 24
MAX_ANSWER = 120

Phase = Literal[
    "lobby",  # teams join
    "intro",  # round title on the TV
    "clue",  # journey: the train rolls, anyone may brake
    "braked",  # journey: one team is typing its answer
    "question",  # quiz: all teams answer
    "judging",  # the host checks the answers
    "reveal",  # right answer and points on the TV
    "scores",  # scoreboard between rounds
    "finished",
]


# The sounds are in frontend/src/tv/horns, made by scripts/make_horns.py.
HORNS = ("deep", "blasts", "whistle", "ahooga", "toy", "trombone")


class GameError(Exception):
    """Something the player or host can't do right now. The message is shown to them."""


class Team(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str
    color: int
    token_hash: str | None = None
    horn: str = HORNS[0]  # what the TV plays when they brake


class Attempt(BaseModel):
    text: str
    points: int
    suggestion: bool
    verdict: bool | None = None

    @property
    def correct(self) -> bool:
        return self.suggestion if self.verdict is None else self.verdict


class Adjustment(BaseModel):
    team_id: str
    points: int
    reason: str = ""


class Live(BaseModel):
    id: str = Field(default_factory=new_id)
    pin: str = Field(default_factory=lambda: f"{secrets.randbelow(9000) + 1000}")
    game: Game
    teams: list[Team] = []
    phase: Phase = "lobby"
    round: int = 0
    item: int = 0  # question in a quiz round, the first of those asked together
    clue: int = 0  # clue in a journey round
    braked: str | None = None
    deadline: float | None = None  # epoch seconds
    time_left: float | None = None  # what remained on the clue's clock when a team braked
    results: dict[str, dict[str, Attempt]] = {}
    revealed: list[str] = []
    adjustments: list[Adjustment] = []
    audio_run: int | None = None  # changes every time the clip is (re)started
    audio_count: int = 0
    base_url: str | None = None

    @field_validator("phase", mode="before")
    @classmethod
    def _without_ready(cls, phase: Any) -> Any:
        """Earlier versions showed a question before opening it. Going on opens it."""
        return "intro" if phase == "ready" else phase

    # --- reading -------------------------------------------------------------------

    @property
    def current_round(self) -> JourneyRound | QuizRound:
        return self.game.rounds[self.round]

    @property
    def items(self) -> list[int]:
        """The questions asked now: several when they are about the same song."""
        round_ = self.current_round
        if isinstance(round_, JourneyRound):
            return [0]
        return next(group for group in round_.groups() if self.item in group)

    @property
    def current_question(self) -> Question | None:
        """The first question asked now, which holds the music and the time limit."""
        round_ = self.current_round
        return round_.questions[self.items[0]] if isinstance(round_, QuizRound) else None

    def key(self, item: int) -> str:
        return f"{self.round}:{item}"

    @property
    def step(self) -> str:
        """Names the current step, so a double click on "next" only moves one step."""
        return f"{self.id}:{self.phase}:{self.round}:{self.item}:{self.clue}"

    @property
    def attempts(self) -> list[dict[str, Attempt]]:
        """The teams' answers to each question asked now. Blank ones are left out."""
        return [self.results.get(self.key(item), {}) for item in self.items]

    def answered(self, team_id: str) -> bool:
        return any(team_id in attempts for attempts in self.attempts)

    def team(self, team_id: str) -> Team:
        for team in self.teams:
            if team.id == team_id:
                return team
        raise GameError("Laget finns inte längre.")

    def scores(self) -> dict[str, int]:
        scores = {team.id: 0 for team in self.teams}
        for key in self.revealed:
            for team_id, attempt in self.results.get(key, {}).items():
                if attempt.correct and team_id in scores:
                    scores[team_id] += attempt.points
        for adjustment in self.adjustments:
            if adjustment.team_id in scores:
                scores[adjustment.team_id] += adjustment.points
        return scores

    # --- teams ---------------------------------------------------------------------

    def join(self, name: str, token_hash: str) -> Team:
        name = " ".join(name.split())
        if not name or len(name) > MAX_NAME:
            raise GameError(f"Lagnamnet måste vara 1–{MAX_NAME} tecken.")
        if self.phase == "finished":
            raise GameError("Spelet är slut.")
        for team in self.teams:
            if team.name.casefold() == name.casefold():
                if team.token_hash is not None:
                    raise GameError("Lagnamnet är upptaget.")
                team.token_hash = token_hash  # the host let them switch phone
                return team
        if len(self.teams) >= MAX_TEAMS:
            raise GameError(f"Spelet är fullt, högst {MAX_TEAMS} lag kan vara med.")
        used = {team.color for team in self.teams}
        color = next(c for c in range(MAX_TEAMS) if c not in used)
        # Start with a horn as few others as possible have. They can change it.
        taken = [team.horn for team in self.teams]
        horn = min(HORNS, key=taken.count)
        team = Team(name=name, color=color, token_hash=token_hash, horn=horn)
        self.teams.append(team)
        return team

    def choose_horn(self, team_id: str, horn: str) -> None:
        if self.phase not in ("lobby", "scores"):
            raise GameError("Ni kan byta horn mellan omgångarna.")
        if horn not in HORNS:
            raise GameError("Det hornet finns inte.")
        self.team(team_id).horn = horn

    def release_phone(self, team_id: str) -> None:
        self.team(team_id).token_hash = None

    def remove_team(self, team_id: str, now: float) -> None:
        self.teams.remove(self.team(team_id))
        for attempts in self.results.values():
            attempts.pop(team_id, None)
        self.adjustments = [a for a in self.adjustments if a.team_id != team_id]
        if self.braked == team_id:
            self.release_brake(now)

    def brake(self, team_id: str, now: float) -> None:
        self.team(team_id)
        if self.phase == "braked":
            raise GameError("Ett annat lag hann före.")
        if self.phase != "clue":
            raise GameError("Det går inte att bromsa just nu.")
        if self.answered(team_id):
            raise GameError("Ni har redan svarat på den här resan.")
        self.phase = "braked"
        self.braked = team_id
        if self.deadline is not None:
            self.time_left = max(0, self.deadline - now)
            self.deadline = None

    def answer(self, team_id: str, *texts: str, now: float) -> None:
        """One text for each question asked now. All but one may be blank."""
        self.team(team_id)
        texts = [" ".join(text.split()) for text in texts]
        if not any(texts) or max(map(len, texts)) > MAX_ANSWER:
            raise GameError(f"Svaret måste vara 1–{MAX_ANSWER} tecken.")
        round_ = self.current_round
        if isinstance(round_, JourneyRound):
            if self.phase != "braked" or self.braked != team_id:
                raise GameError("Ni måste bromsa innan ni svarar.")
            sources = [(round_, round_.clues[self.clue].points)]
        else:
            if self.phase != "question":
                raise GameError("Frågan är stängd.")
            if self.answered(team_id):
                raise GameError("Ni har redan svarat.")
            questions = [round_.questions[item] for item in self.items]
            sources = [(question, question.points) for question in questions]
        if len(texts) != len(sources):
            raise GameError("Svaren stämmer inte med frågorna. Ladda om sidan.")
        for item, text, (source, points) in zip(self.items, texts, sources, strict=True):
            if text:
                self.results.setdefault(self.key(item), {})[team_id] = Attempt(
                    text=text,
                    points=points,
                    suggestion=suggest(text, [source.answer, *source.accepted]),
                )
        if self.phase == "braked":
            self.release_brake(now)
        elif all(self.answered(team.id) for team in self.teams):
            self.close_question()

    # --- host ----------------------------------------------------------------------

    def next(self, now: float) -> None:
        """Move one step forward. What that means depends on the phase.

        The host does it, or the clock when the time for a clue or question is up.
        """
        match self.phase:
            case "lobby":
                if not self.teams:
                    raise GameError("Minst ett lag måste gå med först.")
                self.phase = "intro"
            case "intro":
                if isinstance(self.current_round, JourneyRound):
                    self.phase = "clue"
                    self._start_clock(self.current_round.seconds, now)
                else:
                    self._open_question(now)
            case "clue":
                if self.clue + 1 < len(self.current_round.clues):
                    self.clue += 1
                    self._start_clock(self.current_round.seconds, now)
                else:
                    self.end_journey_early()
            case "braked":
                raise GameError("Vänta på lagets svar eller släpp bromsen.")
            case "question":
                self.close_question()
            case "judging":
                for item, attempts in zip(self.items, self.attempts, strict=True):
                    for attempt in attempts.values():
                        attempt.verdict = attempt.correct
                    if self.key(item) not in self.revealed:
                        self.revealed.append(self.key(item))
                self.phase = "reveal"
            case "reveal":
                self.stop_audio()
                round_ = self.current_round
                if isinstance(round_, QuizRound) and self.items[-1] + 1 < len(round_.questions):
                    self.item = self.items[-1] + 1
                    self._open_question(now)
                else:
                    self.phase = "scores"
            case "scores":
                self._leave_round()
            case "finished":
                raise GameError("Spelet är slut.")

    def _start_clock(self, seconds: int, now: float) -> None:
        self.deadline = now + seconds if seconds else None

    def _open_question(self, now: float) -> None:
        question = self.current_question
        self.phase = "question"
        self._start_clock(question.seconds, now)
        if question.audio:
            self.play_audio()

    def skip_round(self) -> None:
        if self.phase in ("lobby", "finished"):
            raise GameError("Det finns ingen omgång att hoppa över.")
        self._leave_round()

    def _leave_round(self) -> None:
        self.item = self.clue = 0
        self.braked = self.deadline = self.time_left = None
        self.stop_audio()
        if self.round + 1 < len(self.game.rounds):
            self.round += 1
            self.phase = "intro"
        else:
            self.phase = "finished"

    def close_question(self) -> None:
        self.phase = "judging"
        self.deadline = None
        self.stop_audio()

    def end_journey_early(self) -> None:
        if self.phase != "clue":
            raise GameError("Resan kan inte avslutas just nu.")
        self.phase = "judging"
        self.deadline = None

    def release_brake(self, now: float) -> None:
        if self.phase != "braked":
            raise GameError("Ingen har bromsat.")
        self.phase = "clue"
        self.braked = None
        if self.time_left is not None:
            self.deadline = now + self.time_left
            self.time_left = None

    def judge(self, team_id: str, correct: bool, part: int = 0) -> None:
        if self.phase not in ("judging", "reveal"):
            raise GameError("Svaren kan inte bedömas just nu.")
        if not 0 <= part < len(self.items) or team_id not in self.attempts[part]:
            raise GameError("Laget har inte svarat.")
        self.attempts[part][team_id].verdict = correct

    def adjust(self, team_id: str, points: int, reason: str) -> None:
        self.team(team_id)
        if not -100 <= points <= 100 or points == 0:
            raise GameError("Ange mellan −100 och 100 poäng.")
        self.adjustments.append(Adjustment(team_id=team_id, points=points, reason=reason[:100]))

    def play_audio(self) -> None:
        question = self.current_question
        if self.phase not in ("question", "judging", "reveal") or not (question and question.audio):
            raise GameError("Det finns inget ljud att spela.")
        self.audio_count += 1
        self.audio_run = self.audio_count

    def stop_audio(self) -> None:
        self.audio_run = None


def start_game(game: Game) -> Live:
    problems = game_problems(game)
    if problems:
        raise GameError("Spelet är inte klart: " + " ".join(problems[:3]))
    return Live(game=game.model_copy(deep=True))
