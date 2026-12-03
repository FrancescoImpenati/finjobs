import pytest

from ingest.location import get_city, matches_city


@pytest.mark.parametrize(
    "text",
    [
        "Milano",
        "Milan, Italy",
        "MILAN",
        "milano (MI)",
        "Milán, Italia",
        "Milan / Remote",
        "Via Tortona 31, 20144 Milano MI",
        "Via Torino 2, 20123",       # postcode only
        "20100",
        "Milano - Piazza Gae Aulenti",
        "Hybrid - Milan; London",
    ],
)
def test_matches_milano(text):
    assert get_city("milano").matches(text)


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "Rome, Italy",
        "Milano Marittima",           # Cervia (RA), not Milan
        "Milanofiori, Assago",        # different word (Assago, 20057/20090)
        "Cologno Milanese",
        "Sesto San Giovanni 20099",   # 20099 is not 201xx
        "Lodi 26900",
        "Requisition 1201234",        # 201xx inside a longer number
        "Posted 2019",
        "Remote - Italy",
    ],
)
def test_does_not_match_milano(text):
    assert not get_city("milano").matches(text)


def test_marittima_excluded_but_other_location_matches():
    assert get_city("milano").matches("Milano Marittima / Milano")


def test_matches_city_any_of_many():
    assert matches_city(["Rome", None, "Milan"], "Milano")
    assert not matches_city(["Rome", "Turin"], "milano")


def test_unknown_city():
    with pytest.raises(ValueError, match="unknown city"):
        get_city("gotham")
