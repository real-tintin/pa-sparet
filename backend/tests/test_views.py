"""Nothing secret may reach the TV or the phones before the reveal."""

import json

from sparet.views import host_view, team_view, tv_view


def test_secrets_stay_with_the_host_until_the_reveal(live):
    a, b = [team.id for team in live.teams]
    guess = "MIN-GISSNING"
    for _ in range(100):
        if live.phase == "finished":
            break
        if live.phase == "clue" and live.clue == 1 and not live.answered(a):
            live.brake(a, 0)
            live.answer(a, guess, now=0)
        if live.phase == "question" and not live.answered(a):
            live.answer(a, *[guess for _ in live.items], now=0)
        tv = json.dumps(tv_view(live, set(), None), ensure_ascii=False)
        rival = json.dumps(team_view(live, set(), b), ensure_ascii=False)
        for seen in (tv, rival):
            assert "token_hash" not in seen
            if live.phase != "reveal":
                assert guess not in seen
                assert "HEMLIG-FAKTA" not in seen
                for round_ in live.game.rounds:
                    for source in getattr(round_, "questions", [round_]):
                        assert source.answer not in seen
            if live.phase == "clue" and live.round == 0:
                for later in live.current_round.clues[live.clue + 1 :]:
                    assert later.text not in seen
        live.next(0)
    assert live.phase == "finished"


def test_audio_is_not_sent_to_phones(live):
    live.phase, live.round = "intro", 2
    live.next(0)
    assert tv_view(live, set(), None)["audio"]["src"].endswith(".wav")
    assert ".wav" not in json.dumps(team_view(live, set(), live.teams[0].id))


def test_host_sees_everything(live):
    live.next(0)
    view = host_view(live, {live.teams[0].id}, "http://x", 1)
    assert view["secret"]["parts"][0]["answer"] == "Göteborg"
    assert len(view["secret"]["clues"]) == 5
    assert [team["connected"] for team in view["teams"]] == [True, False]
