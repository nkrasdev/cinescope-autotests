from unittest.mock import Mock, patch

import pytest

from tests.clients.movies_api import MoviesAPI
from tests.models.response_models import MoviesPage


@pytest.mark.parametrize(("published", "wire_value"), [(False, "false"), (True, "true"), ("invalid", "invalid")])
def test_catalogue_serializes_publication_filter_without_mutating_input(published: bool | str, wire_value: str) -> None:
    session = Mock(headers={})
    client = MoviesAPI(session, base_url="https://example.test")
    response = Mock(status_code=200)
    response.json.return_value = {"movies": [], "count": 0, "page": 1, "pageSize": 10, "pageCount": 0}
    params = {"published": published, "pageSize": 10}

    with patch.object(client, "get", return_value=response) as get:
        page = client.get_movies(params=params)

    assert isinstance(page, MoviesPage)
    assert get.call_args.kwargs["params"] == {"published": wire_value, "pageSize": 10}
    assert params == {"published": published, "pageSize": 10}
