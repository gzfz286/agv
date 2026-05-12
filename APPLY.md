# Apply P2.1 increment

```bash
# On target:
ssh ok@192.168.4.26
cd ~/agv_ws

# 1. Stop everything
pkill -9 -f "stub_|task_manager|agv_ui_node|zlac_wheel" 2>/dev/null
sleep 1

# 2. Unzip patch on top of existing tree
unzip -o ~/agv_ws_P2.1_patch.zip

# 3. Rebuild only what changed
source /opt/ros/humble/setup.bash
source ~/agv_ws/install/setup.bash 2>/dev/null
colcon build --symlink-install --event-handlers console_direct+ \
             --packages-select agv_ui agv_bringup 2>&1 | tail -10

# 4. Verify ManualPage compiled in
ls install/agv_ui/lib/agv_ui/agv_ui_node && echo "Built"

# 5. Restart (on the target's local terminal, not via SSH unless DISPLAY is set)
source ~/agv_ws/install/setup.bash
ros2 launch agv_bringup agv_full.launch.py
```

After it boots, click "手动" in the side nav to see the new page.
