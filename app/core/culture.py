"""Holidays --> genres and themes. The choice of genres is ours."""

from typing import NamedTuple

from app.core.genres import Genre


class Theme(NamedTuple):
    tmdb_keyword: int             # TMDB's id for the keyword
    subject: str                  # Open Library subject
    title_words: tuple[str, ...]  # a book only counts if its title has one of these


class HolidayKind(NamedTuple):
    words: tuple[str, ...]  # parts of the holiday's English name, in lower case
    genres: list[Genre]     # from best to worst fit
    theme: str | None = None


# Works that are about the holiday itself
THEMES = {
    "nadal": Theme(207317, "christmas", ("christmas", "santa claus")),
    "halloween": Theme(3335, "halloween", ("halloween", "hallowe'en", "hallows")),
}

# The first kind that matches wins, so the order matters
HOLIDAY_KINDS = [
    HolidayKind(("christmas", "st. stephen", "boxing day", "goodwill", "epiphany"),
                [Genre.FAMILIAR, Genre.FANTASIA, Genre.COMEDIA], "nadal"),
    HolidayKind(("all saints", "all souls"),
                [Genre.TERROR, Genre.MISTERI, Genre.FANTASIA], "halloween"),
    HolidayKind(("new year",),
                [Genre.COMEDIA, Genre.ROMANTIC, Genre.AVENTURA]),
    HolidayKind(("maundy thursday", "good friday", "holy saturday", "easter"),
                [Genre.HISTORIC, Genre.DRAMA, Genre.FAMILIAR]),
    HolidayKind(("national", "independence", "constitution", "republic", "revolution", "liberation", "day of "),
                [Genre.HISTORIC, Genre.DRAMA, Genre.AVENTURA]),
]
OTHER_HOLIDAY = HolidayKind((), [Genre.FAMILIAR, Genre.COMEDIA, Genre.AVENTURA])


def kind_of_holiday(name: str) -> HolidayKind:
    """Kind of a holiday from its English name."""
    name = name.lower()
    for kind in HOLIDAY_KINDS:
        if any(word in name for word in kind.words):
            return kind
    return OTHER_HOLIDAY