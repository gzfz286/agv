uint8 TYPE_DELAY        = 0
uint8 TYPE_OPEN_DOOR    = 1
uint8 TYPE_CLOSE_DOOR   = 2
uint8 TYPE_PUSH_OUT     = 3
uint8 TYPE_RETRACT      = 4
uint8 TYPE_ROTATE       = 5
uint8 TYPE_WAIT_SIGNAL  = 6
uint8 TYPE_SOUND_CUE    = 7
uint8 TYPE_MOVE_RELATIVE = 8
uint8 TYPE_WAIT_CONFIRM  = 9
uint8 TYPE_AUX_PUSH     = 10
uint8 TYPE_AUX_IN       = 11
uint8 TYPE_CUSTOM       = 99

uint8 type
string name
string params_json
int32 timeout_ms 30000
bool critical false
