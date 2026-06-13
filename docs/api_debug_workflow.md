# API 调试流程

## 本机模拟第三方调度系统

目标机当前地址：

```powershell
$base = "http://192.168.4.31:8080"
$headers = @{ Authorization = "Bearer dev-token" }

Invoke-RestMethod -Method Get -Uri "$base/api/v1/agv/fleet/status" -Headers $headers
Invoke-RestMethod -Method Get -Uri "$base/api/v1/agv/vehicles/AGV-01/status" -Headers $headers
Invoke-RestMethod -Method Get -Uri "$base/api/v1/agv/map" -Headers $headers
Invoke-RestMethod -Method Get -Uri "$base/api/v1/agv/map/dock-points" -Headers $headers
```

curl 方式：

```powershell
curl.exe --noproxy "*" --interface 192.168.4.2 --max-time 5 `
  -H "Authorization: Bearer dev-token" `
  http://192.168.4.31:8080/api/v1/agv/fleet/status
```

创建测试任务前，确认车辆空闲、点位存在、现场安全。

```powershell
$body = @{
  taskId = "API_TEST_001"
  vehicleId = "AGV-01"
  missionType = "MOVE_ONLY"
  steps = @(@{ type = "MOVE"; target = "P_HOME" })
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
  -Method Post `
  -Uri "$base/api/v1/agv/tasks" `
  -Headers $headers `
  -ContentType "application/json" `
  -Body $body
```

停止测试任务：

```powershell
$stopBody = @{
  taskId = "API_TEST_001"
  vehicleId = "AGV-01"
  reason = "debug"
} | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri "$base/api/v1/agv/task/stop" `
  -Headers $headers `
  -ContentType "application/json" `
  -Body $stopBody
```

## 目标机设置页

进入 `设置 -> API调试`，默认地址为 `http://127.0.0.1:8080`。先执行只读接口，确认 API 服务在线；再按需要执行写操作。所有 POST 操作都会弹出确认框。

建议现场顺序：

1. 查询车队状态。
2. 查询车辆状态。
3. 查询地图和点位。
4. 车辆空闲时，再发送测试任务。
5. 如需终止，使用停止任务接口。

## 判断问题位置

- 本机请求不通，目标机页面请求通：网络、路由、token 或第三方访问路径问题。
- 本机和目标机页面都不通：AGV API 服务或 `agv-stack.service` 问题。
- API 返回 `AUTH_FAILED`：缺少 `Authorization: Bearer dev-token` 或 token 不一致。
- API 返回成功但车辆不动：任务执行桥接或任务管理链路问题。
- API 创建任务失败：检查 `vehicleId`、`missionType`、点位名和步骤类型是否符合 V1.4 约束。
