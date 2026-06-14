# ESP32 Codex Bridge Design

## Goal

Build an implicit Codex terminal for the ESP32-S3 3.5 inch capacitive touch kit. The ESP32 should connect to a PC bridge over Wi-Fi, show recent Codex sessions, let the user select one session, continuously receive filtered non-code conversation content, and send Chinese text input back to Codex through the PC bridge.

Codex should run as a background capability on the PC. The ESP32 must not depend on a visible or focused Codex desktop window.

## Source Fit

The kit source under the vendor ESP32-S3 N16R8 3.5 inch touch screen kit directory is suitable:

- `lvgl.zip` includes LVGL V8, ST7796 LCD support, GT9xxx capacitive touch support, `lv_textarea`, `lv_keyboard`, `lv_ime_pinyin`, and `lv_font_simsun_16_cjk`.
- `communication_routines.zip` includes Wi-Fi STA/AP plus UDP, TCP client, and TCP server socket examples.
- The default LVGL sdkconfig has `CONFIG_LV_USE_TEXTAREA=y` and `CONFIG_LV_USE_KEYBOARD=y`, but `CONFIG_LV_USE_IME_PINYIN` and `CONFIG_LV_FONT_SIMSUN_16_CJK` are not enabled. The firmware must enable both for Chinese pinyin input and display.

Because ESP-IDF examples in this kit warn that projects should live in an English-only path, implementation should copy the chosen base example into an English path such as `E:/esp32_codex_bridge/firmware`.

## Architecture

```text
ESP32-S3 touch screen
  - session list
  - filtered conversation display
  - LVGL pinyin text input
  - Wi-Fi TCP client
        |
        | JSON lines over TCP
        v
PC Codex Bridge
  - ESP32 connection server
  - session registry
  - Codex app-server client
  - content filter
  - event fanout
        |
        | JSON-RPC over stdio or local WebSocket
        v
Codex app-server
  - thread/start
  - thread/resume
  - turn/start
  - turn/steer
  - streamed turn notifications
```

The first implementation should use ESP32 as a TCP client and the PC as the TCP server. This avoids exposing a service on the ESP32 and makes reconnection easier.

## PC Bridge Responsibilities

The PC bridge owns all Codex-specific behavior:

- Start or connect to `codex app-server` in the background.
- Maintain a local session registry mapping `session_id` to Codex `threadId`.
- Expose recent bridge-managed sessions to ESP32.
- Resume the selected Codex thread before sending user input.
- Stream Codex events and filter them before sending content to ESP32.
- Prevent code, diffs, command logs, tool logs, and sensitive data from being shown on ESP32.
- Keep session state when ESP32 disconnects or reboots.

The first version should only list sessions created or registered by the bridge. Importing arbitrary Codex desktop history is out of scope for the first version.

## ESP32 Responsibilities

The ESP32 owns only the local user experience:

- Connect to Wi-Fi and then to the PC bridge.
- Request the recent session list.
- Let the user select a session by touch.
- Show the selected session title and status.
- Continuously display filtered non-code conversation content.
- Provide a pinyin input area and send submitted text to the bridge.
- Reconnect automatically and rejoin the last selected session when possible.

The ESP32 should not parse Codex transcripts, inspect tool events, or decide what is sensitive. It should render only bridge-approved messages.

## ESP32 Screens

### Connection Screen

Shows Wi-Fi and bridge connection state:

- Connecting Wi-Fi
- Connecting bridge
- Connected
- Disconnected, retrying

### Session List Screen

Requests and displays recent sessions:

```text
Select session

[Navigation debug]       idle      15:20
[ESP32 bridge]           running   14:58
[Map workflow]           idle      yesterday

[New Session] [Refresh]
```

The list should show at most five recent sessions in the first version. A short code may be displayed as a fallback, but normal flow should use touch selection rather than manual code entry.

### Conversation Screen

Shows:

- Session title
- Status: idle, running, waiting, error, disconnected
- Filtered message list
- Pinyin input text area
- Send, clear, back, and refresh actions

Long messages should be wrapped and scrollable. The ESP32 should keep only a small local display buffer, such as the last 20 filtered messages or a fixed byte budget.

## Protocol

Use UTF-8 JSON Lines over TCP. Each message is one JSON object followed by `\n`.

### ESP32 to PC

List sessions:

```json
{"type":"list_sessions","limit":5}
```

Join session:

```json
{"type":"join","session_id":"s001"}
```

Create session:

```json
{"type":"create_session","title":"ESP32 session"}
```

Send input:

```json
{"type":"input","session_id":"s001","text":"continue the previous topic"}
```

Stop active turn:

