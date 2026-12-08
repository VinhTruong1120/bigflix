from pydantic import BaseModel


class Movie(BaseModel):
    id: int
    title: str
    year: int | None
    genres: list[str]
    tmdb_id: int | None
    poster_url: str | None
    avg_rating: float
    n_ratings: int


class MoviePage(BaseModel):
    items: list[Movie]
    total: int


class GenreCount(BaseModel):
    name: str
    count: int
