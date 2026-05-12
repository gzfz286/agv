#include "agv_wheel_zlac8015/modbus_rtu.h"

#include <thread>
#include <chrono>
#include <cstring>

namespace agv::zlac {

ModbusRtu::ModbusRtu(SerialPort& port) : port_(port) {}

uint16_t ModbusRtu::crc16(const uint8_t* buf, size_t n) {
    uint16_t crc = 0xFFFF;
    for (size_t i = 0; i < n; ++i) {
        crc ^= buf[i];
        for (int j = 0; j < 8; ++j) {
            if (crc & 0x0001) crc = (crc >> 1) ^ 0xA001;
            else              crc =  crc >> 1;
        }
    }
    return crc;     // little-endian appended in frame: CRC_lo, CRC_hi
}

bool ModbusRtu::transact(const std::vector<uint8_t>& req,
                         std::vector<uint8_t>& resp, size_t expected_len) {
    if (!port_.isOpen()) { last_err_ = "port not open"; consec_err_++; return false; }
    port_.flush();
    int w = port_.write(req.data(), req.size());
    if (w != static_cast<int>(req.size())) {
        last_err_ = "short write"; consec_err_++; return false;
    }

    resp.assign(expected_len, 0);
    int n = port_.readExact(resp.data(), expected_len);
    if (n < 5) {                           // smallest valid response
        last_err_ = "short read / timeout"; consec_err_++; return false;
    }
    resp.resize(n);

    // Exception response: function code | 0x80, then 1-byte error code
    if ((resp[1] & 0x80) && n >= 5) {
        last_err_ = "modbus exception";
        consec_err_++;
        return false;
    }
    if ((size_t)n != expected_len) {
        last_err_ = "wrong length"; consec_err_++; return false;
    }
    // Validate CRC (last 2 bytes, low first)
    uint16_t got = static_cast<uint16_t>(resp[n - 2]) |
                   static_cast<uint16_t>(resp[n - 1] << 8);
    uint16_t exp = crc16(resp.data(), n - 2);
    if (got != exp) {
        last_err_ = "bad crc"; consec_err_++; return false;
    }
    if (resp[0] != slave_) {
        last_err_ = "wrong slave"; consec_err_++; return false;
    }

    consec_err_ = 0;
    last_err_ = "";
    if (inter_us_ > 0) std::this_thread::sleep_for(std::chrono::microseconds(inter_us_));
    return true;
}

bool ModbusRtu::read(uint16_t addr, uint16_t count, std::vector<uint16_t>& out) {
    if (count == 0 || count > 125) { last_err_ = "bad count"; return false; }
    std::vector<uint8_t> req(8);
    req[0] = slave_;
    req[1] = 0x03;
    req[2] = (addr >> 8) & 0xFF;
    req[3] =  addr       & 0xFF;
    req[4] = (count >> 8) & 0xFF;
    req[5] =  count       & 0xFF;
    uint16_t c = crc16(req.data(), 6);
    req[6] =  c       & 0xFF;
    req[7] = (c >> 8) & 0xFF;

    size_t expected = 5 + 2 * count;          // addr + fn + bytecount + N*2 + crc(2)
    std::vector<uint8_t> resp;
    if (!transact(req, resp, expected)) return false;

    if (resp[2] != 2 * count) { last_err_ = "bad bytecount"; return false; }
    out.resize(count);
    for (uint16_t i = 0; i < count; ++i) {
        out[i] = (uint16_t)resp[3 + 2*i] << 8 | resp[4 + 2*i];
    }
    return true;
}

bool ModbusRtu::writeSingle(uint16_t addr, uint16_t value) {
    std::vector<uint8_t> req(8);
    req[0] = slave_;
    req[1] = 0x06;
    req[2] = (addr >> 8) & 0xFF;
    req[3] =  addr       & 0xFF;
    req[4] = (value >> 8) & 0xFF;
    req[5] =  value       & 0xFF;
    uint16_t c = crc16(req.data(), 6);
    req[6] =  c       & 0xFF;
    req[7] = (c >> 8) & 0xFF;

    std::vector<uint8_t> resp;
    if (!transact(req, resp, 8)) return false;       // echo
    return true;
}

bool ModbusRtu::writeMulti(uint16_t addr, const std::vector<uint16_t>& values) {
    if (values.empty() || values.size() > 123) { last_err_ = "bad count"; return false; }
    size_t n = values.size();
    std::vector<uint8_t> req(9 + 2 * n);
    req[0] = slave_;
    req[1] = 0x10;
    req[2] = (addr >> 8) & 0xFF;
    req[3] =  addr       & 0xFF;
    req[4] = (n >> 8)    & 0xFF;
    req[5] =  n          & 0xFF;
    req[6] = static_cast<uint8_t>(2 * n);
    for (size_t i = 0; i < n; ++i) {
        req[7 + 2*i] = (values[i] >> 8) & 0xFF;
        req[8 + 2*i] =  values[i]       & 0xFF;
    }
    uint16_t c = crc16(req.data(), req.size() - 2);
    req[req.size() - 2] =  c       & 0xFF;
    req[req.size() - 1] = (c >> 8) & 0xFF;

    std::vector<uint8_t> resp;
    if (!transact(req, resp, 8)) return false;       // addr+fn+addr(2)+count(2)+crc(2)
    return true;
}

} // namespace agv::zlac
