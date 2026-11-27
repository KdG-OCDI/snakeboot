"""The endpoints of a studio whose people sign in with a password or an e-mailed link."""

from pydantic import BaseModel

from snakeboot.rest import Redirect, Session, rest_controller, roles_allowed, route
from snakeboot.security import Principal


class SignInDTO(BaseModel):
    name: str
    password: str


class NoteDTO(BaseModel):
    text: str


@rest_controller("/session")
class SessionRestController:
    @route.post("/sign-in", public=True, status=204)
    def sign_in(self, body: SignInDTO, session: Session) -> None:
        if body.password != "secret":
            return
        session.sign_in(Principal(body.name, frozenset({"admin"} if body.name == "ann" else set())))

    @route.get("/link", public=True)
    def follow_link(self, token: str, session: Session) -> Redirect:
        session.sign_in(token.removeprefix("link-"))
        return Redirect("/campaigns", status=303)

    @route.get("/state", public=True)
    def begin_a_sign_in(self, session: Session) -> dict[str, object]:
        if session.get("state") is None:
            session.set("state", "s-42")
        return {"state": session.get("state"), "signed_in": session.principal is not None}

    @route.get("/me")
    def me(self, caller: Principal) -> dict[str, object]:
        return {"name": caller.name, "roles": sorted(caller.roles)}

    @route.post("/notes", status=201)
    def add_note(self, body: NoteDTO, caller: Principal) -> dict[str, str]:
        return {"by": caller.name, "text": body.text}

    @route.get("/admin")
    @roles_allowed("admin")
    def admin(self) -> dict[str, bool]:
        return {"admin": True}

    @route.post("/sign-out", status=204)
    def sign_out(self, session: Session) -> None:
        session.sign_out()
