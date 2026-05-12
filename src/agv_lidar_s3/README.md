# agv_lidar_s3

Dual **Slamtec RPLIDAR S3** bringup for the AGV. Replaces `agv_lidar_m10`.

## Topology

```
USB serial                                   /scan_front
  /dev/agv_lidar_front  -> rplidar_node(front, frame=laser_front_link) ---+
                                                                          |--> scan_merger --> /scan (base_link, 720 bins, 30 m)
  /dev/agv_lidar_rear   -> rplidar_node(rear,  frame=laser_rear_link)  ---+
USB serial                                   /scan_rear
```

- **rplidar_node** is the upstream Slamtec driver (in `src/rplidar_ros/`)
  configured for S3 — `serial_baudrate: 1000000`, `scan_mode: DenseBoost`.
- **scan_merger_node** is a small Python node in this package: subscribes
  to both raw scans, projects every valid point into `base_link` via the
  static TFs, bins them into a 720-bin LaserScan covering [-π, π], and
  keeps the closest hit per bin.

The merged `/scan` carries `frame_id: base_link`, so slam_toolbox / Nav2
consume it without any further frame plumbing. The legacy `base_link ->
laser_link` static TF in `agv_slam/launch/slam.launch.py` becomes
vestigial but is harmless.

## Mounting (前左 + 后右 对角)

| Lidar | Corner | Default offset (m) | Yaw (rad) | Notes |
|---|---|---|---|---|
| Front | front-left  | x=+0.20, y=+0.15, z=+0.20 | 0   | +x = forward, +y = left |
| Rear  | rear-right  | x=-0.20, y=-0.15, z=+0.20 | π   | rotated 180° (faces backward) |

After you measure the real mounting positions on the chassis, override
the defaults at launch time:

```bash
ros2 launch agv_lidar_s3 s3_dual.launch.py \\
    front_x:=0.22 front_y:=0.18 \\
    rear_x:=-0.22 rear_y:=-0.18
```

…or edit the defaults in `launch/s3_dual.launch.py` so they bake in.

## Running

Full stack (real hardware):
```bash
ros2 launch agv_bringup agv_full.launch.py use_real_lidar:=true
```

Just the lidars (no SLAM/UI):
```bash
ros2 launch agv_lidar_s3 s3_dual.launch.py
```

Debug a single sensor:
```bash
ros2 launch agv_lidar_s3 s3_front.launch.py
ros2 launch agv_lidar_s3 s3_rear.launch.py
ros2 topic hz /scan_front       # expect ~10 Hz
ros2 topic hz /scan             # merged, ~10 Hz
```

## USB / udev

Two S3 adapters share the same VID:PID (CP210x / FT2xx typically) so we
disambiguate by USB bus position (`KERNELS`). See
`scripts/99-agv-serial.rules`:

```
SUBSYSTEM=="tty", ATTRS{idVendor}=="10c4", ATTRS{idProduct}=="ea60",
    KERNELS=="*1-1*", SYMLINK+="agv_lidar_front"
SUBSYSTEM=="tty", ATTRS{idVendor}=="10c4", ATTRS{idProduct}=="ea60",
    KERNELS=="*1-2*", SYMLINK+="agv_lidar_rear"
```

To find your actual bus-port suffix:
```bash
udevadm info -a -n /dev/ttyUSB0 | grep KERNELS
```

Edit the `KERNELS=="*1-X*"` patterns in `99-agv-serial.rules` to match
the real ports you plugged into, then:
```bash
./scripts/install_udev.sh
ls -l /dev/agv_lidar_front /dev/agv_lidar_rear
```

If the two lidars happen to ship with distinct serial numbers, prefer
`ATTRS{serial}=="XXXX"` over bus-position pinning — it survives port
swaps.

## Parameters (scan_merger)

See `config/scan_merger.yaml`:

| Param | Default | Notes |
|---|---|---|
| `input_topics` | `[/scan_front, /scan_rear]` | Add more for >2 lidars |
| `target_frame` | `base_link` | Output header.frame_id |
| `output_topic` | `/scan` | What SLAM / Nav2 read |
| `output_bins`  | 720 | 0.5° per bin |
| `output_range_min` | 0.15 | Drop self-returns |
| `output_range_max` | 30.0 | S3 hardware max is 40 m |
| `output_rate_hz`   | 10.0 | One merged scan per S3 revolution |
| `scan_stale_sec`   | 0.5  | Drop a scan if older than this |

## Notes / gotchas

- **`use_response_expansion` / scan max range in slam_toolbox** — the
  M10 config in `agv_slam/config/slam_toolbox_async.yaml` has
  `max_laser_range: 12.0`. Bump that to ~30 to use the S3's range fully.
- **Per-bin min** can mask spurious-close returns when two lidars
  disagree on the same azimuth. If you see "ghost" obstacles in the
  costmap, switch the merger to "average" or "first-valid" — see
  `scan_merger_node.py`.
- **Time sync**: each rplidar_node stamps its scan with its own
  publish-time clock. With two lidars on the same machine that's fine
  (< 100 ms skew), but if you later put one over Ethernet, the merger
  may need `scan_stale_sec` raised.
