#include "agv_wheel_zlac8015/serial_port.h"

#include <fcntl.h>
#include <termios.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <errno.h>
#include <cstring>
#include <chrono>

namespace agv::zlac {

namespace {
speed_t baudConst(int baud) {
    switch (baud) {
        case   9600: return B9600;
        case  19200: return B19200;
        case  38400: return B38400;
        case  57600: return B57600;
        case 115200: return B115200;
        case 230400: return B230400;
        default:     return 0;
    }
}
} // namespace

SerialPort::SerialPort() = default;
SerialPort::~SerialPort() { close(); }

bool SerialPort::open(const std::string& device, int baud, int read_timeout_ms) {
    close();
    device_ = device;
    baud_   = baud;
    last_errno_ = 0;

    fd_ = ::open(device.c_str(), O_RDWR | O_NOCTTY | O_NDELAY);
    if (fd_ < 0) { last_errno_ = errno; return false; }
    // Switch to blocking read so VTIME applies
    int flags = fcntl(fd_, F_GETFL, 0);
    fcntl(fd_, F_SETFL, flags & ~O_NDELAY);

    struct termios tio{};
    if (tcgetattr(fd_, &tio) < 0) { last_errno_ = errno; close(); return false; }
    cfmakeraw(&tio);

    speed_t b = baudConst(baud);
    if (b == 0) { last_errno_ = EINVAL; close(); return false; }
    cfsetispeed(&tio, b);
    cfsetospeed(&tio, b);

    // 8N1
    tio.c_cflag |= (CLOCAL | CREAD);
    tio.c_cflag &= ~PARENB;
    tio.c_cflag &= ~CSTOPB;
    tio.c_cflag &= ~CSIZE;
    tio.c_cflag |= CS8;
    tio.c_cflag &= ~CRTSCTS;
    tio.c_iflag &= ~(IXON | IXOFF | IXANY);

    // Initial timeout: VMIN=0 -> return as soon as we have at least 1 byte
    // or VTIME deciseconds elapsed (max 25.5s).
    int dec = std::min(255, std::max(1, read_timeout_ms / 100));
    tio.c_cc[VMIN]  = 0;
    tio.c_cc[VTIME] = static_cast<cc_t>(dec);

    if (tcsetattr(fd_, TCSANOW, &tio) < 0) { last_errno_ = errno; close(); return false; }
    tcflush(fd_, TCIOFLUSH);
    return true;
}

void SerialPort::close() {
    if (fd_ >= 0) ::close(fd_);
    fd_ = -1;
}

int SerialPort::write(const uint8_t* data, size_t n) {
    if (fd_ < 0) return -1;
    ssize_t r = ::write(fd_, data, n);
    if (r < 0) { last_errno_ = errno; return -1; }
    return static_cast<int>(r);
}

int SerialPort::read(uint8_t* buf, size_t n) {
    if (fd_ < 0) return -1;
    ssize_t r = ::read(fd_, buf, n);
    if (r < 0) { last_errno_ = errno; return -1; }
    return static_cast<int>(r);
}

int SerialPort::readExact(uint8_t* buf, size_t want) {
    if (fd_ < 0) return -1;
    auto t0 = std::chrono::steady_clock::now();
    size_t got = 0;
    while (got < want) {
        ssize_t r = ::read(fd_, buf + got, want - got);
        if (r > 0) {
            got += r;
            t0 = std::chrono::steady_clock::now();   // got progress, reset
        } else if (r == 0) {
            // VTIME elapsed without data
            auto dt = std::chrono::duration_cast<std::chrono::milliseconds>(
                std::chrono::steady_clock::now() - t0).count();
            if (dt > 50) break;  // give up extra grace
        } else {
            if (errno == EINTR) continue;
            last_errno_ = errno;
            return -1;
        }
    }
    return static_cast<int>(got);
}

void SerialPort::flush() {
    if (fd_ >= 0) tcflush(fd_, TCIOFLUSH);
}

bool SerialPort::setReadTimeoutMs(int ms) {
    if (fd_ < 0) return false;
    struct termios tio{};
    if (tcgetattr(fd_, &tio) < 0) return false;
    int dec = std::min(255, std::max(1, ms / 100));
    tio.c_cc[VMIN]  = 0;
    tio.c_cc[VTIME] = static_cast<cc_t>(dec);
    return tcsetattr(fd_, TCSANOW, &tio) == 0;
}

} // namespace agv::zlac
