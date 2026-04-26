"""JWT authentication middleware."""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

# Public paths that don't require authentication
PUBLIC_PATHS = {
    "/",
    "/health",
    "/ready",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/reset-password",
}


class AuthMiddleware(BaseHTTPMiddleware):
    """Middleware that logs auth status (actual enforcement is in dependencies)."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Auth enforcement is handled by FastAPI Depends, not middleware
        # This middleware only adds user info to request state for logging
        request.state.user_id = None
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            request.state.has_token = True
        else:
            request.state.has_token = False
        return await call_next(request)
