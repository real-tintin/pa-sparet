"""Game content: what the host writes in the editor and what is exported to file.

The models accept unfinished games so that the editor can always save. `game_problems`
lists what has to be fixed before a game can be played.
"""

import re
from itertools import pairwise
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

IMAGE_TYPES = ("jpg", "png", "webp", "gif")
AUDIO_TYPES = ("mp3", "m4a", "ogg", "wav")

_SPOTIFY = re.compile(
    r"^(?:spotify:track:|https://open\.spotify\.com/(?:intl-[a-z-]+/)?track/)([A-Za-z0-9]{22})(?:[?#].*)?$"
)


def new_id() -> str:
    return uuid4().hex


def _spotify_track(value: str | None) -> str | None:
    """Store only the track id, so nothing but a track link can ever be opened."""
    if not value:
        return None
    if re.fullmatch(r"[A-Za-z0-9]{22}", value):
        return value
    match = _SPOTIFY.match(value)
    if not match:
        raise ValueError("Spotify-länken måste gå till en låt")
    return match.group(1)


Id = Annotated[str, Field(default_factory=new_id, pattern=r"^[A-Za-z0-9_-]{1,40}$")]
ImageName = Annotated[str, Field(pattern=r"^[0-9a-f]{32}\.(jpg|png|webp|gif)$")]
AudioName = Annotated[str, Field(pattern=r"^[0-9a-f]{32}\.(mp3|m4a|ogg|wav)$")]
Points = Annotated[int, Field(ge=0, le=100)]
Seconds = Annotated[int, Field(ge=0, le=600)]  # 0 means no time limit
Short = Annotated[str, Field(max_length=200)]
Long = Annotated[str, Field(max_length=1000)]
MAX_PARTS = 5  # questions about one song, so they fit on the TV and a phone
Accepted = Annotated[list[Short], Field(max_length=30)]


class Content(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Clue(Content):
    points: Points
    text: Long = ""
    image: ImageName | None = None


class JourneyRound(Content):
    """A round where the points drop clue by clue: a city, or a person in "Vem där?"."""

    id: Id
    kind: Literal["city", "person"]
    title: Short = ""
    answer: Short = ""
    accepted: Accepted = []
    clues: Annotated[list[Clue], Field(min_length=1, max_length=5)]
    seconds: Seconds = 120  # for each clue, then the train moves on by itself
    fact: Long = ""
    image: ImageName | None = None


class Question(Content):
    id: Id
    text: Long = ""
    answer: Short = ""
    accepted: Accepted = []
    points: Points = 2
    seconds: Seconds = 30
    image: ImageName | None = None
    fact: Long = ""
    # Music: either an uploaded clip or something the host starts on their own.
    audio: AudioName | None = None
    audio_start: Annotated[float, Field(ge=0, le=3600)] = 0
    spotify: Annotated[str | None, AfterValidator(_spotify_track)] = None
    cue: Long = ""
    # One more question about the song before it. They are asked, answered and revealed together,
    # with the music and time limit of the first.
    same_song: bool = False


class QuizRound(Content):
    id: Id
    kind: Literal["questions", "music"]
    title: Short = ""
    questions: Annotated[list[Question], Field(max_length=30)] = []

    def groups(self) -> list[list[int]]:
        """Positions of the questions that are asked together."""
        groups: list[list[int]] = []
        for index, question in enumerate(self.questions):
            if groups and question.same_song:
                groups[-1].append(index)
            else:
                groups.append([index])
        return groups


Round = Annotated[JourneyRound | QuizRound, Field(discriminator="kind")]


class Game(Content):
    schema_version: Literal[1] = 1
    id: Id
    title: Short = "Namnlöst spel"
    theme: Literal["standard", "new_year"] = "standard"  # how the TV looks and sounds
    rounds: Annotated[list[Round], Field(max_length=40)] = []


def game_problems(game: Game) -> list[str]:
    problems = []
    if not game.rounds:
        problems.append("Spelet har inga omgångar.")
    for number, round_ in enumerate(game.rounds, 1):
        where = f"Omgång {number}"
        if isinstance(round_, JourneyRound):
            if not round_.answer:
                problems.append(f"{where}: svaret saknas.")
            for clue_number, clue in enumerate(round_.clues, 1):
                if not clue.text and not clue.image:
                    problems.append(f"{where}: ledtråd {clue_number} saknar text och bild.")
            points = [clue.points for clue in round_.clues]
            if any(b >= a for a, b in pairwise(points)):
                problems.append(f"{where}: poängen måste minska för varje ledtråd.")
        else:
            if not round_.questions:
                problems.append(f"{where}: det finns inga frågor.")
            for position, group in enumerate(round_.groups(), 1):
                at = f"{where}, {'låt' if round_.kind == 'music' else 'fråga'} {position}"
                first = round_.questions[group[0]]
                if round_.kind == "music" and not (first.audio or first.spotify or first.cue):
                    problems.append(f"{at}: lägg till ljudfil, Spotify-länk eller en notis.")
                if len(group) > MAX_PARTS:
                    problems.append(f"{at}: högst {MAX_PARTS} delfrågor per låt.")
                for part, index in enumerate(group, 1):
                    question = round_.questions[index]
                    which = f"{at}, delfråga {part}" if len(group) > 1 else at
                    if not question.text:
                        problems.append(f"{which}: frågan saknar text.")
                    if not question.answer:
                        problems.append(f"{which}: svaret saknas.")
    return problems


def media_fields(game: Game):
    """Yield every (object, field name) that refers to an uploaded file."""
    for round_ in game.rounds:
        if isinstance(round_, JourneyRound):
            if round_.image:
                yield round_, "image"
            for clue in round_.clues:
                if clue.image:
                    yield clue, "image"
        else:
            for question in round_.questions:
                if question.image:
                    yield question, "image"
                if question.audio:
                    yield question, "audio"


def media_names(game: Game) -> set[str]:
    return {getattr(owner, field) for owner, field in media_fields(game)}
