from pathlib import Path

import pytest

from sparet.engine import HORNS, MAX_TEAMS, GameError, Live, start_game
from sparet.models import Game, game_problems
from sparet.views import host_view, team_view, tv_view


def ids(live):
    return [team.id for team in live.teams]


def to_clue(live, number=1):
    while live.phase != "clue" or live.clue + 1 < number:
        live.next(0)


def test_journey_scores_by_the_clue_where_each_team_braked(live):
    a, b = ids(live)
    to_clue(live, 2)
    live.brake(a, 0)
    live.answer(a, "Göteborg", now=0)
    assert live.phase == "clue"
    to_clue(live, 4)
    live.brake(b, 0)
    live.answer(b, "Gothenburg", now=0)
    assert live.scores() == {a: 0, b: 0}, "nothing is given away before the reveal"
    live.next(0)
    live.next(0)
    assert live.phase == "judging"
    live.next(0)
    assert live.scores() == {a: 8, b: 4}


def test_first_brake_wins(live):
    a, b = ids(live)
    to_clue(live)
    live.brake(b, 0)
    with pytest.raises(GameError, match="hann före"):
        live.brake(a, 0)
    with pytest.raises(GameError, match="bromsa innan"):
        live.answer(a, "Göteborg", now=0)
    live.answer(b, "Malmö", now=0)
    live.brake(a, 0)


def test_one_answer_per_journey(live):
    a, _ = ids(live)
    to_clue(live)
    live.brake(a, 0)
    live.answer(a, "Malmö", now=0)
    live.next(0)
    with pytest.raises(GameError, match="redan svarat"):
        live.brake(a, 0)


def test_train_stands_still_while_a_team_answers(live):
    to_clue(live)
    live.brake(ids(live)[0], 0)
    with pytest.raises(GameError):
        live.next(0)
    live.release_brake(0)
    live.brake(ids(live)[0], 0)  # a released brake doesn't cost the team its answer


def test_each_clue_has_its_own_time(live):
    live.next(0)
    live.next(100)
    assert live.deadline == 220, "120 seconds unless the host chose something else"
    live.next(150)
    assert (live.clue, live.deadline) == (1, 270)
    live.end_journey_early()
    assert live.deadline is None


def test_the_last_clue_ends_the_journey(live):
    to_clue(live, 5)
    live.next(0)
    assert (live.phase, live.deadline) == ("judging", None)


def test_the_clock_stops_while_a_team_answers(live):
    a, b = ids(live)
    live.next(0)
    live.next(0)
    live.brake(a, 50)
    assert live.deadline is None
    live.answer(a, "Malmö", now=90)
    assert live.deadline == 160, "70 seconds were left"
    live.brake(b, 100)
    live.release_brake(200)
    assert live.deadline == 260
    live.brake(b, 210)
    live.remove_team(b, 300)
    assert (live.deadline, live.time_left) == (350, None)


def test_a_journey_without_time_limit(live):
    a, _ = ids(live)
    live.current_round.seconds = 0
    to_clue(live)
    assert live.deadline is None
    live.brake(a, 5)
    live.release_brake(9)
    assert live.deadline is None


def test_host_overrules_the_suggestion_before_and_after_reveal(live):
    a, _ = ids(live)
    to_clue(live)
    live.brake(a, 0)
    live.answer(a, "Sveriges framsida", now=0)
    live.end_journey_early()
    live.judge(a, True)
    live.next(0)
    assert live.scores()[a] == 10
    live.judge(a, False)
    assert live.scores()[a] == 0


def test_quiz_closes_when_everyone_has_answered(live):
    a, b = ids(live)
    live.phase, live.round = "intro", 1
    live.next(100)
    assert live.deadline == 120
    live.answer(a, "Göta älv", now=0)
    with pytest.raises(GameError, match="redan svarat"):
        live.answer(a, "Klarälven", now=0)
    live.answer(b, "Klarälven", now=0)
    assert (live.phase, live.deadline) == ("judging", None)
    with pytest.raises(GameError, match="stängd"):
        live.answer(b, "Göta älv", now=0)
    live.next(0)
    assert live.scores() == {a: 3, b: 0}
    live.next(0)
    assert (live.phase, live.item) == ("question", 1)
    assert live.deadline is None, "0 seconds means no timer"


