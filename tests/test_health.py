"""PluginHealth 0.4.0: уровни, причины, возможности; entrypoint.health."""

import asyncio
from typing import Any

import pytest

from floweon_sdk.connector import PluginHealth
from floweon_sdk.entrypoint import PluginEntrypoint

TARGET = "floweon_sdk._test_connector:HealthConnector"


def _health(spec: Any, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    entry = PluginEntrypoint(TARGET, {"health": spec})
    return asyncio.run(entry.health(payload or {}))


class TestPluginHealth:
    def test_legacy_defaults(self) -> None:
        assert PluginHealth(True).level == "ok"
        assert PluginHealth(False, "down").level == "blocked"

    def test_warning_is_healthy(self) -> None:
        h = PluginHealth(True, level="warning", reasons=[{"code": "untested", "message": "m"}])
        assert h.to_dict()["reasons"] == [{"code": "untested", "message": "m"}]

    @pytest.mark.parametrize(("healthy", "level"), [(True, "blocked"), (False, "ok")])
    def test_level_wins_over_healthy(self, healthy: bool, level: str) -> None:
        h = PluginHealth(healthy, level=level)
        assert h.level == level
        assert h.healthy is (level != "blocked")

    def test_unknown_level_rejected(self) -> None:
        with pytest.raises(ValueError, match="level must be"):
            PluginHealth(True, level="degraded")

    def test_capabilities_normalized(self) -> None:
        h = PluginHealth(True, capabilities={"order.write": {"available": 0}})
        assert h.to_dict()["capabilities"] == {"order.write": {"available": False, "reason": ""}}


class TestEntrypointHealth:
    def test_legacy_plugin_health(self) -> None:
        result = _health({"healthy": False, "message": "base_url не задан"})
        assert result["healthy"] is False
        assert result["level"] == "blocked"
        assert result["message"] == "base_url не задан"

    def test_bool_result(self) -> None:
        assert _health(True)["level"] == "ok"
        assert _health(False)["level"] == "blocked"

    def test_structured(self) -> None:
        result = _health(
            {
                "healthy": True,
                "level": "warning",
                "capabilities": {"stock.read": {"available": False, "reason": "no register"}},
            }
        )
        assert result["level"] == "warning"
        assert result["capabilities"]["stock.read"] == {
            "available": False,
            "reason": "no register",
        }

    def test_exception_is_data_not_error(self) -> None:
        result = _health("raise")
        assert result["healthy"] is True
        assert result["level"] == "warning"
        assert result["reasons"] == [{"code": "health_check_failed", "message": "ConnectionError"}]

    def test_hanging_check_bounded_by_payload_timeout(self) -> None:
        result = _health("hang", {"_timeout_sec": 0.1})
        assert result["level"] == "warning"
        assert result["reasons"][0]["code"] == "health_check_timeout"

    def test_plugin_without_health_check_is_ok(self) -> None:
        entry = PluginEntrypoint("floweon_sdk._test_connector:EchoNotifier", {})
        assert asyncio.run(entry.health({}))["level"] == "ok"

    def test_invalid_result_is_data_not_error(self) -> None:
        result = _health({"healthy": True, "reasons": ["not a dict"]})
        assert result["level"] == "warning"
        assert result["reasons"][0]["code"] == "health_check_invalid"

    @pytest.mark.parametrize("budget", ["10s", None, -1, [1]])
    def test_bad_timeout_budget_is_ignored(self, budget: Any) -> None:
        assert _health(True, {"_timeout_sec": budget})["level"] == "ok"
