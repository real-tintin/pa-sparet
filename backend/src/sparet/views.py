"""What each screen is allowed to know.

Answers, upcoming clues and other teams' guesses must never reach the TV or a phone
before the reveal, not even hidden in the data. So the views are built up from nothing
instead of being stripped down from the full state.
"""

from typing import Any

from .engine import Live
from .models import JourneyRound, Question

View = dict[str, Any]


def _media(name: str | None) -> str | None:
    return f"/media/{name}" if name else None


def _sources(live: Live) -> list[JourneyRound] | list[Question]:
    """What is asked now. Each has an answer, a fact and a picture."""
    round_ = live.current_round
    if isinstance(round_, JourneyRound):
        return [round_]
    return [round_.questions[item] for item in live.items]


def public_view(live: Live, connected: set[str]) -> View:
    """Safe for everybody in the room."""
    scores = live.scores()
    in_round = live.phase not in ("lobby", "finished")
    round_ = live.current_round if in_round else None
    attempts = live.attempts if in_round else [{}]
    sources = _sources(live) if in_round else []
    view: View = {
        "phase": live.phase,
        "step": live.step,
        "game_title": live.game.title,
        "theme": live.game.theme,
        "teams": [
            {
                "id": team.id,
                "name": team.name,
                "color": team.color,
                "horn": team.horn,
                "score": scores[team.id],
                "connected": team.id in connected,
                "answered": in_round and live.answered(team.id),
                "locked_points": attempts[0][team.id].points if team.id in attempts[0] else None,
            }
            for team in live.teams
        ],
        "round": None,
        "clue": None,
        "question": None,
        "braked": live.braked,
        "deadline": live.deadline,
        "reveal": None,
    }
    if round_ is None:
        return view
    view["round"] = {
        "number": live.round + 1,
        "total": len(live.game.rounds),
        "kind": round_.kind,
        "title": round_.title,
    }
    if isinstance(round_, JourneyRound):
        if live.phase in ("clue", "braked", "judging"):
            clue = round_.clues[live.clue]
            view["clue"] = {
                "number": live.clue + 1,
                "total": len(round_.clues),
                "points": clue.points,
                "seconds": round_.seconds,
                "text": clue.text,
                "image": _media(clue.image),
            }
    elif live.phase in ("question", "judging", "reveal"):
        groups = round_.groups()
        view["question"] = {
            "number": groups.index(live.items) + 1,
            "total": len(groups),
            "seconds": sources[0].seconds,
            "parts": [
                {
                    "points": question.points,
                    "text": question.text,
                    "image": _media(question.image),
                }
                for question in sources
            ],
        }
    if live.phase == "reveal":
        view["reveal"] = [
            {
                "answer": source.answer,
                "fact": source.fact,
                "image": _media(source.image),
                "results": [
                    {
                        "team_id": team_id,
                        "text": attempt.text,
                        "correct": attempt.correct,
                        "points": attempt.points if attempt.correct else 0,
                    }
                    for team_id, attempt in given.items()
                ],
            }
            for source, given in zip(sources, attempts, strict=True)
        ]
    return view


def tv_view(live: Live, connected: set[str], join_url: str | None) -> View:
    view = public_view(live, connected)
    question = live.current_question if view["round"] else None
    view |= {
        "role": "tv",
        "pin": live.pin,
        "join_url": join_url,
        "audio": {
            "run": live.audio_run,
            "src": _media(question.audio),
            "start": question.audio_start,
        }
        if live.audio_run is not None and question
        else None,
    }
    return view


def team_view(live: Live, connected: set[str], team_id: str) -> View:
    view = public_view(live, connected)
    answers = None
    if view["round"] and live.answered(team_id):
        given = [attempts.get(team_id) for attempts in live.attempts]
        answers = [attempt.text if attempt else "" for attempt in given]
    view |= {"role": "team", "you": team_id, "your_answers": answers}
    return view


def host_view(live: Live, connected: set[str], join_url: str | None, tv_count: int) -> View:
    view = public_view(live, connected)
    view |= {
        "role": "host",
        "pin": live.pin,
        "join_url": join_url,
        "base_url": live.base_url,
        "tv_count": tv_count,
        "audio_playing": live.audio_run is not None,
        "phones": {team.id: team.token_hash is not None for team in live.teams},
        "rounds": [
            {
                "kind": r.kind,
                "title": r.title,
                "answer": r.answer if isinstance(r, JourneyRound) else None,
            }
            for r in live.game.rounds
        ],
        "adjustments": [a.model_dump() for a in live.adjustments],
        "secret": None,
    }
    if view["round"]:
        round_ = live.current_round
        if isinstance(round_, JourneyRound):
            secret = {"clues": [c.model_dump() | {"image": _media(c.image)} for c in round_.clues]}
        else:
            song = live.current_question
            secret = {
                "audio": _media(song.audio),
                "spotify": song.spotify,
                "cue": song.cue,
            }
        view["secret"] = secret | {
            "parts": [
                {
                    "text": source.text if isinstance(source, Question) else "",
                    "answer": source.answer,
                    "accepted": source.accepted,
                    "fact": source.fact,
                    "attempts": [
                        {
                            "team_id": team_id,
                            "text": a.text,
                            "points": a.points,
                            "suggestion": a.suggestion,
                            "correct": a.correct,
                        }
                        for team_id, a in given.items()
                    ],
                }
                for source, given in zip(_sources(live), live.attempts, strict=True)
            ]
        }
    return view
