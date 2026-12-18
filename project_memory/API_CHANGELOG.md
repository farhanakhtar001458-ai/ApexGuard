# API_CHANGELOG — changes to the HTTP/WebSocket surface

## 2026-12-18 — v0.1.0 → v0.4.0 (initial releases, all in one day)

### Added (v0.1.0 backend)
* `GET /api/health`, `GET /api/system/metrics`, `GET /api/system/model`
* Cameras: `GET/POST /api/cameras`, `GET/PUT/DELETE /api/cameras/{id}`, `POST /api/cameras/{id}/test`
* Calibration: CRUD on `/api/calibration/profiles`, `PUT …/{id}/validate`, `POST /api/calibration/preview`
* Analysis: `POST /api/videos/upload`, `POST/GET /api/analysis/jobs`,
  `GET /api/analysis/jobs/{id}`, `POST …/cancel`, `GET …/events`, `GET …/tracks`,
  `GET …/frame`, `GET /api/analysis/live-jobs`
* Events: `GET /api/events` (filters: page, page_size, risk, status, days,
  camera_id, cls, sort, order), `GET /api/events/{id}`, `PATCH …/status`,
  `GET …/evidence`, `GET …/thumb`, `GET /api/export/events.csv`
* Analytics: `GET /api/analytics/summary`, `GET /api/analytics/overview`,
  `GET /api/analytics/series?type=…` (risk_trend, hourly, class_dist, speed_dist,
  ttc_dist, pet_dist, camera_compare)
* Streaming: `WS /api/ws/jobs/{id}`, `WS /api/ws/system`, `GET /api/mjpeg/{id}`
* Settings: `GET/PUT /api/settings`
* Memory: `GET /api/memory/{overview,consistency,files,files/{path},session/latest,agents}`

### Changed
* (none breaking — API frozen for 0.4.x; any future change lands here first with
  a changelog entry and doc update)

### Notes for consumers
* Analytics series are returned as `{series, unit, points:[{bucket,value}]}`;
  empty periods are omitted (never zero-filled).
* `/api/system/model` keys: `loaded, detail, file, classes_supported,
  classes_available_now, input_size, conf_threshold, iou_threshold,
  last_infer_ms, note` (note: `classes_supported`, not `supported_classes`).
* Event risk objects always include `confidence` (data quality) and `factors`
  (human-readable) — clients should surface them.
