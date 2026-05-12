#include "agv_ui/widgets/ScanCanvas.h"
#include "agv_ui/Theme.h"
#include "agv_ui/AppState.h"

#include <QPainter>
#include <QWheelEvent>
#include <algorithm>
#include <cmath>

namespace agv::ui {

using namespace theme;

ScanCanvas::ScanCanvas(QWidget* parent) : QWidget(parent) {
    setMinimumSize(400, 320);
    setAutoFillBackground(true);
    QPalette pal = palette();
    pal.setColor(QPalette::Window, QColor("#fafbfd"));
    setPalette(pal);

    connect(&AppState::instance(), &AppState::scanUpdated,
            this, &ScanCanvas::onScanUpdated);
    connect(&AppState::instance(), &AppState::changed,
            this, &ScanCanvas::onPoseChanged);
}

void ScanCanvas::onScanUpdated() {
    scan_ = AppState::instance().lastScan();
    has_scan_ = !scan_.ranges.empty();
    update();
}

void ScanCanvas::onPoseChanged() {
    pose_ = AppState::instance().pose();
    update();
}

void ScanCanvas::paintEvent(QPaintEvent*) {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);

    QPointF c(width() / 2.0, height() / 2.0);

    // grid
    p.setPen(QPen(QColor(220, 226, 234), 1));
    double step = ppm_;
    for (double x = std::fmod(c.x(), step); x < width();  x += step) p.drawLine(QPointF(x,0), QPointF(x,height()));
    for (double y = std::fmod(c.y(), step); y < height(); y += step) p.drawLine(QPointF(0,y), QPointF(width(),y));

    // range rings
    p.setPen(QPen(QColor(190, 200, 215), 1, Qt::DashLine));
    for (int r = 1; r <= 12; ++r) p.drawEllipse(c, r * ppm_, r * ppm_);

    // robot footprint
    p.setPen(QPen(kRobotBody, 0.8));
    p.setBrush(QColor(kRobotBody.red(), kRobotBody.green(), kRobotBody.blue(), 120));
    p.drawEllipse(c, 10, 10);
    QPointF head(c.x() + 22 * std::cos(pose_.theta),
                 c.y() - 22 * std::sin(pose_.theta));
    p.drawLine(c, head);

    // scan points
    if (has_scan_) {
        p.setPen(Qt::NoPen);
        p.setBrush(kScanPoint);
        for (size_t i = 0; i < scan_.ranges.size(); ++i) {
            double a = scan_.angle_min + i * scan_.angle_increment;
            float  r = scan_.ranges[i];
            if (!std::isfinite(r) || r < scan_.range_min || r > scan_.range_max) continue;
            double px = c.x() + r * std::cos(a) * ppm_;
            double py = c.y() - r * std::sin(a) * ppm_;
            p.drawEllipse(QPointF(px, py), 1.8, 1.8);
        }
    }

    // HUD
    p.setPen(kTextDim);
    p.setFont(fontCaption());
    p.drawText(10, 16, QString("缩放: %1 px/m  (滚轮)").arg(ppm_, 0, 'f', 0));
    p.drawText(10, 30, QString("位姿: x=%1 y=%2 θ=%3°")
        .arg(pose_.x, 0, 'f', 2).arg(pose_.y, 0, 'f', 2)
        .arg(pose_.theta * 180.0 / M_PI, 0, 'f', 1));
    p.drawText(10, 44, has_scan_
        ? QString("点数: %1").arg(scan_.ranges.size())
        : QString("等待 /scan 话题..."));
}

void ScanCanvas::wheelEvent(QWheelEvent* e) {
    double factor = (e->angleDelta().y() > 0) ? 1.1 : (1.0 / 1.1);
    ppm_ = std::clamp(ppm_ * factor, 5.0, 400.0);
    update();
}

} // namespace agv::ui
