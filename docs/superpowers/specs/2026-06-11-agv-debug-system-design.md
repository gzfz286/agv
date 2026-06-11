# AGV Debug System Phase 1 Design

Date: 2026-06-11

## Goal

Build a field-focused AGV debug system that helps diagnose navigation issues,
API task dispatch failures, task bridge failures, and communication problems
without adding any control-path dependency.

Phase 1 focuses on:

- Real-time API call visibility in the existing Settings -> API Debug page.
- Detailed local JSONL logging for navigation, API, and task bridge events.
- A rolling human-readable summary for quick field inspection.
- A strict production mode that fully disables debug collection and debug event
  publishing.

## Non-Goals

- Do not build the ESP32-S3 LVGL secondary screen in Phase 1.
- Do not add UDP, MQTT, WebSocket, or other side-screen output in Phase 1.
- Do not publish movement commands from the debug system.
- Do not change Nav2 behavior, task execution policy, or lower-computer control
  logic as part of the logging work.
- Do not introduce a database or cloud monitoring platform.

## Existing Context

The project already has useful foundations:

- `src/agv_nav/agv_nav/nav_diagnostics_node.py` records navigation diagnostic
  data and supports a debug/production mode.
- `src/agv_nav/config/nav_diagnostics.yaml` defaults `debug_enabled` to `false`
  and persists mode state through `/home/ok/agv_ws/config/diagnostics_mode.json`.
- `src/agv_ui/src/pages/SettingsPage.cpp` exposes a Settings-page toggle for
  production/debug diagnostics mode.
- `src/agv_ui/src/pages/ApiDebugPage.cpp` already provides an API debug page
  with Base URL, token, preset API dropdown, request box, response box, GET/POST
  sending, JSON formatting, and POST confirmation.
- `src/agv_api/agv_api/http_server.py` owns the HTTP API dispatch boundary.
- `src/agv_api/agv_api/task_bridge.py` owns API-to-ROS task conversion and
  `/start_task` execution.

The design extends these pieces instead of replacing them.

## Operating Modes

Production mode is the safe default. It must disable all high-detail debug
collection and publishing.

Production mode behavior:

- Navigation diagnostic subscriptions and JSONL debug logging are stopped.
- API request/response debug events are not published.
- API request/response bodies are not written to debug JSONL logs.
- Task bridge debug events are not published.
- The API Debug page can still send manual requests, but it does not show a
  live third-party call feed.
- Only normal operational logs, safety mechanisms, hardware health checks, and
  error handling remain active.

Debug mode behavior:

- Navigation diagnostics can subscribe to high-detail topics and write JSONL
  logs.
- API request/response events are published to the UI and written to debug logs.
- Task bridge events are published and written to debug logs.
- The API Debug page shows both manual requests sent from the page and real
  third-party requests received by the AGV API server.
- A rolling `latest_debug_summary.txt` is maintained for field inspection.

Mode changes are recorded as `mode_change` events when debug logging is active.
When switching back to production, active debug writers flush and close their
files.

## Architecture

```text
Third-party scheduler / API Debug page
        |
        v
agv_api ApiHttpServer
        |
        +--> API debug event publisher
        |
        v
TaskStore / RosTaskExecutor / StartTask service
        |
        +--> task bridge debug event publisher

Nav2 / odom / IMU / TF / diagnostics
        |
        v
nav_diagnostics_node

Debug event topics
        |
        +--> API Debug page live call list
        +--> agv_debug_logger_node
              |
              +--> debug JSONL writer
              +--> latest_debug_summary.txt
```

The debug system is observational. It can subscribe, record, and display, but it
does not command the robot.

## Debug Event Model

Use compact JSON strings on ROS topics so C++ UI and Python nodes can share the
same event contract without adding custom message definitions in Phase 1.

Suggested topics:

```text
/agv_debug/mode
/agv_debug/api_events
/agv_debug/task_events
/agv_debug/nav_events
```

Every event has common fields:

```json
{
  "schema": 1,
  "t": 1778593000.123,
  "event": "api_response",
  "mode": "debug",
  "source": "third_party",
  "vehicleId": "AGV-01",
  "taskId": "API_TEST_001",
  "level": "info"
}
```

Event types:

- `api_request`: HTTP request reached `ApiHttpServer`.
- `api_response`: HTTP response returned to the caller.
- `api_rejected`: authentication, invalid JSON, invalid body, or dispatch
  rejection.
- `task_bridge`: API payload was converted into a ROS task or failed conversion.
- `task_start_result`: `/start_task` accepted, rejected, failed, or timed out.
- `nav_sample`: periodic navigation diagnostic sample while debug mode is active.
- `nav_flag`: navigation anomaly such as `ROTATE_LOOP`, `CMD_ODOM_MISMATCH`,
  `LOCALIZATION_JUMP`, `TF_DROPOUT`, or `REPLAN_STORM`.
- `mode_change`: production/debug mode changed.

## API Instrumentation

`ApiHttpServer` should capture request and response metadata around every
handled call when debug mode is enabled.

`api_request` fields:

```json
{
  "event": "api_request",
  "requestId": "api-20260611-000123",
  "source": "third_party",
  "remote": "192.168.4.10",
  "method": "POST",
  "path": "/api/v1/agv/tasks",
  "body": {
    "taskId": "API_TEST_001",
    "vehicleId": "AGV-01",
    "missionType": "MOVE_ONLY"
  }
}
```

`api_response` fields:

```json
{
  "event": "api_response",
  "requestId": "api-20260611-000123",
  "status": 200,
  "latencyMs": 42,
  "ok": true,
  "errorCode": "",
  "response": {
    "ok": true,
    "message": "task started"
  }
}
```

Request and response bodies are truncated before publishing if they exceed the
configured byte limit. The default limit should be 4096 bytes per body. Truncated
events include `truncated: true`.

Authentication failures and malformed JSON are still reported in debug mode, but
tokens and authorization headers are never logged.

## Task Bridge Instrumentation

`RosTaskExecutor` and related task conversion helpers should emit structured
task bridge events when debug mode is active.

Useful fields:

- `taskId`
- `missionType`
- `stepCount`
- requested point IDs
- resolved point coordinates
- semantic map ID
- `/start_task` service availability result
- service wait latency
- request latency
- accepted/rejected result
- rejection detail or timeout reason

This closes the field-debugging gap where the API returns a response but the
robot does not move. The log should make it clear whether the failure happened
at API validation, point resolution, task conversion, ROS service availability,
task manager rejection, navigation, or lower-computer execution.

## API Debug Page

Upgrade the existing API Debug page into a real-time API monitor while keeping
its current manual request workflow.

Layout:

```text
Base URL | Token | Preset API dropdown | Method | Path | Send

Request JSON
Response JSON

Live API Calls
Time | Source | Method | Path | Status | Latency | Task | Result
```

Behavior:

- Selecting a preset fills method, path, and request body.
- Pressing Send displays the exact outbound request in the request box.
- The response box displays the formatted response JSON and HTTP status.
- Third-party API calls appear in the live call list in real time.
- Selecting a live call fills the request box with the actual received request
  and the response box with the actual response.
- Rows are visually classified as success, warning, or failure using status code
  and event level.
- The page keeps an in-memory ring buffer of the latest 100 calls.
- In production mode, the live third-party call list is disabled and shows that
  API monitoring requires debug mode.
- POST operations from the page continue to require confirmation.

Manual API calls from the page should be marked `source: "api_debug_page"`.
Calls from external systems should be marked `source: "third_party"`.

## Local Logs

Create a dedicated Python node named `agv_debug_logger_node` as the single owner
of unified debug JSONL and summary files. It subscribes to the debug event topics
and follows the same persisted production/debug mode used by navigation
diagnostics.

Write debug logs under:

```text
/home/ok/agv_ws/log/agv_debug/
```

Files:

```text
debug_YYYYMMDD_HHMMSS.jsonl
debug_YYYYMMDD_HHMMSS_summary.txt
latest_debug_summary.txt
```

JSONL rules:

- One event per line.
- UTF-8 JSON.
- Compact separators for runtime efficiency.
- Flush periodically and on mode shutdown.
- Rotate by newest session count and total size.
- Default retention: newest 20 sessions or 200 MB total.

The summary file should include:

