# AGV Integration Gateway

This directory is for server-side integration code. It adapts third-party
protocols such as cabinet MQTT, mini-program MQTT, elevator APIs, access
control MQTT, and scheduler APIs into the AGV's stable task interface.

The AGV runtime under `src/` should not carry vendor-specific gateway
protocols. Keep vendor adapters here so they can be deployed on the site
server or edge IPC.

## Scheduler V1.4 API

The scheduler-facing `AGV Control System API V1.4` is handled at the
gateway boundary. External systems should call the gateway first; the
gateway validates the V1.4 contract and forwards normalized AGV task
requests to the vehicle-side API.

Recommended production topology:

```text
Scheduler / cabinet / elevator / access control / mini-program backend
        -> intranet integration gateway
        -> AGV vehicle-side API
```

The vehicle-side API can remain available as an internal interface for
debugging or gateway forwarding, but it should not be published as the
production integration endpoint for third-party systems.

### Standard AGV MQTT Link

The gateway connects to the site broker as an MQTT client and sends
standard AGV commands on:

```text
agv/{vehicleId}/commands
agv/{vehicleId}/acks
agv/{vehicleId}/status
agv/{vehicleId}/events
```

The first supported command is `api.forward`. It carries a normalized
vehicle-side request:

```json
{
  "protocol": "agv-standard",
  "version": "1.0",
  "requestId": "uuid",
  "vehicleId": "AGV-01",
  "command": "api.forward",
  "data": {
    "method": "POST",
    "path": "/api/v1/agv/tasks",
    "body": {}
  }
}
```

Run the gateway service on an intranet server or edge IPC:

```bash
cd gateway/services/integration_gateway
python -m pip install -r requirements.txt
export INTEGRATION_GATEWAY_PORT=8090
export MQTT_BROKER_HOST=127.0.0.1
python -m app.main
```
