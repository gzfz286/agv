# Navigation Diagnostics Black Box Design

Date: 2026-05-12

## Goal

Add a lightweight always-on navigation diagnostic recorder for the AGV. The recorder must help diagnose repeated navigation rotation, delayed localization drift, map/scan offset during motion, controller instability, TF dropouts, and wheel/IMU/odom mismatch.

The recorder is observational only. It must not publish navigation commands, change Nav2 behavior, reset odometry, or affect the control loop.

## Scope

Implement a new `agv_nav` Python node named `nav_diagnostics_node`.

It runs whenever `agv_full.launch.py` includes `agv_nav/launch/nav.launch.py`.

Logging has two rates:

- Baseline mode at 1 Hz while the robot is idle or mapping/localizing.
- Navigation mode at 10 Hz while Nav2 action status indicates an active navigation goal or while nonzero `cmd_vel_nav` is observed.

Logs are stored under:

```text
~/agv_ws/log/nav_diagnostics/
```

Each launch creates timestamped files:

```text
nav_diag_YYYYMMDD_HHMMSS.jsonl
nav_diag_YYYYMMDD_HHMMSS_summary.txt
latest_nav_summary.txt
```

## Data Sources

The node subscribes to:

- `/goal_pose` (`geometry_msgs/PoseStamped`)
- `/plan` (`nav_msgs/Path`)
- `/cmd_vel_nav` (`geometry_msgs/Twist`)
- `/cmd_vel` (`geometry_msgs/Twist`)
- `/odom` (`nav_msgs/Odometry`)
- `/odom/wheel` (`nav_msgs/Odometry`)
- `/imu/data` (`sensor_msgs/Imu`)
- `/navigate_to_pose/_action/status` (`action_msgs/GoalStatusArray`)
- `/diagnostics_zlac` (`diagnostic_msgs/DiagnosticArray`)
- `/local_costmap/costmap_raw` (`nav2_msgs/Costmap`)
- `/global_costmap/costmap_raw` (`nav2_msgs/Costmap`)

The node also uses TF lookups:

- `map -> odom`
- `odom -> base_link`
- `map -> base_link`
- `base_link -> laser_front_link`
- `base_link -> laser_rear_link`
- `base_link -> imu_link`

It periodically inspects the ROS graph for duplicate node names and unexpected duplicate publishers on `/tf`, `/tf_static`, `/cmd_vel`, `/odom`, and `/map`.

## JSONL Event Model

Each JSONL line is one event with a stable schema:

```json
{
  "t": 1778593000.123,
  "event": "sample",
  "mode": "idle|navigating",
  "goal_id": 3,
  "goal_elapsed_s": 12.4,
  "pose_map": {"x": 1.0, "y": 0.0, "yaw": 0.02, "ok": true},
  "pose_odom": {"x": 1.0, "y": 0.0, "yaw": 0.02, "ok": true},
  "map_to_odom": {"x": 0.0, "y": 0.0, "yaw": 0.0, "ok": true},
  "goal": {"x": 2.0, "y": 0.5, "yaw": 0.0, "age_s": 1.2},
  "goal_error": {"distance_m": 1.1, "heading_error_rad": 0.3},
  "goal_start_distance_m": 3.2,
  "goal_min_distance_m": 1.1,
  "goal_progress_m": 2.1,
  "cmd_vel_nav": {"vx": 0.1, "wz": 0.4, "age_s": 0.02},
  "cmd_vel": {"vx": 0.1, "wz": 0.4, "age_s": 0.02},
  "odom": {"vx": 0.09, "wz": 0.38, "age_s": 0.02},
  "imu": {"wz": 0.39, "age_s": 0.02},
  "plan": {"poses": 35, "length_m": 1.8, "age_s": 0.2},
  "costmap": {"local_robot_cost": 0, "global_robot_cost": 0},
  "nav_status": [2],
  "flags": []
}
```

