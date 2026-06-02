uint8 CMD_OPEN_DOOR  = 1
uint8 CMD_CLOSE_DOOR = 2
uint8 CMD_PUSH       = 3
uint8 CMD_RETRACT    = 4
uint8 CMD_QUERY_BAT  = 5
uint8 CMD_AUX_IN     = 6
uint8 CMD_AUX_PUSH   = 7
uint8 CMD_RESET      = 9
uint8 CMD_RAW        = 99

uint32 sequence
uint8 command
int32 param_int
string param_str
uint8[] payload
