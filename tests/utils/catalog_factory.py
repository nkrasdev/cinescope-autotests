from tests.clients.api_manager import ApiManager
from tests.models.movie_models import Movie
from tests.models.request_models import MovieCreate
from tests.models.response_models import GenreResponse
from tests.utils.resource_cleanup import ResourceRegistry


class MovieFactory:
    """Create movies and remove all tracked resources during fixture teardown."""

    def __init__(self, api_manager: ApiManager) -> None:
        self._api_manager = api_manager
        self._registry: ResourceRegistry[int] = ResourceRegistry(
            owner="movie_factory",
            resource="movie",
            delete=lambda movie_id: api_manager.movies_api.delete_movie(movie_id, expected_status=None),
        )
        self.mark_deleted = self._registry.mark_deleted
        self.cleanup = self._registry.cleanup

    def create(self, movie_payload: MovieCreate) -> Movie:
        response = self._api_manager.movies_api.create_movie(movie_payload, expected_status=201)
        if not isinstance(response, Movie):
            raise AssertionError(f"Создание фильма вернуло {type(response).__name__} вместо Movie")
        self._registry.track(response.id)
        return response


class GenreFactory:
    """Create genres and remove all tracked resources during fixture teardown."""

    def __init__(self, api_manager: ApiManager) -> None:
        self._api_manager = api_manager
        self._registry: ResourceRegistry[int] = ResourceRegistry(
            owner="genre_factory",
            resource="genre",
            delete=lambda genre_id: api_manager.movies_api.delete_genre(genre_id, expected_status=None),
        )
        self.mark_deleted = self._registry.mark_deleted
        self.cleanup = self._registry.cleanup

    def create(self, name: str) -> GenreResponse:
        response = self._api_manager.movies_api.create_genre({"name": name}, expected_status=201)
        if not isinstance(response, GenreResponse):
            raise AssertionError(f"Создание жанра вернуло {type(response).__name__} вместо GenreResponse")
        self._registry.track(response.id)
        return response

    def delete(self, genre_id: int) -> GenreResponse:
        response = self._api_manager.movies_api.delete_genre(genre_id, expected_status=200)
        if not isinstance(response, GenreResponse):
            raise AssertionError(f"Удаление жанра вернуло {type(response).__name__} вместо GenreResponse")
        self.mark_deleted(genre_id)
        return response
