import pytest

from sparet.matching import suggest


@pytest.mark.parametrize(
    ("given", "accepted"),
    [
        ("göteborg", "Göteborg"),
        ("Goteborg", "Göteborg"),
        ("Götebrog", "Göteborg"),
        ("Paris, Frankrike", "Paris"),
        ("New York", "Newyork"),
        ("sankt-petersburg!", "Sankt Petersburg"),
        ("1621", "1621"),
        ("år 1621", "1621"),
        ("Malmo", "Malmö"),
    ],
)
def test_accepts(given, accepted):
    assert suggest(given, [accepted])


@pytest.mark.parametrize(
    ("given", "accepted"),
    [
        ("", "Paris"),
        ("!?", "Paris"),
        ("Rom", "Ryd"),
        ("Oslo", "Bern"),
        ("1612", "1621"),
        ("Apollo 12", "Apollo 11"),
        ("Pariserhjul", "Paris"),
        ("Par", "Paris"),
    ],
)
def test_rejects(given, accepted):
    assert not suggest(given, [accepted])


def test_any_accepted_spelling_counts():
    assert suggest("Gothenburg", ["Göteborg", "Gothenburg"])
