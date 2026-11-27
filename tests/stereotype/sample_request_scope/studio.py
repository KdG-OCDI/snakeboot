"""A studio that reads a dataset once per call, and chooses the reference data once per call from its caller."""

import itertools
from abc import ABC, abstractmethod
from typing import override

from snakeboot.component_scan import application_root
from snakeboot.rest import BearerAuthentication, rest_controller, route
from snakeboot.security import Principal, SecurityContext
from snakeboot.stereotype import component, repository, service

_BUILT = itertools.count(1)


@application_root
class StudioApplication:
    """Its use case asks the dataset twice in one call; the store answers once per call."""


class DatasetStore:
    """Counts how often a dataset is read."""

    def __init__(self) -> None:
        self.reads = 0

    def read(self, name: str) -> list[float]:
        self.reads += 1
        return [1.0, 2.0] if name == "penta" else []


@component
class SharedDatasetStore(DatasetStore):
    """The store every call reads from: one for the application."""


class DatasetPort(ABC):
    @abstractmethod
    def dataset(self, name: str) -> list[float]: ...


@repository(as_type=DatasetPort, scope="request")
class RequestScopedDatasetCache(DatasetPort):
    """Reads a dataset once per call, however often the call asks."""

    def __init__(self, store: SharedDatasetStore) -> None:
        self._store = store
        self._read: dict[str, list[float]] = {}
        self.number = next(_BUILT)

    @override
    def dataset(self, name: str) -> list[float]:
        if name not in self._read:
            self._read[name] = self._store.read(name)
        return self._read[name]


@component(scope="request")
class ReferenceDataChoice:
    """The version of the reference data this call uses: the draft for an admin who tries it out."""

    def __init__(self) -> None:
        caller = SecurityContext.current()
        self.version = "draft" if caller is not None and caller.has_role("admin") else "published"


@service
class SummariseCampaign:
    """A use case built once, which uses the components of the call in hand."""

    def __init__(self, datasets: DatasetPort, choice: ReferenceDataChoice) -> None:
        self._datasets = datasets
        self._choice = choice

    def execute(self, name: str) -> dict[str, object]:
        total = sum(self._datasets.dataset(name)) + sum(self._datasets.dataset(name))
        return {"total": total, "reference": self._choice.version, "cache": self._datasets.number}  # type: ignore[attr-defined]


class StudioTokens(BearerAuthentication):
    @override
    def authenticate(self, token: str) -> Principal | None:
        return Principal(token, frozenset({"admin"})) if token == "admin" else Principal(token)


@rest_controller("/campaigns")
class CampaignRestController:
    def __init__(self, summarise: SummariseCampaign) -> None:
        self._summarise = summarise

    @route.get("/{name}/summary")
    def summary(self, name: str) -> dict[str, object]:
        return self._summarise.execute(name)
