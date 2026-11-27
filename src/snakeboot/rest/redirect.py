from dataclasses import KW_ONLY, dataclass
from typing import Final

REDIRECT_STATUSES: Final = frozenset({301, 302, 303, 307, 308})
"""The statuses that send a browser on to another URL."""


@dataclass(frozen=True, slots=True)
class Redirect:
    """What an endpoint returns to send the browser on to `location`, like Spring MVC's `"redirect:/"`.

        @route.get("/sign-in/link", public=True)
        def follow_link(self, token: str, session: Session) -> Redirect:
            session.sign_in(self._links.verify(token))
            return Redirect("/")

    The answer is 302 Found, Spring's own, with `Location`; `status=303` sends the browser on with a GET after a
    form's POST, 307 and 308 keep the method. `location` is a path of the application or a URL; where it points is the
    endpoint's choice, so a location taken from the call (a `next` parameter) is checked before it is followed.
    """

    location: str
    _: KW_ONLY
    status: int = 302

    def __post_init__(self) -> None:
        """Refuses a location no `Location` header can carry, and a status that sends no browser on."""
        if not self.location or any(character in self.location for character in "\r\n"):
            raise ValueError(f"A Redirect names a location on one line, got {self.location!r}.")
        if self.status not in REDIRECT_STATUSES:
            raise ValueError(f"A Redirect answers 301, 302, 303, 307 or 308, got {self.status}.")