```json
{"type":"stop","session_id":"s001"}
```

Heartbeat:

```json
{"type":"ping","device_id":"esp32-main"}
```

### PC to ESP32

Session list:

```json
{
  "type":"sessions",
  "items":[
    {"session_id":"s001","title":"Navigation debug","status":"idle","updated_at":"15:20"},
    {"session_id":"s002","title":"ESP32 bridge","status":"running","updated_at":"14:58"}
  ]
}
```

Join result:

```json
{"type":"joined","session_id":"s001","title":"Navigation debug","status":"idle"}
```

Filtered message:

```json
{"type":"message","session_id":"s001","role":"assistant","text":"I reviewed this part. The main issue is in the navigation parameter configuration.","filtered":true}
```

Status update:

```json
{"type":"status","session_id":"s001","status":"running","text":"Codex is working"}
```

Error:

```json
{"type":"error","session_id":"s001","message":"Bridge lost connection to Codex"}
```

Large texts should be split into chunks:

```json
{"type":"message_chunk","session_id":"s001","message_id":"m123","index":0,"total":3,"text":"..."}
```

## Filtering Rules

The bridge should send only:

- User input text.
- Codex normal prose replies.
- Short progress/status messages.
- Conversation title and state.
- Summaries that do not include code.

The bridge should suppress:

- Markdown fenced code blocks.
- Inline code-heavy fragments when possible.
- Diffs and patches.
- Shell command output.
- File contents and long path listings.
- Tool-call details, command execution details, file change events, and MCP logs.
- Secrets or values matching token/key patterns.

If an assistant message is mostly code, the bridge should send a short replacement message:

```json
{"type":"message","session_id":"s001","role":"assistant","text":"This reply contains code and is kept on the PC. ESP32 summary: navigation parameters and tests need updates.","filtered":true}
```

Filtering is a PC bridge responsibility. ESP32 should not rely on local filtering for safety.

## Codex Integration

Use `codex app-server` as the preferred integration path. The bridge should initialize once, create or resume a thread, start turns with ESP32 input, and read streamed notifications. The bridge can use `item/agentMessage/delta` for live text display and `turn/completed` for final status.

`codex exec` is acceptable for a simpler one-shot prototype, but it is less suitable for a persistent multi-session terminal because app-server gives clearer thread, turn, and event primitives.

UI automation against the Codex desktop input box is out of scope for this design. It is too dependent on focus, window state, input method behavior, and desktop UI changes.

## Security

The bridge should bind only to the local LAN interface needed for ESP32 access and should not expose the bridge port to the public internet.

The first version should support a device token:

```json
{"type":"hello","device_id":"esp32-main","token":"configured-token"}
```

The bridge should reject unknown devices or missing tokens. A later version can add QR pairing or a temporary pairing code.

The bridge should store session registry data locally and avoid sending raw Codex thread IDs to ESP32. ESP32 should use bridge-level `session_id` values only.

## Error Handling

- If Wi-Fi is down, ESP32 stays on the connection screen and retries.
- If the bridge is unreachable, ESP32 retries and shows the configured PC IP and port.
- If Codex is unavailable, the bridge returns an error and keeps the ESP32 connected.
- If a session disappears, the bridge returns a session error and ESP32 goes back to the session list.
- If a turn is already running, new ESP32 input should be rejected with `busy`.

For the first implementation, reject new input while a turn is running and expose a Stop button.

## Testing

PC bridge tests:

- Session registry maps `session_id` to `threadId`.
- `list_sessions` returns most recent sessions only.
- `join` rejects unknown sessions.
- `input` starts a Codex turn for the selected session.
- Filtering removes code blocks, diffs, tool events, and command output.
- Reconnect keeps the selected session available.

ESP32 firmware tests and checks:

- LVGL boots with touch input working.
- Pinyin IME accepts Chinese input.
- Chinese text displays with enabled CJK font.
- TCP reconnect works after bridge restart.
- Long messages scroll without crashing or corrupting UI.
- Session list refreshes and join works.

Manual integration test:

1. Start PC bridge.
2. Start Codex app-server in background through the bridge.
3. Boot ESP32.
4. Select a recent session.
5. Send Chinese input from ESP32.
6. Confirm Codex receives it in the selected session.
7. Confirm ESP32 receives only filtered prose and status, not code or tool logs.

## Milestones

1. PC bridge prototype with in-memory sessions and mock Codex events.
2. ESP32 LVGL session list and conversation screen using mock bridge data.
3. ESP32 pinyin input and TCP JSONL transport.
4. Bridge integration with `codex app-server`.
5. Filtering and safety hardening.
6. Reconnect, session persistence, and device token.
