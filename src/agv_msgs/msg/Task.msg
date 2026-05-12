uint8 MODE_DELIVERY = 0
uint8 MODE_CRUISE   = 1
uint8 FAIL_RETRY = 0
uint8 FAIL_SKIP  = 1
uint8 FAIL_ABORT = 2

string id
string name
uint8 mode
agv_msgs/Waypoint[] waypoints
int32 cruise_loops 1
uint8 on_fail 0
int32 max_retries 2
string map_id