- Current mode.
- Last API request and response.
- Last API error.
- API counts by path and status class.
- Last task bridge result.
- Current navigation state.
- Active navigation flags.
- Counts and first/last timestamps for navigation flags.
- Last 20 important events.
- Log directory and current JSONL file path.

## Navigation Diagnostics

Keep the existing `nav_diagnostics_node` as the owner of navigation-specific
diagnostics. Extend it only where needed:

- Publish selected `nav_flag` events to `/agv_debug/nav_events` in debug mode.
- Retain its existing navigation JSONL behavior as the navigation-specific
  detailed log, and publish compact events to `agv_debug_logger_node` for the
  unified field log.
- Keep existing detailed fields for TF, odom, IMU, plan, goal, command velocity,
  localization jumps, costmap blockage, and duplicate graph checks.

The navigation debug system remains read-only.

## Safety and Performance

- Debug event publishing and logging must be non-blocking relative to API
  response handling and navigation control.
- If a debug publisher, log writer, or UI subscriber fails, the API response and
  robot operation continue.
- Debug logging errors are reported as warnings but do not stop the robot.
- Debug mode is intended for field diagnostics, not continuous production use.
- Production mode must not retain hidden debug subscriptions that consume
  high-rate topics.
- Secrets are not logged. Authorization headers and tokens are excluded.

## Testing

Add focused source and behavior tests:

- API server emits request/response debug events only in debug mode.
- API server does not log authorization headers or bearer tokens.
- Malformed JSON and auth failures produce safe debug events in debug mode.
- Task bridge emits accepted, rejected, unavailable, and timeout events.
- API Debug page has a live call list and subscribes to API debug events.
- Selecting a live call fills request and response views.
- Production mode disables live API monitoring.
- `nav_diagnostics_node` remains read-only and defaults to production mode.
- Debug log files and summaries are written only in debug mode.
- Existing API endpoint behavior remains unchanged.

Manual field validation:

- Start in production mode and confirm no debug JSONL session is created.
- Switch to debug mode and confirm `latest_debug_summary.txt` appears.
- Send a GET from the API Debug page and confirm request/response display.
- Send a third-party POST task request and confirm it appears in the live list.
- Trigger a bad point ID and confirm the UI and logs identify point resolution.
- Stop `/start_task` or task manager and confirm service failure is visible.
- Trigger or simulate a navigation flag and confirm it appears in summary.
- Switch back to production mode and confirm logging stops.

## Implementation Phases

Phase 1A: API debug event plumbing

- Add a small debug event publisher interface in `agv_api`.
- Instrument `ApiHttpServer` around request parsing, dispatch, and response.
- Instrument auth failure and invalid JSON paths.
- Keep behavior unchanged when debug mode is off.

Phase 1B: Task bridge event plumbing

- Emit task conversion, point resolution, service wait, timeout, rejection, and
  acceptance events.
- Include enough context to identify whether the failure is API, semantic map,
  ROS service, task manager, or navigation.

Phase 1C: UI live API monitor

- Extend `RosBridge` to subscribe to API debug events.
- Extend `ApiDebugPage` with a live call table and row selection.
- Keep the existing preset request flow.
- Gate live monitoring display by production/debug mode.

Phase 1D: Unified debug logs and summary

- Create `agv_debug_logger_node` as the single owner of unified debug JSONL and
  summary files.
- Subscribe to API, task bridge, navigation, and mode events.
- Write JSONL and rolling summary.
- Rotate logs.
- Add a diagnostic package export script for field support.

Phase 1E: Verification and deployment notes

- Add tests.
- Document field workflow in `docs/agv_debug_system_workflow.md`.
- Validate mode switching on the target AGV.

## Acceptance Criteria

- In production mode, debug JSONL logs are not created and live third-party API
  monitoring is disabled.
- In debug mode, the API Debug page shows both self-sent and third-party API
  calls in real time.
- Selecting a call displays the exact request body and response body.
- API status, latency, task ID, path, and result are visible without opening log
  files.
- The local JSONL log identifies API failures, task bridge failures, and
  navigation flags with timestamps.
- `latest_debug_summary.txt` gives a quick answer to "what failed most recently?"
- Existing API endpoints remain compatible with the current V1.4 protocol.
- The debug system never publishes AGV motion commands.
