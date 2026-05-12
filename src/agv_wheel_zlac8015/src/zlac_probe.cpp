// Standalone CLI to probe a ZLAC8015D drive without ROS.
// Usage:
//   ros2 run agv_wheel_zlac8015 zlac_probe /dev/ttyUSB0 [baud] [slave]
// Reads bus voltage + velocity feedback in a loop. Lets you confirm the drive
// is wired up and addressed correctly before bringing up the full stack.
#include "agv_wheel_zlac8015/zlac_driver.h"

#include <chrono>
#include <cstdio>
#include <thread>

int main(int argc, char** argv) {
    if (argc < 2) {
        std::printf("Usage: zlac_probe <device> [baud=115200] [slave=1]\n");
        return 1;
    }
    agv::zlac::DriverConfig cfg;
    cfg.device = argv[1];
    if (argc >= 3) cfg.baud = std::atoi(argv[2]);
    if (argc >= 4) cfg.slave_address = static_cast<uint8_t>(std::atoi(argv[3]));

    agv::zlac::ZlacDriver drv(cfg);
    if (!drv.connect()) {
        std::printf("Open serial %s @ %d failed.\n", cfg.device.c_str(), cfg.baud);
        return 2;
    }
    std::printf("Probing %s @ %d slave=%d ...\n", cfg.device.c_str(), cfg.baud, cfg.slave_address);

    for (int i = 0; i < 40; ++i) {
        bool ok = drv.poll();
        const auto& s = drv.state();
        std::printf("[%2d] %s  v=%.2fV temp=%.1f°C  vL=%+5.2fm/s vR=%+5.2fm/s "
                    "posL=%lld posR=%lld faults: L=0x%04X R=0x%04X\n",
                    i, ok ? "OK " : "ERR",
                    s.bus_voltage_v, s.drv_temp_decic * 0.1,
                    s.v_left_mps, s.v_right_mps,
                    (long long)s.pos_left_counts, (long long)s.pos_right_counts,
                    s.fault_left, s.fault_right);
        std::this_thread::sleep_for(std::chrono::milliseconds(250));
    }
    return 0;
}
