#pragma once

#include <cstdint>
#include <deque>
#include <utility>
#include <vector>

#include "agv_ui/widgets/ScanOverlayProjection.h"

namespace agv::ui {

struct ScanOverlaySample {
    std::int64_t stamp_ms{0};
    std::vector<ScanOverlayPoint> points;
};

class ScanOverlayTrail {
public:
    explicit ScanOverlayTrail(std::int64_t keep_ms = 2000)
        : keep_ms_(keep_ms) {}

    void add(std::int64_t stamp_ms, std::vector<ScanOverlayPoint> points) {
        if (points.empty()) {
            prune(stamp_ms);
            return;
        }
        samples_.push_back({stamp_ms, std::move(points)});
        prune(stamp_ms);
    }

    void prune(std::int64_t now_ms) {
        while (!samples_.empty() &&
               now_ms - samples_.front().stamp_ms > keep_ms_) {
            samples_.pop_front();
        }
    }

    void clear() { samples_.clear(); }

    const std::deque<ScanOverlaySample>& samples() const {
        return samples_;
    }

    std::int64_t keepMs() const { return keep_ms_; }

private:
    std::int64_t keep_ms_{2000};
    std::deque<ScanOverlaySample> samples_;
};

} // namespace agv::ui
