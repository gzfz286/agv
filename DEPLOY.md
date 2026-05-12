# DEPLOY — 部署到工控机速查

目标机：`ok@192.168.4.26`（Ubuntu 22.04 + ROS 2 Humble + Python 3.10）

## 第 1 次部署

工控机已安装 ROS 2 Humble。Windows 端：

```powershell
cd E:\agv_deploy   # zip 所在目录
.\deploy_to_target.bat
```

或 PowerShell:
```powershell
.\deploy_to_target.ps1
```

预计 5-8 分钟（apt 部分依赖 + colcon 全量编译）。

## 启动整套

```bash
ssh ok@192.168.4.26
cd ~/agv_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch agv_bringup agv_full.launch.py
```

UI 自动全屏（kiosk 模式）。10 寸屏直接覆盖整屏。

## 不带 UI 的启动（SSH 调试）

```bash
ros2 launch agv_bringup backend_only.launch.py    # 只启 driver+task
```

另开一个终端：
```bash
source /opt/ros/humble/setup.bash
source ~/agv_ws/install/setup.bash

ros2 topic list
ros2 topic echo /battery_state --once
ros2 topic echo /scan          # 模拟点云数据
ros2 service call /list_tasks agv_msgs/srv/ListTasks {}
```

## 单独启动 UI（windowed，方便桌面调试）

```bash
ros2 run agv_ui agv_ui_node --windowed
```

参数:
- `--kiosk` 全屏无装饰（部署默认）
- `--windowed` 1280x800 窗口
- `--geometry 1024x600+0+0` 自定义位置/大小

## 测试任务执行

UI 上点"任务"页 → 选一个任务 → 点"开始" → 在工控机 ssh 终端能看到：

```
[task_manager]: Start task: 配送 - 101 室 (4 wp)
[task_manager]: Navigating to wp[0]: 出发 (0.00, 0.00)
[task_manager]: Arrived at wp[0]
[task_manager]: Navigating to wp[1]: 走廊中点 (3.50, 0.00)
[task_manager]: Arrived at wp[1]
[task_manager]: Navigating to wp[2]: 101 门口 (5.00, 1.50)
[task_manager]: Arrived at wp[2]
[task_manager]: Action[1/5] type=1 name=开仓门
[stub_mcu]: MCU cmd: OpenDoor (seq=1)
[task_manager]: Action result: OK (stub ok)
[task_manager]: Action[2/5] type=3 name=推送货物
... 一直到任务完成
```

UI 首页"当前任务"卡片 + 任务页都会实时更新。

## 重新部署（改了代码）

```powershell
.\deploy_to_target.ps1 -NoDeps          # 跳 apt，约 30s
.\deploy_to_target.ps1 -NoDeps -Clean   # 完全清理重编，约 3 分钟
```

## 自启动（开机自动跑）

```powershell
.\deploy_to_target.ps1 -NoDeps -Systemd
```

工控机：
```bash
sudo systemctl start agv-stack       # 立刻启动
sudo systemctl status agv-stack
journalctl -u agv-stack -f           # 实时日志
sudo systemctl disable agv-stack     # 取消自启
```

## 常见问题

| 现象 | 处理 |
|---|---|
| `qt.qpa.xcb: could not connect to display` | 通过 ssh 启动 UI 必须设置 `DISPLAY` 或本地启 |
| `colcon: command not found` | 没装 colcon: `sudo apt install -y python3-colcon-common-extensions` |
| `Package 'agv_msgs' not found` | 忘了 `source install/setup.bash` |
| 触屏无响应 | 检查触屏是否被识别为 input device: `xinput list` |
| UI 字太小 | UI 已为 1280x800 调过；如果是 1024x600，调用 `--geometry 1024x600+0+0` |
| 想用真实硬件 | 关掉 stub: `ros2 launch agv_bringup agv_full.launch.py use_stubs:=false` 然后单独启你的真实驱动 |
