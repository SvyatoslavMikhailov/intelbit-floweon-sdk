# Changelog

## [0.4.0] — 2026-12-12

### Добавлено

- `PluginHealth`: необязательные `level` (`ok` | `warning` | `blocked`), `reasons`
  (`[{code, message}]`) и `capabilities` (`{name: {available, reason}}`), метод `to_dict()`.
  `PluginHealth(healthy, message)` работает как раньше: `level` выводится из `healthy`.
  `healthy` — производное от `level`: `h.healthy = False` после конструктора даёт `blocked`.
  Причина строкой — её код; элементы `reasons`/`capabilities` другого вида отбрасываются,
  вердикт сохраняется; `available` — только настоящий `True` (строка `"false"` — недоступно).
  Ядро не запускает workflow пресета, пока его коннектор отвечает `blocked`;
  `warning` и недоступные возможности показываются в статусе и сводке.

### Изменено

- `PluginEntrypoint.health` отдаёт полное представление `PluginHealth`. Исключение в
  `health_check` возвращается данными (`level=warning`, причина `health_check_failed`),
  а не ошибкой IPC: опрос здоровья больше не открывает circuit breaker. Коннектор,
  возвращающий `bool` или объект с `healthy`/`message`, поддержан; плагин без `health_check` — `ok`;
  ответ другого типа — `warning`, `health_check_invalid`. Заданный `level` главнее `healthy`.
  Некорректный `_timeout_sec` — проверка без ограничения, а не ошибка IPC. `_timeout_sec` в payload
  ограничивает проверку (превышение — `warning`, `health_check_timeout`): зависшая проверка
  не держит слот быстрой полосы. Собственный `TimeoutError` проверки — `health_check_failed`.
- `PluginRunner.call`: отменённое вызывающим ожидание (свой, более короткий таймаут)
  освобождает запрос — `in_flight` не растёт.

## [0.3.1] — 2026-10-02

### Добавлено

- `NotifierPlugin.notify(notification) -> NotifyResult`: структурированное уведомление
  (`kind`, `dedup_key`, `title`, `body`, `severity`, `route {responsible_id, group_id,
  deadline_hours}`, `mode create|comment|send`, `external_id`, `crm_binding`, `context`);
  ответ `{action: created|commented|sent|skipped, external_id}`. Режим (создать задачу или
  дописать комментарий) выбирает ядро по своей дедупликации.
- `NotifierPlugin.status(external_id) -> {"open": bool}` — закрыта ли внешняя сущность.
- `NotifierPlugin.find(dedup_key) -> {"external_id"}` — ранее созданная открытая сущность
  для ключа: создание идемпотентно при потерянном ответе (таймаут, 5xx прокси).
- `PluginEntrypoint.notify/status/find` — ошибки канала данными `_error` (как у read/write).
- Типы `Notification`, `NotificationRoute`, `NotifyResult`.

### Устарело

- `NotifierPlugin.send(recipient, message)` — обёртка над `notify(mode=send)` с
  `DeprecationWarning`.

## [0.3.0] — 2026-10-02

### Изменено

- `PluginRunner`: в дочернем процессе — один долгоживущий event loop (поток) вместо
  `asyncio.run` на каждый вызов; состояние плагина (rate limiter клиента, asyncio-примитивы)
  живёт между вызовами.
- Конкурентные вызовы с correlation id вместо одного lock на плагин: семафор
  `max_concurrency` (по умолчанию 4) и быстрая полоса `fast_methods`
  (`subscribe`, `health`, `health_check`) — приём вебхука не ждёт долгую запись.
- `CircuitBreaker`: half-open после `cooldown_sec` (по умолчанию 30) — пробный вызов,
  успех закрывает breaker (раньше — только ручной reset); `health()` отдаёт `breaker`
  (`closed|open|half_open`), `in_flight`, `last_error`.
- Смерть дочернего процесса без ответа (краш, OOM) завершает ожидающие вызовы ошибкой,
  а не таймаутом.
- Перезапуск процесса (таймаут одного вызова, падение) завершает остальные вызовы в полёте
  `PluginRestartedError` (результат неизвестен) и засчитывается в breaker один раз;
  прерванный пробный вызов half-open (отмена, невалидный payload) не оставляет breaker
  в half-open.

### Добавлено

- `PluginEntrypoint` (`floweon_sdk.entrypoint`): контракт запуска ConnectorPlugin ядром —
  `cls(config)`, `read/write/subscribe/health/start/stop` с одним JSON-аргументом, ошибки
  коннектора возвращаются данными `{"_error": {type, message, transient, retry_safe_write}}`
  (`retry_safe_write` — запрос заведомо не дошёл: повтор записи безопасен; не открывают
  circuit breaker), отказ вебхука — `{"accepted": false, "status": 401|400}`.
  Перенесён из ядра Фловеона (`ConnectorAdapter`).

## [0.2.0] — 2026-10-02

### Изменено (breaking)

- Переименование river → floweon (имя продукта Интелбит.Фловеон, D-1 от 21.07.2026):
  пакет `river_sdk` → `floweon_sdk`, dist-имя `intelbit-river-sdk` → `intelbit-floweon-sdk`,
  репозиторий `intelbit-river-sdk` → `intelbit-floweon-sdk`. Меняется import-путь —
  потребителям нужно заменить `river_sdk` на `floweon_sdk`.

## [0.1.0]

- Первый публичный выпуск SDK (тогда — `intelbit-river-sdk`, пакет `river_sdk`;
  прежнее имя продукта — Интелбит:Река).
