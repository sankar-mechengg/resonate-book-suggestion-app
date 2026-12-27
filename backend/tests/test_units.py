import pytest

from app.books import _matches, best_year, book_key
from app.safety import mentions_crisis


@pytest.mark.parametrize(
    "text",
    [
        "I want to die",
        "sometimes I think about killing myself",
        "I've been self-harming again",
        "they would be better off without me",
        "I don’t want to be here anymore",
        "there is no point in living",
        "I just want to end it all",
        "I wish I was dead",
    ],
)
def test_crisis_phrases(text):
    assert mentions_crisis(text)


@pytest.mark.parametrize(
    "text",
    [
        "My father died in spring",
        "This job is killing me",
        "I want to live somewhere warmer",
        "I am dying to know what happens",
        "I cut my hair short",
        "I want to end this chapter well",
        "I don't want to live in this city",
    ],
)
def test_ordinary_phrases(text):
    assert not mentions_crisis(text)


def test_book_matching():
    assert _matches("Educated: A Memoir", "Tara Westover", "Educated", ["Tara Westover"])
    assert _matches("Brooklyn", "Colm Tóibín", "Brooklyn", ["Colm Toibin"])
    names = ["石黒", "Kazuo Ishiguro"]
    assert _matches("The Remains of the Day", "K. Ishiguro", "Remains of the day", names)
    assert not _matches("Brooklyn", "Colm Tóibín", "Brooklyn", ["Someone Else"])
    assert not _matches("Wild", "Cheryl Strayed", "Wild Swans", ["Cheryl Strayed"])
    assert book_key("Educated: A Memoir", "Tara Westover") == book_key("educated", "Westover")


def test_best_year():
    assert best_year(2012, 1767) == 2012
    assert best_year(2020, 2019) == 2019
    assert best_year(1965, 2006) == 1965
    assert best_year(0, 1999) == 1999
    assert best_year(0, None) is None
