"""Tests for type definitions, descriptors, and dataclasses."""

import pytest
from pyngine.types import (
    Request,
    Response,
    Item,
    ProxyInfo,
    CrawlStats,
    PositiveInt,
    BoundedFloat,
    HttpMethod,
    SpiderState,
    ExportFormat,
)


class TestDescriptors:
    def test_positive_int_valid(self) -> None:
        class Cfg:
            workers = PositiveInt("workers")
        c = Cfg()
        c.workers = 4
        assert c.workers == 4

    def test_positive_int_invalid(self) -> None:
        class Cfg:
            workers = PositiveInt("workers")
        c = Cfg()
        with pytest.raises(ValueError):
            c.workers = 0
        with pytest.raises(ValueError):
            c.workers = -1

    def test_bounded_float_valid(self) -> None:
        class Cfg:
            rate = BoundedFloat("rate", lo=0.0, hi=1.0)
        c = Cfg()
        c.rate = 0.5
        assert c.rate == 0.5

    def test_bounded_float_invalid(self) -> None:
        class Cfg:
            rate = BoundedFloat("rate", lo=0.0, hi=1.0)
        c = Cfg()
        with pytest.raises(ValueError):
            c.rate = 1.5


class TestDataclasses:
    def test_request_defaults(self) -> None:
        req = Request(url="http://example.com")
        assert req.method == HttpMethod.GET
        assert req.priority == 0
        assert req.created_at > 0

    def test_response_ok(self) -> None:
        resp = Response(
            url="http://example.com",
            status=200,
            headers={},
            body=b"ok",
            text="ok",
        )
        assert resp.ok

    def test_response_not_ok(self) -> None:
        resp = Response(
            url="http://example.com",
            status=404,
            headers={},
            body=b"",
            text="",
        )
        assert not resp.ok

    def test_proxy_info_invalid(self) -> None:
        with pytest.raises(ValueError):
            ProxyInfo(url="not-a-url")

    def test_crawl_stats(self) -> None:
        stats = CrawlStats()
        assert stats.requests_made == 0
        assert stats.elapsed >= 0
        assert stats.requests_per_second == 0.0

    def test_item(self) -> None:
        item = Item(data={"key": "value"}, source_url="http://example.com")
        assert item.data["key"] == "value"


class TestEnums:
    def test_http_method_values(self) -> None:
        assert HttpMethod.GET.value == "GET"

    def test_spider_states(self) -> None:
        assert SpiderState.IDLE != SpiderState.RUNNING

    def test_export_formats(self) -> None:
        assert ExportFormat.JSON.value == "json"
