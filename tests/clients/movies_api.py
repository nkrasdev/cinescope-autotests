from collections.abc import Mapping
from typing import Any

from pydantic import TypeAdapter

from tests.constants.endpoints import (
    GENRE_BY_ID_ENDPOINT,
    GENRES_ENDPOINT,
    MOVIE_BY_ID_ENDPOINT,
    MOVIES_ENDPOINT,
    REVIEW_HIDE_ENDPOINT,
    REVIEW_SHOW_ENDPOINT,
    REVIEWS_ENDPOINT,
)
from tests.models.movie_models import Movie, MovieWithReviews, Review
from tests.models.request_models import MovieCreate
from tests.models.response_models import DeletedResource, ErrorResponse, GenreResponse, MoviesPage
from tests.request.custom_requester import CustomRequester

type MovieResponse = Movie | ErrorResponse
type DeletedMovieResponse = DeletedResource | ErrorResponse
type MovieWithReviewsResponse = MovieWithReviews | ErrorResponse
type MoviesPageResponse = MoviesPage | ErrorResponse
type ReviewResponse = Review | ErrorResponse
type ReviewsResponse = list[Review] | ErrorResponse
type GenresResponse = list[GenreResponse] | ErrorResponse
type GenreResponseModel = GenreResponse | ErrorResponse

_REVIEWS = TypeAdapter(list[Review])
_GENRES = TypeAdapter(list[GenreResponse])


class MoviesAPI(CustomRequester):
    def create_movie(
        self,
        movie_data: MovieCreate | Mapping[str, Any],
        *,
        expected_status: int | None = 201,
    ) -> MovieResponse:
        request_payload = movie_data.model_dump(by_alias=True) if isinstance(movie_data, MovieCreate) else movie_data
        response = self.post(MOVIES_ENDPOINT, json=request_payload, expected_status=expected_status)
        return self.parse_response(
            response, Movie.model_validate, domain="movie", action="create", name=request_payload.get("name")
        )

    def get_movie_by_id(self, movie_id: int | str, expected_status: int | None = 200) -> MovieWithReviewsResponse:
        response = self.get(MOVIE_BY_ID_ENDPOINT.format(movie_id=movie_id), expected_status=expected_status)
        return self.parse_response(
            response, MovieWithReviews.model_validate, domain="movie", action="get_by_id", movie_id=movie_id
        )

    def delete_movie(self, movie_id: int | str, expected_status: int | None = 200) -> DeletedMovieResponse:
        response = self.delete(MOVIE_BY_ID_ENDPOINT.format(movie_id=movie_id), expected_status=expected_status)
        return self.parse_response(
            response, DeletedResource.model_validate, domain="movie", action="delete", movie_id=movie_id
        )

    def get_movies(
        self,
        params: Mapping[str, Any] | None = None,
        *,
        expected_status: int | None = 200,
    ) -> MoviesPageResponse:
        # requests encodes bool as "True"/"False", but the catalogue only accepts lowercase.
        if params is not None and isinstance(published := params.get("published"), bool):
            params = {**params, "published": str(published).lower()}
        response = self.get(MOVIES_ENDPOINT, params=params, expected_status=expected_status)
        return self.parse_response(response, MoviesPage.model_validate, domain="movie", action="list", params=params)

    def edit_movie(
        self,
        movie_id: int | str,
        update_payload: Mapping[str, Any],
        expected_status: int | None = 200,
    ) -> MovieResponse:
        response = self.patch(
            MOVIE_BY_ID_ENDPOINT.format(movie_id=movie_id), json=update_payload, expected_status=expected_status
        )
        return self.parse_response(response, Movie.model_validate, domain="movie", action="edit", movie_id=movie_id)

    def get_reviews(self, movie_id: int | str, expected_status: int | None = 200) -> ReviewsResponse:
        response = self.get(REVIEWS_ENDPOINT.format(movie_id=movie_id), expected_status=expected_status)
        return self.parse_response(
            response, _REVIEWS.validate_python, domain="review", action="list", movie_id=movie_id
        )

    def create_review(
        self,
        movie_id: int | str,
        review_payload: Mapping[str, Any],
        expected_status: int | None = 201,
    ) -> ReviewResponse:
        response = self.post(
            REVIEWS_ENDPOINT.format(movie_id=movie_id), json=review_payload, expected_status=expected_status
        )
        return self.parse_response(response, Review.model_validate, domain="review", action="create", movie_id=movie_id)

    def edit_review(
        self,
        movie_id: int | str,
        review_payload: Mapping[str, Any],
        expected_status: int | None = 200,
    ) -> ReviewResponse:
        response = self.put(
            REVIEWS_ENDPOINT.format(movie_id=movie_id), json=review_payload, expected_status=expected_status
        )
        return self.parse_response(response, Review.model_validate, domain="review", action="edit", movie_id=movie_id)

    def delete_review(self, movie_id: int | str, expected_status: int | None = 200) -> ReviewResponse:
        response = self.delete(REVIEWS_ENDPOINT.format(movie_id=movie_id), expected_status=expected_status)
        return self.parse_response(response, Review.model_validate, domain="review", action="delete", movie_id=movie_id)

    def hide_review(self, movie_id: int | str, user_id: str, expected_status: int | None = 200) -> ReviewResponse:
        response = self.patch(
            REVIEW_HIDE_ENDPOINT.format(movie_id=movie_id, user_id=user_id), expected_status=expected_status
        )
        return self.parse_response(
            response, Review.model_validate, domain="review", action="hide", movie_id=movie_id, user_id=user_id
        )

    def show_review(self, movie_id: int | str, user_id: str, expected_status: int | None = 200) -> ReviewResponse:
        response = self.patch(
            REVIEW_SHOW_ENDPOINT.format(movie_id=movie_id, user_id=user_id), expected_status=expected_status
        )
        return self.parse_response(
            response, Review.model_validate, domain="review", action="show", movie_id=movie_id, user_id=user_id
        )

    def get_genres(self, expected_status: int | None = 200) -> GenresResponse:
        response = self.get(GENRES_ENDPOINT, expected_status=expected_status)
        return self.parse_response(response, _GENRES.validate_python, domain="genre", action="list")

    def get_genre_by_id(self, genre_id: int | str, expected_status: int | None = 200) -> GenreResponseModel:
        response = self.get(GENRE_BY_ID_ENDPOINT.format(genre_id=genre_id), expected_status=expected_status)
        return self.parse_response(
            response, GenreResponse.model_validate, domain="genre", action="get_by_id", genre_id=genre_id
        )

    def create_genre(
        self,
        genre_payload: Mapping[str, Any],
        expected_status: int | None = 201,
    ) -> GenreResponseModel:
        response = self.post(GENRES_ENDPOINT, json=genre_payload, expected_status=expected_status)
        return self.parse_response(
            response, GenreResponse.model_validate, domain="genre", action="create", name=genre_payload.get("name")
        )

    def delete_genre(self, genre_id: int | str, expected_status: int | None = 200) -> GenreResponseModel:
        response = self.delete(GENRE_BY_ID_ENDPOINT.format(genre_id=genre_id), expected_status=expected_status)
        return self.parse_response(
            response, GenreResponse.model_validate, domain="genre", action="delete", genre_id=genre_id
        )
