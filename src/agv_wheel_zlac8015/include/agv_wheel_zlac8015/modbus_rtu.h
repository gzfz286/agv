#pragma once

#include "agv_wheel_zlac8015/serial_port.h"

#include <cstdint>
#include <vector>

namespace agv::zlac {

// Minimal Modbus RTU master that talks to a ZLAC8015D.
// Supports function codes 0x03 (read holding), 0x06 (write single),
// 0x10 (write multiple). Performs CRC and exception-frame handling.
class ModbusRtu {
public:
    explicit ModbusRtu(SerialPort& port);

    void setSlaveAddress(uint8_t slave) { slave_ = slave; }
    void setInterFrameDelayUs(int us)   { inter_us_ = us; }

    // Read N (1..125) 16-bit holding registers starting at addr.
    // Returns true on success and fills out (length == count).
    bool read(uint16_t addr, uint16_t count, std::vector<uint16_t>& out);

    // Write single 16-bit register.
    bool writeSingle(uint16_t addr, uint16_t value);

    // Write N (1..123) consecutive 16-bit registers.
    bool writeMulti(uint16_t addr, const std::vector<uint16_t>& values);

    int  consecutiveErrors() const { return consec_err_; }
    void resetErrorCount() { consec_err_ = 0; }
    const char* lastErrorMsg() const { return last_err_; }

    // CRC-16 (Modbus): polynomial 0xA001, init 0xFFFF, low byte first in frame.
    static uint16_t crc16(const uint8_t* buf, size_t n);

private:
    bool transact(const std::vector<uint8_t>& req,
                  std::vector<uint8_t>& resp, size_t expected_len);

    SerialPort& port_;
    uint8_t  slave_{1};
    int      inter_us_{4000};   // ~4ms gap between frames (Modbus 3.5 char @ 115200 ~0.3ms; pad more)
    int      consec_err_{0};
    const char* last_err_{""};
};

} // namespace agv::zlac
