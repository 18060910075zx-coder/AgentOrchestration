import asyncio

import pytest
from starlette.requests import Request
from starlette.responses import Response

from src.api.middleware import AuthMiddleware


def make_request(path="/api/v2/agents", authorization=None):
    headers = []
    if authorization is not None:
        headers.append((b"authorization", authorization.encode("latin-1")))
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": path,
            "headers": headers,
            "query_string": b"",
            "server": ("testserver", 80),
            "scheme": "http",
            "client": ("127.0.0.1", 12345),
        }
    )


def test_auth_adds_audit_actor_only_for_authenticated_request():
    middleware = AuthMiddleware(app=None)
    request = make_request(authorization="Bearer secret-token")
    observed_actor = None

    async def call_next(received_request):
        nonlocal observed_actor
        observed_actor = received_request.state.audit_actor
        return Response(status_code=204)

    response = asyncio.run(middleware.dispatch(request, call_next))

    assert response.status_code == 204
    assert observed_actor.startswith("bearer:")
    assert "secret-token" not in observed_actor
    assert not hasattr(request.state, "audit_actor")


def test_auth_rejects_request_without_audit_actor_or_downstream_call():
    middleware = AuthMiddleware(app=None)
    request = make_request()
    downstream_called = False

    async def call_next(received_request):
        nonlocal downstream_called
        downstream_called = True
        return Response(status_code=204)

    response = asyncio.run(middleware.dispatch(request, call_next))

    assert response.status_code == 401
    assert not downstream_called
    assert not hasattr(request.state, "audit_actor")


def test_auth_clears_audit_actor_when_downstream_raises():
    middleware = AuthMiddleware(app=None)
    request = make_request(authorization="Bearer secret-token")

    async def call_next(received_request):
        assert hasattr(received_request.state, "audit_actor")
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        asyncio.run(middleware.dispatch(request, call_next))

    assert not hasattr(request.state, "audit_actor")
