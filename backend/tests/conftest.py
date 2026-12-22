import pytest

from sparet.engine import Live, start_game
from sparet.models import Game


@pytest.fixture
def game() -> Game:
    return Game.model_validate(
        {
            "title": "Testspel",
            "rounds": [
                {
                    "kind": "city",
                    "answer": "Göteborg",
                    "accepted": ["Gothenburg"],
                    "fact": "HEMLIG-FAKTA",
                    "clues": [{"points": p, "text": f"Ledtråd {p}"} for p in (10, 8, 6, 4, 2)],
                },
                {
                    "kind": "questions",
                    "questions": [
                        {"text": "Vilken älv?", "answer": "Göta älv", "points": 3, "seconds": 20},
                        {"text": "Vilket år?", "answer": "1621", "points": 2, "seconds": 0},
                    ],
                },
                {
                    "kind": "music",
                    "questions": [
                        {"text": "Vem?", "answer": "Grieg", "audio": "0" * 32 + ".wav"},
                        {"text": "Vad?", "answer": "HEMLIG-FAKTA", "same_song": True},
                    ],
                },
                {
                    "kind": "person",
                    "answer": "Selma Lagerlöf",
                    "clues": [
                        {"points": 3, "text": "A"},
                        {"points": 1, "image": "1" * 32 + ".png"},
                    ],
                },
            ],
        }
    )


@pytest.fixture
def live(game) -> Live:
    live = start_game(game)
    live.join("Ånglok", "a")
    live.join("Rälsbuss", "b")
    return live