def test_music_starts_with_the_question_and_stops_when_it_closes(live):
    live.phase, live.round = "intro", 2
    live.next(0)
    first = live.audio_run
    live.play_audio()
    assert live.audio_run != first, "playing again restarts the clip"
    live.next(0)
    assert live.audio_run is None


def test_whole_game_reaches_the_end(live):
    for _ in range(100):
        if live.phase == "finished":
            break
        live.next(0)
    assert live.phase == "finished"
    with pytest.raises(GameError):
        live.next(0)


def test_skipping_a_round_leaves_no_trace(live):
    a, _ = ids(live)
    to_clue(live, 3)
    live.brake(a, 0)
    live.skip_round()
    assert (live.phase, live.round, live.clue, live.braked) == ("intro", 1, 0, None)


def test_team_limits_and_names(game):
    live = start_game(game)
    with pytest.raises(GameError, match="Minst ett lag"):
        live.next(0)
    for n in range(MAX_TEAMS):
        live.join(f"Lag {n}", str(n))
    with pytest.raises(GameError, match="fullt"):
        live.join("Ett till", "x")
    with pytest.raises(GameError, match="upptaget"):
        live.join("lag  3", "x")
    assert len({team.color for team in live.teams}) == MAX_TEAMS


def test_switching_phone_keeps_team_and_score(live):
    a, _ = ids(live)
    live.adjust(a, 5, "")
    live.release_phone(a)
    assert live.join("ånglok", "new").id == a
    assert live.scores()[a] == 5


def test_removing_the_braking_team_starts_the_train(live):
    a, _ = ids(live)
    to_clue(live)
    live.brake(a, 0)
    live.remove_team(a, 0)
    assert live.phase == "clue"


def test_state_survives_saving(live):
    to_clue(live, 2)
    live.brake(ids(live)[0], 0)
    assert Live.model_validate_json(live.model_dump_json()) == live


def test_unfinished_game_can_be_saved_but_not_started():
    game = Game.model_validate(
        {"rounds": [{"kind": "city", "clues": [{"points": 2}, {"points": 4, "text": "x"}]}]}
    )
    assert len(game_problems(game)) == 3
    with pytest.raises(GameError, match="inte klart"):
        start_game(game)


@pytest.mark.parametrize(
    "link",
    [
        "https://open.spotify.com/track/" + "a" * 22,
        "https://open.spotify.com/intl-sv/track/" + "a" * 22 + "?si=123",
        "spotify:track:" + "a" * 22,
    ],
)
def test_spotify_links_are_reduced_to_the_track(link):
    round_ = {"kind": "music", "questions": [{"spotify": link}]}
    game = Game.model_validate({"rounds": [round_]})
    assert game.rounds[0].questions[0].spotify == "a" * 22


@pytest.mark.parametrize("link", ["javascript:alert(1)", "https://example.com/track/" + "a" * 22])
def test_other_links_are_refused(link):
    with pytest.raises(ValueError, match="Spotify"):
        Game.model_validate({"rounds": [{"kind": "music", "questions": [{"spotify": link}]}]})


def test_teams_start_with_different_horns_and_may_change(live):
    a, b = live.teams
    assert a.horn != b.horn
    live.choose_horn(a.id, b.horn)  # sharing is fine, there are more teams than horns
    assert a.horn == b.horn
    with pytest.raises(GameError, match="finns inte"):
        live.choose_horn(a.id, "../x")
    to_clue(live)
    with pytest.raises(GameError, match="mellan omgångarna"):
        live.choose_horn(a.id, "toy")


