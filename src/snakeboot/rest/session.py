from collections.abc import Mapping
from typing import Protocol, override

from snakeboot.security import Principal


class SessionWriter(Protocol):
    """Keeps what an endpoint changed of a `Session`, as the web binding does for the session of a call."""

    def signed_in(self, session: "Session") -> None:
        """Keeps `session` under a new id, with a new CSRF token, and forgets the old one."""

    def signed_out(self) -> None:
        """Forgets the session, and ends its cookies."""

    def changed(self, session: "Session") -> None:
        """Keeps the attributes of `session`."""


class Session:
    """The sign-in session of a browser, like Spring's `HttpSession`: an endpoint takes it as a parameter.

        @route.post("/sign-in", public=True, status=204)
        def sign_in(self, body: SignInDTO, session: Session) -> None:
            account = self._accounts.verify(body.email, body.password)
            session.sign_in(Principal(account.id, roles=account.roles))

        @route.get("/sign-in/link", public=True)
        def follow_link(self, token: str, session: Session) -> Redirect:
            session.sign_in(self._links.verify(token))
            return Redirect("/")

    `sign_in` signs a principal in: the session gets a new id, against session fixation, and a new CSRF token; every
    later call of the browser is made by that principal, as with a bearer token, until `sign_out` or the timeout of
    `[server.session]`. A few attributes, values JSON can hold, travel with the session, signed in or not (the state of
    a sign-in with an identity provider, the account in use): `get`, `set` and `remove`. The web binding fills the
    parameter and keeps every change at once; a test calls the method with a `Session()` of its own.
    """

    def __init__(
        self,
        principal: Principal | None = None,
        attributes: Mapping[str, object] | None = None,
        *,
        writer: SessionWriter | None = None,
    ) -> None:
        self._principal = principal
        self._attributes = dict(attributes or {})
        self._writer = writer

    @property
    def principal(self) -> Principal | None:
        """Who signed in, or None."""
        return self._principal

    @property
    def attributes(self) -> Mapping[str, object]:
        """Every attribute of the session, by name."""
        return dict(self._attributes)

    def sign_in(self, principal: Principal | str) -> None:
        """Signs `principal` in (an id alone is a principal without roles), under a new session id."""
        self._principal = principal if isinstance(principal, Principal) else Principal(principal)
        if self._writer is not None:
            self._writer.signed_in(self)

    def sign_out(self) -> None:
        """Ends the session: its principal and its attributes are gone, and so are its cookies."""
        self._principal = None
        self._attributes.clear()
        if self._writer is not None:
            self._writer.signed_out()

    def get(self, name: str) -> object | None:
        """Returns the attribute `name`, or None."""
        return self._attributes.get(name)

    def set(self, name: str, value: object) -> None:
        """Keeps `value`, which JSON can hold, as the attribute `name`."""
        self._attributes[name] = value
        if self._writer is not None:
            self._writer.changed(self)

    def remove(self, name: str) -> None:
        """Forgets the attribute `name`."""
        if self._attributes.pop(name, None) is not None and self._writer is not None:
            self._writer.changed(self)

    @override
    def __repr__(self) -> str:
        return f"Session(principal={self._principal!r}, attributes={sorted(self._attributes)!r})"