Not every event has every field. Missing data is omitted only when unavailable; stale data is kept with `age_s`.

## Automatic Flags

The recorder emits `flag` events and includes active flags in samples.

- `ROTATE_LOOP`: `abs(cmd_vel_nav.wz) >= 0.35`, `abs(cmd_vel_nav.vx) < 0.03`, and goal distance is not decreasing for at least 5 seconds.
- `CMD_ODOM_MISMATCH`: commanded velocity is nonzero but `/odom` and `/odom/wheel` remain near zero for at least 2 seconds.
- `ODOM_IMU_YAW_MISMATCH`: `/odom.wz` and IMU yaw rate differ by more than 0.25 rad/s for at least 2 seconds.
- `LOCALIZATION_JUMP`: `map->odom` or `map->base_link` changes by more than 0.20 m or 8 degrees between adjacent samples while odom motion is small.
- `TF_DROPOUT`: required TF lookup fails or becomes older than 0.5 seconds.
- `REPLAN_STORM`: `/plan` updates at an abnormal rate while the current goal is unchanged. Normal Nav2 1 Hz replanning must not trip this flag; the default requires at least 5 updates and at least 3 Hz within the configured window.
- `DUPLICATE_NODE`: ROS graph reports duplicate node names except expected anonymous transform listeners.
- `DUPLICATE_TF_STATIC`: `/tf_static` publishers exceed the expected static TF count.
- `COSTMAP_BLOCKED`: local/global robot cell cost is lethal or inscribed while robot is not actually near a mapped wall.

Thresholds are parameters in `config/nav_diagnostics.yaml`.

## Summary File

The summary file is rewritten every few seconds and at shutdown. It contains:

- Current navigation state.
- Current `goal_id`, goal elapsed time, start distance, minimum distance, and progress.
- Latest goal, pose, distance, and heading error.
- Counts and first/last timestamps for every flag.
- Per-goal flag counts, reset whenever a new goal pose is received.
- Maximum localization jump.
- Longest continuous rotate loop.
- Average and maximum `cmd_vel_nav` vs odom velocity mismatch.
- Duplicate node and TF publisher counts.
- Last 20 important events.

`latest_nav_summary.txt` is a copy of the newest summary for quick remote inspection.

## Launch Integration

`agv_nav/launch/nav.launch.py` starts:

- `nav_orchestrator`
- `nav_diagnostics`

The diagnostic node remains alive even when Nav2 itself is stopped. This is required to catch repeated start/stop cycles and delayed drift after multiple navigation attempts.

## Safety and Performance

The node is read-only and uses best-effort sampling for heavy costmap topics. It writes compact JSONL lines with periodic flushes. If disk writes fail, it reports a ROS warning but keeps running.

Log rotation keeps the newest 20 diagnostic sessions or 200 MB total, whichever limit is reached first.

## Testing

Add source-level tests under `src/agv_nav/test/` to verify:

- `nav_diagnostics_node` is installed as a console script.
- `nav.launch.py` starts the diagnostic node.
- `nav_diagnostics.yaml` contains required thresholds.
- The source contains detectors for rotate loops, localization jumps, command/odom mismatch, duplicate nodes, and summary writing.

Runtime validation on the target:

- Build `agv_nav`.
- Run the test suite.
- Start the full stack.
- Confirm `nav_diagnostics` is in `ros2 node list`.
- Confirm `~/agv_ws/log/nav_diagnostics/latest_nav_summary.txt` is created.

## Follow-Up Use

After one or two problematic navigation runs, inspect `latest_nav_summary.txt` and the JSONL file. Use the flags to decide whether to adjust:

- Nav2 controller rotation behavior.
- EKF wheel/IMU fusion.
- Wheel odometry scale or slip handling.
- Slam toolbox localization thresholds.
- Lidar TF/extrinsic calibration.
- Costmap obstacle and inflation settings.
