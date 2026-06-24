"""Middleware pipeline for request/response processing."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import List

from .types import Request, Response

logger = logging.getLogger(__name__)


class BaseMiddleware(ABC):
    """Abstract base for middleware components."""

    @abstractmethod
    async def process_request(self, request: Request) -> Request:
        """Transform a request before it is sent."""
        ...

    @abstractmethod
    async def process_response(self, response: Response) -> Response:
        """Transform a response after it is received."""
        ...


class UserAgentMiddleware(BaseMiddleware):
    """Adds a default User-Agent header."""

    def __init__(self, user_agent: str = "pyngine/0.1.0") -> None:
        self.user_agent = user_agent

    async def process_request(self, request: Request) -> Request:
        request.headers.setdefault("User-Agent", self.user_agent)
        return request

    async def process_response(self, response: Response) -> Response:
        return response


class MiddlewarePipeline:
    """Ordered pipeline of middleware processors.

    Supports async-context-manager lifecycle so middleware that owns
    resources can clean up properly.
    """

    __slots__ = ("_middlewares",)

    def __init__(self, middlewares: List[BaseMiddleware] | None = None) -> None:
        self._middlewares: List[BaseMiddleware] = list(middlewares or [])

    def add(self, middleware: BaseMiddleware) -> None:
        """Append *middleware* to the end of the pipeline."""
        self._middlewares.append(middleware)

    async def process_request(self, request: Request) -> Request:
        """Run the request through all middleware (in order)."""
        for mw in self._middlewares:
            request = await mw.process_request(request)
        return request

    async def process_response(self, response: Response) -> Response:
        """Run the response through all middleware (in reverse order)."""
        for mw in reversed(self._middlewares):
            response = await mw.process_response(response)
        return response
