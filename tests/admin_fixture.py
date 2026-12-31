"""Loopback-only legacy workflow harness. Real ingress covered in test_player."""

from types import SimpleNamespace

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from who_sings_that.web import ServerSettings
from who_sings_that.web import create_app as gameplay
from who_sings_that.web.private import STATIC, admin_routes


class AdminFixture:
    def __init__(self, app, state):
        self.app = app
        self.admin = FastAPI(openapi_url=None)
        self.admin.state = state
        admin_routes(self.admin)
        self.admin.mount("/static", StaticFiles(directory=STATIC))

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith(
            ("/admin", "/api/admin", "/static/admin")
        ):
            scope.setdefault("state", {})["listener"] = SimpleNamespace(
                id="fixture", administrator=True
            )
            return await self.admin(scope, receive, send)
        return await self.app(scope, receive, send)


def create_app(*args, **kwargs):
    app = gameplay(*args, **kwargs)
    app.add_middleware(AdminFixture, state=app.state)
    return app


if __name__ == "__main__":
    settings = ServerSettings.from_environment()
    uvicorn.run(
        create_app(settings),
        host="127.0.0.1",
        port=settings.bind_port,
        log_level="warning",
        proxy_headers=False,
    )
