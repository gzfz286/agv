# agv_slam (P4 placeholder)

Will host Cartographer launch + Lua config. Apt install:
    sudo apt install -y ros-humble-cartographer ros-humble-cartographer-ros

Tasks:
- Provide cartographer.launch.py that launches cartographer_node + occupancy_grid_node
- Lua config tuned for M10 / Slamtec S3
- Hook /scan + /imu/data + /odom inputs
