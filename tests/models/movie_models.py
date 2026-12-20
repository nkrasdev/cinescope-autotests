from datetime import datetime
from enum import StrEnum

from pydantic import Field

from tests.models.base import ApiModel
from tests.models.user_models import UserInReview


class Location(StrEnum):
    MSK = "MSK"
    SPB = "SPB"


class Genre(ApiModel):
    name: str


class Review(ApiModel):
    user_id: str = Field(alias="userId")
    rating: int
    text: str
    created_at: datetime = Field(alias="createdAt")
    # PUT /reviews returns the stored row (with `hidden`), the other endpoints embed the author instead.
    hidden: bool | None = None
    user: UserInReview | None = None


class Movie(ApiModel):
    id: int
    name: str
    description: str
    price: int
    image_url: str | None = Field(None, alias="imageUrl")
    location: Location
    published: bool
    genre_id: int = Field(alias="genreId")
    genre: Genre
    created_at: datetime = Field(alias="createdAt")
    rating: float = 0.0


class MovieWithReviews(Movie):
    reviews: list[Review]
