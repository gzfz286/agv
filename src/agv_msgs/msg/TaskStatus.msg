uint8 STATE_IDLE       = 0
uint8 STATE_RUNNING    = 1
uint8 STATE_PAUSED     = 2
uint8 STATE_SUCCEEDED  = 3
uint8 STATE_FAILED     = 4
uint8 STATE_CANCELLED  = 5

string task_id
uint8 state
int32 current_waypoint_index
int32 current_action_index
string current_action_name
float32 progress
string detail
builtin_interfaces/Time stamp
