from collections.abc import Sequence
from typing import override

from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send


class ProbedTrustedHostMiddleware(TrustedHostMiddleware):
    """Answers only the host names of `[server] allowed_hosts`, except on the paths of the platform's probes.

    A browser names the host it asked for; a refused name protects against DNS rebinding. A probe of the platform
    (Docker's HEALTHCHECK, Kubernetes's kubelet) names the container's own address or `localhost` instead, which no
    `allowed_hosts` of a public service lists: the health answers any name, like Spring Boot's actuator, which filters
    no hosts. It tells whether the service is UP, nothing more.
    """

    def __init__(self, app: ASGIApp, allowed_hosts: Sequence[str], probe_paths: frozenset[str]) -> None:
        super().__init__(app, allowed_hosts=allowed_hosts)
        self._probe_paths = probe_paths

    @override
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"] in self._probe_paths:
            await self.app(scope, receive, send)
            return
        await super().__call__(scope, receive, send)
