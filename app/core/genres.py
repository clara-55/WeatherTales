"""Gèneres comuns i relació temps -> estat d'ànim -> gèneres."""
from enum import Enum


class Genre(str, Enum):
    AVENTURA = "aventura"
    FANTASIA = "fantasia"
    CIENCIA_FICCIO = "ciencia_ficcio"
    MISTERI = "misteri"
    TERROR = "terror"
    ROMANTIC = "romantic"
    COMEDIA = "comedia"
    DRAMA = "drama"
    HISTORIC = "historic"
    FAMILIAR = "familiar"


# Identificadors de gènere de pel·lícules a TMDB
TMDB_GENRES = {
    Genre.AVENTURA: 12,
    Genre.FANTASIA: 14,
    Genre.CIENCIA_FICCIO: 878,
    Genre.MISTERI: 9648,
    Genre.TERROR: 27,
    Genre.ROMANTIC: 10749,
    Genre.COMEDIA: 35,
    Genre.DRAMA: 18,
    Genre.HISTORIC: 36,
    Genre.FAMILIAR: 10751,
}

# Subjects d'Open Library
OPENLIBRARY_SUBJECTS = {
    Genre.AVENTURA: "adventure",
    Genre.FANTASIA: "fantasy",
    Genre.CIENCIA_FICCIO: "science_fiction",
    Genre.MISTERI: "mystery",
    Genre.TERROR: "horror",
    Genre.ROMANTIC: "romance",
    Genre.COMEDIA: "humor",
    Genre.DRAMA: "drama",
    Genre.HISTORIC: "historical_fiction",
    Genre.FAMILIAR: "family",
}

# Estat d'ànim -> gèneres
MOOD_GENRES = {
    "energic": [Genre.AVENTURA, Genre.COMEDIA, Genre.FAMILIAR],
    "reflexiu": [Genre.DRAMA, Genre.HISTORIC, Genre.CIENCIA_FICCIO],
    "intrigant": [Genre.MISTERI, Genre.TERROR, Genre.FANTASIA],
    "acollidor": [Genre.ROMANTIC, Genre.MISTERI, Genre.DRAMA],
    "magic": [Genre.FANTASIA, Genre.FAMILIAR, Genre.ROMANTIC],
    "intens": [Genre.TERROR, Genre.MISTERI, Genre.CIENCIA_FICCIO],
}

# weather_code d'Open-Meteo -> estat d'ànim
WEATHER_MOODS = {
    "energic": [0],                                    # serè
    "reflexiu": [1, 2, 3],                             # ennuvolat
    "intrigant": [45, 48],                             # boira
    "acollidor": [51, 53, 55, 56, 57, 61, 63, 65,
                  66, 67, 80, 81, 82],                 # pluja
    "magic": [71, 73, 75, 77, 85, 86],                 # neu
    "intens": [95, 96, 99],                            # tempesta
}


def mood_for_weather(weather_code: int) -> str:
    for mood, codes in WEATHER_MOODS.items():
        if weather_code in codes:
            return mood
    return "reflexiu"  # per defecte, si arriba un codi desconegut


def genres_for_weather(weather_code: int) -> list[Genre]:
    return MOOD_GENRES[mood_for_weather(weather_code)]