"""A component with `scope="request"` is built once per HTTP call, and injected into components built once."""

from collections.abc import Iterator

import pytest

from snakeboot.boot.testing import TestApplication
from snakeboot.stereotype import RequestScopeNotActiveError, component
from snakeboot.stereotype.stereotypes import InvalidComponentError
from tests.stereotype.sample_request_scope.studio import (
    DatasetPort,
    SharedDatasetStore,
    StudioApplication,
    SummariseCampaign,
)


@pytest.fixture
def studio() -> Iterator[TestApplication]:
    with TestApplication.start(StudioApplication) as started:
        yield started


def test_a_call_builds_its_own_instance_once_and_the_next_call_another(studio: TestApplication) -> None:
    client = studio.client()

    first = client.get("/api/campaigns/penta/summary", headers={"Authorization": "Bearer ann"}).json()
    second = client.get("/api/campaigns/penta/summary", headers={"Authorization": "Bearer ann"}).json()

    assert (first["total"], second["total"]) == (6.0, 6.0)
    assert second["cache"] != first["cache"]
    assert studio.get(SharedDatasetStore).reads == 2, "once per call, though each call asked twice"


def test_a_choice_made_once_per_call_sees_the_caller_of_that_call(studio: TestApplication) -> None:
    client = studio.client()

    admin = client.get("/api/campaigns/penta/summary", headers={"Authorization": "Bearer admin"}).json()
    ann = client.get("/api/campaigns/penta/summary", headers={"Authorization": "Bearer ann"}).json()

    assert (admin["reference"], ann["reference"]) == ("draft", "published")


def test_outside_a_call_the_component_says_it_is_request_scoped(studio: TestApplication) -> None:
    with pytest.raises(RequestScopeNotActiveError, match="RequestScopedDatasetCache is request-scoped"):
        studio.get(SummariseCampaign).execute("penta")


def test_a_test_opens_a_request_scope_of_its_own(studio: TestApplication) -> None:
    with studio.request_scope():
        summary = studio.get(SummariseCampaign).execute("penta")
        assert studio.get(DatasetPort).dataset("penta") == [1.0, 2.0]

    assert (summary["total"], studio.get(SharedDatasetStore).reads) == (6.0, 1)


def test_a_scope_other_than_singleton_or_request_stops_the_start() -> None:
    with pytest.raises(InvalidComponentError, match='"singleton" or "request"'):
        component(scope="session")  # type: ignore[call-overload]
