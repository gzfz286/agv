#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace agv::zlac {

// Minimal Linux termios serial wrapper for Modbus RTU traffic.
// Blocking read with timeout (uses VTIME / VMIN), non-blocking write.
class SerialPort {
public:
    SerialPort();
    ~SerialPort();
    SerialPort(const SerialPort&) = delete;
    SerialPort& operator=(const SerialPort&) = delete;

    // Open the device. baud is one of 9600/19200/38400/57600/115200/230400.
    // Returns true on success. read_timeout_ms = total timeout for the next read().
    bool open(const std::string& device, int baud, int read_timeout_ms = 100);
    void close();
    bool isOpen() const { return fd_ >= 0; }

    int  write(const uint8_t* data, size_t n);          // returns bytes written or -1
    int  read(uint8_t* buf, size_t n);                  // blocking, bounded by VTIME

    // Read exactly want bytes within the configured timeout. Returns bytes read.
    int  readExact(uint8_t* buf, size_t want);

    // Drop any bytes currently in the input/output queues.
    void flush();

    // Update read timeout without re-opening.
    bool setReadTimeoutMs(int ms);

    const std::string& device() const { return device_; }
    int baud() const { return baud_; }
    int lastErrno() const { return last_errno_; }

private:
    int fd_{-1};
    std::string device_;
    int  baud_{0};
    int  last_errno_{0};
};

} // namespace agv::zlac
