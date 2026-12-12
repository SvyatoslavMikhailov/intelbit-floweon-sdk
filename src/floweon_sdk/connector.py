from abc import ABC, abstractmethod
from typing import Any

from floweon_sdk.manifest import PluginManifest


class PluginContext:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config


HEALTH_LEVELS = ("ok", "warning", "blocked")


class PluginHealth:
    """Здоровье плагина для ядра (`/readyz`, `floweon status`, сводка).

    `healthy` и `message` — прежний контракт. Необязательные поля (0.4.0):

    - `level`: `ok` | `warning` | `blocked`. По умолчанию выводится из `healthy`
      (`True` → `ok`, `False` → `blocked`); заданный `level` главнее `healthy`
      (`healthy` выводится из него — запрет не теряется из-за несогласованной пары).
      `warning` — работать можно, но человеку
      нужно знать (например, версия внешней системы новее проверенной). `blocked` —
      ядро не запускает workflow пресета, пока состояние не изменится.
    - `reasons`: причины — `[{"code": str, "message": str}]`.
    - `capabilities`: возможности внешней системы — `{name: {"available": bool,
      "reason": str}}`; недоступная возможность показывается отдельной строкой.
    """

    def __init__(
        self,
        healthy: bool,
        message: str = "",
        *,
        level: str | None = None,
        reasons: list[dict[str, str]] | None = None,
        capabilities: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        self.level = ("ok" if healthy else "blocked") if level is None else level
        self.message = message
        self.reasons = list(reasons or [])
        self.capabilities = dict(capabilities or {})

    @property
    def level(self) -> str:
        return self._level

    @level.setter
    def level(self, value: str) -> None:
        if value not in HEALTH_LEVELS:
            raise ValueError(f"level must be one of {HEALTH_LEVELS}, got {value!r}")
        self._level = value

    @property
    def healthy(self) -> bool:
        """Производное от `level`: пара не расходится и после изменения атрибутов."""
        return self._level != "blocked"

    @healthy.setter
    def healthy(self, value: bool) -> None:
        # Стиль 0.3.x: `h = PluginHealth(True); h.healthy = False` — запрет не теряется.
        if not value:
            self._level = "blocked"
        elif self._level == "blocked":
            self._level = "ok"

    def to_dict(self) -> dict[str, Any]:
        """JSON-представление для IPC (ответ метода `health` точки входа).

        Причина строкой — это её код; элементы другого вида отбрасываются: кривые
        `reasons`/`capabilities` не должны стоить вердикта.
        """
        reasons = []
        for r in self.reasons:
            if isinstance(r, str):
                reasons.append({"code": r, "message": ""})
            elif isinstance(r, dict):
                reasons.append(
                    {"code": str(r.get("code", "")), "message": str(r.get("message", ""))}
                )
        return {
            "healthy": self.healthy,
            "message": str(self.message),
            "level": self.level,
            "reasons": reasons,
            "capabilities": {
                str(name): {
                    # Только настоящий True: строка "false" — не «доступно».
                    "available": cap.get("available") is True,
                    "reason": str(cap.get("reason", "")),
                }
                for name, cap in self.capabilities.items()
                if isinstance(cap, dict)
            },
        }


class BasePlugin(ABC):
    """Базовый класс плагина (ADR-006 v1.1).

    Контракт subprocess-изоляции: плагин может быть убит в любой момент;
    не держи открытые соединения между вызовами; сбрасывай состояние при каждом call.
    Все методы должны быть idempotent: повторный вызов с тем же payload даёт тот же результат.
    """

    manifest: PluginManifest

    async def init(self, context: PluginContext) -> None:  # noqa: B027
        pass

    @abstractmethod
    async def start(self) -> None:
        """Инициализировать ресурсы. Idempotent; не держи соединения между вызовами."""
        ...

    @abstractmethod
    async def stop(self) -> None:
        """Освободить ресурсы. Может быть вызван в любой момент без предупреждения."""
        ...

    async def health_check(self) -> PluginHealth:
        return PluginHealth(healthy=True)

    async def reload(self, new_config: dict[str, Any]) -> None:
        await self.stop()
        await self.init(PluginContext(new_config))
        await self.start()


class ConnectorPlugin(BasePlugin, ABC):
    """Базовый класс для плагинов-коннекторов (ADR-006).

    Коннектор обеспечивает чтение/запись во внешнюю систему (1C, Ozon, HTTP и др.).
    Все методы idempotent; не держи соединения между вызовами; flush при каждом call.
    """

    @abstractmethod
    async def read(self, entity: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        """Прочитать записи из внешней системы. Idempotent."""
        ...

    @abstractmethod
    async def write(self, entity: str, data: dict[str, Any]) -> dict[str, Any]:
        """Записать данные во внешнюю систему. Idempotent."""
        ...
