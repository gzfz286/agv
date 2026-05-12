# agv_canopen_wheel (P2 placeholder)

Will replace `stub_drivers/stub_wheel`. Tasks for P2:
- Integrate Lely CANopen Stack (`apt install -y liblely-coapp-dev liblely-co-dev` on the target)
- CiA 402 state machine for the wheel hub motor (Switch on disabled → Operation enabled)
- PDO mapping: TPDO1 = status word + actual velocity; RPDO1 = control word + target velocity
- Subscribe `/cmd_vel`, publish `/odom` + `/joint_states`, broadcast `odom -> base_link` TF
- Use `can_iface`, `bitrate`, `left_node_id`, `right_node_id` parameters

Required hardware info (BLOCKING - cannot proceed without):
- USB-CAN module model (SocketCAN compatible? PEAK? ZLG?)
- Wheel hub motor model and its EDS file
- Reduction ratio, encoder ticks-per-revolution