def test_game_saved_before_horns_existed_still_loads(live):
    data = live.model_dump()
    for team in data["teams"]:
        del team["horn"]
    assert all(team.horn in HORNS for team in Live.model_validate(data).teams)


def test_game_saved_before_clues_were_timed_still_loads(live):
    to_clue(live)
    data = live.model_dump()
    del data["time_left"], data["game"]["rounds"][0]["seconds"]
    assert Live.model_validate(data).current_round.seconds == 120


def test_game_saved_while_a_question_waited_to_be_opened_carries_on(live):
    data = live.model_dump() | {"phase": "ready", "round": 1, "item": 1}
    live = Live.model_validate(data)
    live.next(0)
    assert (live.phase, live.item) == ("question", 1)


def test_the_theme_reaches_the_tv_and_older_games_have_none(game):
    data = game.model_dump()
    del data["theme"]
    assert Game.model_validate(data).theme == "standard"
    live = start_game(Game.model_validate(data | {"theme": "new_year"}))
    assert tv_view(live, set(), None)["theme"] == "new_year"
    with pytest.raises(ValueError, match="theme"):
        Game.model_validate(data | {"theme": "x"})


def test_every_horn_has_a_sound():
    folder = Path(__file__).parents[2] / "frontend/src/tv/horns"
    assert {path.stem for path in folder.glob("*.wav")} == set(HORNS)


def shared_song_game():
    clip = "0" * 32 + ".wav"
    questions = [
        {"text": "Titel?", "answer": "A", "audio": clip, "audio_start": 7, "cue": "Notis"},
        {"text": "Artist?", "answer": "B", "same_song": True},
        {"text": "Land?", "answer": "C", "same_song": True},
        {"text": "Ny låt?", "answer": "D", "cue": "Annan"},
    ]
    return Game.model_validate({"rounds": [{"kind": "music", "questions": questions}]})


def test_questions_about_one_song_are_played_together():
    live = start_game(shared_song_game())
    a = live.join("Ånglok", "a").id
    b = live.join("Rälsbuss", "b").id
    live.next(0)
    live.next(0)
    assert live.phase == "question"
    view = team_view(live, set(), a)
    assert [part["text"] for part in view["question"]["parts"]] == ["Titel?", "Artist?", "Land?"]
    assert (view["question"]["number"], view["question"]["total"]) == (1, 2)
    assert tv_view(live, set(), None)["audio"]["start"] == 7

    with pytest.raises(GameError):
        live.answer(a, "A", now=0)
    live.answer(a, "A", "fel", "", now=0)
    assert team_view(live, set(), a)["your_answers"] == ["A", "fel", ""]
    with pytest.raises(GameError, match="redan"):
        live.answer(a, "", "", "C", now=0)
    assert live.phase == "question"
    live.answer(b, "A", "B", "C", now=0)
    assert live.phase == "judging"

    live.judge(a, True, 1)
    with pytest.raises(GameError):
        live.judge(a, True, 2)  # left blank
    assert live.scores() == {a: 0, b: 0}
    live.next(0)
    assert live.scores() == {a: 4, b: 6}
    live.next(0)
    assert (live.phase, live.item) == ("question", 3)
    assert host_view(live, set(), None, 0)["secret"]["cue"] == "Annan"


def test_a_game_saved_between_questions_about_one_song_counts_each_once():
    live = start_game(shared_song_game())
    a = live.join("Ånglok", "a").id
    live.next(0)
    live.next(0)
    live.answer(a, "A", "", "", now=0)
    live.next(0)
    live.item, live.phase = 1, "judging"  # as an earlier version could leave it
    live.next(0)
    assert live.scores() == {a: 2}


def test_the_song_belongs_to_the_first_question():
    game = shared_song_game()
    del game.rounds[0].questions[0]
    problems = game_problems(game)
    assert len(problems) == 1
    assert "låt 1: lägg till ljudfil" in problems[0]
