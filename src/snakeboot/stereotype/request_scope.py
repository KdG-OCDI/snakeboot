from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Final, Literal, Self, override

from wireup import ScopedSyncContainer, SyncContainer, injectable

type Scope = Literal["singleton", "request"]
"""How many instances of a component there are: one for the application (`"singleton"`, the default), or one per HTTP
call (`"request"`), like Spring's `@Scope`."""

REQUEST_SCOPE_ATTRIBUTE: Final = "__snakeboot_request_scope__"
"""The mark of a request-scoped class: the `RequestScoped` that says by which type and qualifier it is asked for."""

_HIDDEN_QUALIFIER: Final = "snakeboot.request_scope"
"""The qualifier under which the container builds a request-scoped class itself; others receive its proxy."""

_CURRENT: Final[ContextVar["RequestScope | None"]] = ContextVar("snakeboot-request-scope", default=None)


class RequestScopeNotActiveError(RuntimeError):
    """Raised when a request-scoped component is used outside an HTTP call, like Spring's `IllegalStateException`
    "Scope 'request' is not active": by a command, a listener, a scheduled method or a thread of its own."""


@dataclass(frozen=True, slots=True)
class RequestScoped:
    """What `scope="request"` records on a class: the type and the qualifier under which others ask for it."""

    component_class: type
    as_type: type[Any] | None
    qualifier: str | None

    @property
    def hidden_qualifier(self) -> str:
        """The qualifier under which the container builds the class itself, once per call."""
        return f"{_HIDDEN_QUALIFIER}:{self.qualifier or ''}"

    def proxy_provider(self, container: Callable[[], SyncContainer]) -> Callable[[], object]:
        """Returns wireup's provider of the proxy that every other component receives, built once; `container` returns
        the container that builds the class itself, once per call."""
        declared = self

        def provide() -> object:
            return RequestScopedProxy(declared, container)

        provide.__name__ = provide.__qualname__ = f"provide_request_scoped_{self.component_class.__name__}"
        provide.__annotations__ = {"return": self.as_type or self.component_class}
        return injectable(provide, qualifier=self.qualifier)


def declare_request_scoped[C: type](component_class: C, *, as_type: type[Any] | None, qualifier: str | None) -> C:
    """Registers `component_class` as a component built once per HTTP call, and marks it for its proxy."""
    declared = RequestScoped(component_class, as_type, qualifier)
    setattr(component_class, REQUEST_SCOPE_ATTRIBUTE, declared)
    return injectable(component_class, lifetime="scoped", qualifier=declared.hidden_qualifier)


class RequestScope:
    """The components of one HTTP call, like the request scope of Spring's `RequestContextHolder`.

    The web binding opens it around every call, without knowing which components it holds; a request-scoped component
    is built the first time the call uses it, and dropped when the call ends. It lives in a context variable, so the
    threads of the call, which copy it, share it.
    """

    def __init__(self) -> None:
        self._scoped: dict[int, ScopedSyncContainer] = {}
        self._exits = ExitStack()

    @classmethod
    @contextmanager
    def opened(cls) -> Iterator[Self]:
        """Opens the scope of a call for the block, and closes it, with every component it built, afterwards."""
        scope = cls()
        token = _CURRENT.set(scope)
        try:
            yield scope
        finally:
            _CURRENT.reset(token)
            scope._exits.close()

    @classmethod
    def current(cls) -> "RequestScope":
        """Returns the scope of the call in hand, or raises `RequestScopeNotActiveError` outside one."""
        scope = _CURRENT.get()
        if scope is None:
            raise RequestScopeNotActiveError("No HTTP call runs on this thread.")
        return scope

    def component(self, declared: RequestScoped, container: SyncContainer) -> object:
        """Returns the instance of `declared` that `container` builds for this call, the first time the call asks."""
        scoped = self._scoped.get(id(container))
        if scoped is None:
            scoped = self._scoped[id(container)] = self._exits.enter_context(container.enter_scope())
        return scoped.get(declared.component_class, qualifier=declared.hidden_qualifier)


class RequestScopedProxy:
    """Stands in for a request-scoped component in every component built once, like Spring's scoped proxy.

    Every attribute it is asked for, a method or a field, is the one of the call's own instance; outside a call it
    raises `RequestScopeNotActiveError`.
    """

    __slots__ = ("_container", "_declared")

    def __init__(self, declared: RequestScoped, container: Callable[[], SyncContainer]) -> None:
        object.__setattr__(self, "_declared", declared)
        object.__setattr__(self, "_container", container)

    def __getattr__(self, name: str) -> Any:
        """Returns the attribute `name` of the call's own instance."""
        return getattr(self._target(), name)

    @override
    def __setattr__(self, name: str, value: object) -> None:
        setattr(self._target(), name, value)

    @override
    def __repr__(self) -> str:
        return f"<request-scoped {self._declared.component_class.__qualname__}>"

    def _target(self) -> object:
        declared: RequestScoped = object.__getattribute__(self, "_declared")
        container: Callable[[], SyncContainer] = object.__getattribute__(self, "_container")
        try:
            return RequestScope.current().component(declared, container())
        except RequestScopeNotActiveError as error:
            raise RequestScopeNotActiveError(
                f"{declared.component_class.__qualname__} is request-scoped: there is one per HTTP call, and no call "
                "runs here. A command, a listener, a scheduled method or a thread of its own works outside one."
            ) from error
