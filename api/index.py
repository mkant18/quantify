"""Vercel Python serverless entrypoint wrapping FastAPI `api.main.app` under `/api/*`."""
import os
from urllib.parse import parse_qsl, urlencode

from api.main import app as _fastapi_app


class StripApiPrefix:
    """Restore original `/route` path from Vercel rewrite `__vpath` or strip `/api` prefix."""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            # Vercel sends the project's OIDC token with each invocation; RemoteEmbedder uses it to call AI Gateway.
            oidc = dict(scope.get("headers") or []).get(b"x-vercel-oidc-token")
            if oidc:
                os.environ["VERCEL_OIDC_TOKEN"] = oidc.decode("latin-1")
            qs = scope.get("query_string", b"").decode("latin-1")
            params = parse_qsl(qs, keep_blank_values=True)
            vpath = next((v for k, v in params if k == "__vpath"), None)
            if vpath is not None:
                remaining = [(k, v) for k, v in params if k != "__vpath"]
                new_path = vpath if vpath.startswith("/") else f"/{vpath}"
                scope = {
                    **scope,
                    "path": new_path,
                    "raw_path": new_path.encode("latin-1"),
                    "query_string": urlencode(remaining).encode("latin-1"),
                }
            else:
                path = scope.get("path", "")
                if path == "/api":
                    scope = {**scope, "path": "/"}
                elif path.startswith("/api/"):
                    scope = {**scope, "path": path[4:]}
        await self.asgi_app(scope, receive, send)


app = StripApiPrefix(_fastapi_app)
