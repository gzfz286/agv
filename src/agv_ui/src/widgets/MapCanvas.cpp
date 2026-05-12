#include "agv_ui/widgets/MapCanvas.h"
#include "agv_ui/widgets/ScanOverlayProjection.h"
#include "agv_ui/AppState.h"
#include "agv_ui/Theme.h"

#include <QFont>
#include <QFontMetrics>
#include <QMouseEvent>
#include <QPainter>
#include <QPen>
#include <QPolygonF>
#include <QDateTime>
#include <algorithm>
#include <cmath>

namespace agv::ui {

using namespace theme;

namespace {

constexpr double kMajorGridM = 1.0;   // major gridline every 1 m
constexpr double kMinorGridM = 0.5;   // minor gridline every 0.5 m

}  // namespace

MapCanvas::MapCanvas(QWidget* parent) : QWidget(parent) {
    setMinimumSize(400, 300);
    setAutoFillBackground(true);
    QPalette pal = palette();
    pal.setColor(QPalette::Window, QColor("#fafbfd"));
    setPalette(pal);

    connect(&AppState::instance(), &AppState::mapUpdated,
            this, &MapCanvas::onMapUpdated);
    connect(&AppState::instance(), &AppState::scanUpdated,
            this, &MapCanvas::onScanUpdated);
    connect(&AppState::instance(), &AppState::changed,
            this, &MapCanvas::onPoseUpdated);
}

void MapCanvas::setGoalSelectionEnabled(bool enabled) {
    goal_selection_ = enabled;
    setCursor(enabled ? Qt::CrossCursor : Qt::ArrowCursor);
}

void MapCanvas::setScanOverlayEnabled(bool enabled) {
    scan_overlay_enabled_ = enabled;
    if (!enabled) {
        scan_trail_.clear();
    }
    update();
}

void MapCanvas::setNavigationGoal(double world_x, double world_y) {
    navigation_goal_x_ = world_x;
    navigation_goal_y_ = world_y;
    navigation_goal_active_ = true;
    update();
}

void MapCanvas::clearNavigationGoal() {
    navigation_goal_active_ = false;
    update();
}

void MapCanvas::mousePressEvent(QMouseEvent* event) {
    if (!goal_selection_ || rendered_.isNull() ||
        cached_sx_ <= 0.0 || cached_sy_ <= 0.0 ||
        map_width_ <= 0 || map_height_ <= 0) {
        QWidget::mousePressEvent(event);
        return;
    }
    const double px = static_cast<double>(event->position().x());
    const double py = static_cast<double>(event->position().y());
    // Inverse of paintEvent's worldXtoPx / worldYtoPx.
    const double cell_x = (px - cached_x_off_) / cached_sx_;
    const double cell_y = (map_height_ - 1) - (py - cached_y_off_) / cached_sy_;
    if (cell_x < 0 || cell_x >= map_width_ ||
        cell_y < 0 || cell_y >= map_height_) {
        QWidget::mousePressEvent(event);
        return;
    }
    const double wx = map_origin_x_ + cell_x * map_resolution_;
    const double wy = map_origin_y_ + cell_y * map_resolution_;
    setNavigationGoal(wx, wy);
    emit goalSelected(wx, wy);
    QWidget::mousePressEvent(event);
}

void MapCanvas::onMapUpdated() {
    const auto map = AppState::instance().lastMap();
    map_width_ = static_cast<int>(map.info.width);
    map_height_ = static_cast<int>(map.info.height);
    map_resolution_ = map.info.resolution > 0.0 ? map.info.resolution : 0.05;
    map_origin_x_ = map.info.origin.position.x;
    map_origin_y_ = map.info.origin.position.y;

    if (map_width_ <= 0 || map_height_ <= 0 ||
        static_cast<int>(map.data.size()) < map_width_ * map_height_) {
        rendered_ = QImage();
        update();
        return;
    }

    QImage img(map_width_, map_height_, QImage::Format_RGB32);
    // OccupancyGrid origin is at the BOTTOM-LEFT of the bitmap, but Qt images
    // have origin TOP-LEFT, so flip vertically while transferring.
    for (int y = 0; y < map_height_; ++y) {
        QRgb* row = reinterpret_cast<QRgb*>(img.scanLine(map_height_ - 1 - y));
        for (int x = 0; x < map_width_; ++x) {
            int8_t v = map.data[y * map_width_ + x];
            QRgb pix;
            if (v < 0) {
                pix = qRgb(220, 222, 226);  // unknown — light gray
            } else if (v < 25) {
                pix = qRgb(255, 255, 255);  // free
            } else if (v < 65) {
                pix = qRgb(160, 165, 170);  // ambiguous mid
            } else {
                pix = qRgb(20, 25, 32);     // occupied
            }
            row[x] = pix;
        }
    }
    rendered_ = img;
    update();
}

void MapCanvas::onPoseUpdated() {
    update();
}

void MapCanvas::onScanUpdated() {
    if (!scan_overlay_enabled_) {
        return;
    }
    const auto pose = AppState::instance().pose();
    const auto scan = AppState::instance().lastScan();
    scan_trail_.add(
        QDateTime::currentMSecsSinceEpoch(),
        projectScanOverlayToMap(pose, scan));
    update();
}

void MapCanvas::paintEvent(QPaintEvent*) {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);

    if (rendered_.isNull()) {
        p.setPen(kTextDim);
        p.setFont(fontHeadline());
        p.drawText(rect(), Qt::AlignCenter,
            "等待地图\n\n点击 ▶ 开始建图,推车走完场地后地图会出现在这里");
        return;
    }

    // 1) Bitmap (scaled to fit, aspect-preserving)
    const QSize widgetSize = size();
    const QImage scaled = rendered_.scaled(widgetSize, Qt::KeepAspectRatio,
                                            Qt::FastTransformation);
    const int xOff = (widgetSize.width()  - scaled.width())  / 2;
    const int yOff = (widgetSize.height() - scaled.height()) / 2;
    p.drawImage(xOff, yOff, scaled);

    // 2) World-to-widget pixel transform helpers
    const double sx = static_cast<double>(scaled.width())  / map_width_;
    const double sy = static_cast<double>(scaled.height()) / map_height_;
    // Cache for mousePressEvent inversion.
    cached_x_off_ = xOff;
    cached_y_off_ = yOff;
    cached_sx_ = sx;
    cached_sy_ = sy;
    auto worldXtoPx = [&](double wx) {
        return xOff + (wx - map_origin_x_) / map_resolution_ * sx;
    };
    auto worldYtoPx = [&](double wy) {
        // bitmap was vertically flipped — mirror the pixel y too
        const double cy = (wy - map_origin_y_) / map_resolution_;
        return yOff + (map_height_ - 1 - cy) * sy;
    };

    const double wx_min = map_origin_x_;
    const double wx_max = map_origin_x_ + map_width_  * map_resolution_;
    const double wy_min = map_origin_y_;
    const double wy_max = map_origin_y_ + map_height_ * map_resolution_;
    const int xLeft  = xOff;
    const int xRight = xOff + scaled.width();
    const int yTop   = yOff;
    const int yBot   = yOff + scaled.height();

    // 3) Minor gridlines (0.5 m, very faint)
    {
        QPen pen(QColor(110, 130, 160, 50), 0.3, Qt::SolidLine);
        p.setPen(pen);
        const double start_x = std::ceil(wx_min / kMinorGridM) * kMinorGridM;
        for (double wx = start_x; wx <= wx_max; wx += kMinorGridM) {
            if (std::fmod(std::abs(wx), kMajorGridM) < 1e-3) continue;
            const double px = worldXtoPx(wx);
            if (px < xLeft || px > xRight) continue;
            p.drawLine(QPointF(px, yTop), QPointF(px, yBot));
        }
        const double start_y = std::ceil(wy_min / kMinorGridM) * kMinorGridM;
        for (double wy = start_y; wy <= wy_max; wy += kMinorGridM) {
            if (std::fmod(std::abs(wy), kMajorGridM) < 1e-3) continue;
            const double py = worldYtoPx(wy);
            if (py < yTop || py > yBot) continue;
            p.drawLine(QPointF(xLeft, py), QPointF(xRight, py));
        }
    }

    // 4) Major gridlines (1 m) + coordinate labels
    {
        QPen pen(QColor(60, 70, 90, 130), 0.5, Qt::SolidLine);
        p.setPen(pen);
        QFont label_font = fontCaption();
        label_font.setPointSizeF(label_font.pointSizeF() * 0.95);
        p.setFont(label_font);
        const QFontMetrics fm(label_font);
        const int label_pad = 3;

        // Vertical major lines + x-axis labels along the bottom edge
        const int start_xi = static_cast<int>(std::ceil(wx_min));
        const int end_xi   = static_cast<int>(std::floor(wx_max));
        for (int xi = start_xi; xi <= end_xi; ++xi) {
            const double px = worldXtoPx(xi);
            if (px < xLeft || px > xRight) continue;
            p.drawLine(QPointF(px, yTop), QPointF(px, yBot));
            const QString s = QString::number(xi) + " m";
            const int tw = fm.horizontalAdvance(s);
            QRectF bg(px + label_pad, yBot - fm.height() - 2,
                      tw + 6, fm.height());
            p.fillRect(bg, QColor(255, 255, 255, 200));
            p.setPen(QColor(40, 50, 70));
            p.drawText(bg.adjusted(3, 0, 0, 0), Qt::AlignVCenter | Qt::AlignLeft, s);
            p.setPen(pen);
        }

        // Horizontal major lines + y-axis labels along the left edge
        const int start_yi = static_cast<int>(std::ceil(wy_min));
        const int end_yi   = static_cast<int>(std::floor(wy_max));
        for (int yi = start_yi; yi <= end_yi; ++yi) {
            const double py = worldYtoPx(yi);
            if (py < yTop || py > yBot) continue;
            p.drawLine(QPointF(xLeft, py), QPointF(xRight, py));
            const QString s = QString::number(yi) + " m";
            const int tw = fm.horizontalAdvance(s);
            QRectF bg(xLeft + label_pad, py - fm.height() / 2.0,
                      tw + 6, fm.height());
            p.fillRect(bg, QColor(255, 255, 255, 200));
            p.setPen(QColor(40, 50, 70));
            p.drawText(bg.adjusted(3, 0, 0, 0), Qt::AlignVCenter | Qt::AlignLeft, s);
            p.setPen(pen);
        }
    }

    // 5) World origin marker (cross at world (0, 0)) when in view
    if (0.0 >= wx_min && 0.0 <= wx_max && 0.0 >= wy_min && 0.0 <= wy_max) {
        const double cx = worldXtoPx(0.0);
        const double cy = worldYtoPx(0.0);
        QPen pen(QColor(220, 50, 80), 0.7, Qt::SolidLine);
        p.setPen(pen);
        p.drawLine(QPointF(cx - 8, cy), QPointF(cx + 8, cy));
        p.drawLine(QPointF(cx, cy - 8), QPointF(cx, cy + 8));
        p.drawText(QPointF(cx + 6, cy - 4), "(0,0)");
    }

    const auto pose = AppState::instance().pose();

    // 6) Current LaserScan overlay, projected into the map frame. The merged
    // S3 scan is already in base_link; legacy single-lidar scans keep their
    // laser_link offset in projectScanOverlayToMap().
    if (scan_overlay_enabled_) {
        const qint64 now_ms = QDateTime::currentMSecsSinceEpoch();
        scan_trail_.prune(now_ms);
        p.save();
        p.setPen(Qt::NoPen);
        // Latest frame only, opaque — no fade trail.
        const double dot_r = std::max(1.0, std::min(sx, sy) * 0.40);
        const QColor color(15, 118, 110, 220);
        p.setBrush(color);
        if (!scan_trail_.samples().empty()) {
            const auto& sample = scan_trail_.samples().back();
            for (const auto& pt : sample.points) {
                if (pt.x < wx_min || pt.x > wx_max ||
                    pt.y < wy_min || pt.y > wy_max) {
                    continue;
                }
                p.drawEllipse(QPointF(worldXtoPx(pt.x), worldYtoPx(pt.y)),
                              dot_r, dot_r);
            }
        }
        p.restore();
    }

    // 7) Robot pose arrow
    if (map_resolution_ > 0.0 && map_width_ > 0 && map_height_ > 0) {
        const double cell_x = (pose.x - map_origin_x_) / map_resolution_;
        const double cell_y = (pose.y - map_origin_y_) / map_resolution_;
        if (cell_x >= 0 && cell_x < map_width_ &&
            cell_y >= 0 && cell_y < map_height_) {
            const double px = worldXtoPx(pose.x);
            const double py = worldYtoPx(pose.y);
            const double r = std::max(8.0, std::min(sx, sy) * 5.0);
            QPolygonF arrow;
            arrow << QPointF( r,         0)
                  << QPointF(-r * 0.6,   r * 0.6)
                  << QPointF(-r * 0.3,   0)
                  << QPointF(-r * 0.6,  -r * 0.6);
            p.save();
            p.translate(px, py);
            p.rotate(-pose.theta * 180.0 / M_PI);  // ROS yaw CCW; Qt rotate CW
            p.setBrush(QColor("#2563eb"));
            p.setPen(Qt::NoPen);
            p.drawPolygon(arrow);
            p.restore();
        }
    }

    // 8) Navigation goal marker
    if (navigation_goal_active_ &&
        navigation_goal_x_ >= wx_min && navigation_goal_x_ <= wx_max &&
        navigation_goal_y_ >= wy_min && navigation_goal_y_ <= wy_max) {
        const double goal_px = worldXtoPx(navigation_goal_x_);
        const double goal_py = worldYtoPx(navigation_goal_y_);
        p.save();
        p.setPen(QPen(QColor("#dc2626"), 3.0, Qt::SolidLine,
                      Qt::RoundCap, Qt::RoundJoin));
        p.setBrush(QColor(255, 255, 255, 230));
        p.drawEllipse(QPointF(goal_px, goal_py), 12.0, 12.0);
        p.drawLine(QPointF(goal_px - 17.0, goal_py), QPointF(goal_px - 5.0, goal_py));
        p.drawLine(QPointF(goal_px + 5.0, goal_py), QPointF(goal_px + 17.0, goal_py));
        p.drawLine(QPointF(goal_px, goal_py - 17.0), QPointF(goal_px, goal_py - 5.0));
        p.drawLine(QPointF(goal_px, goal_py + 5.0), QPointF(goal_px, goal_py + 17.0));
        p.setBrush(QColor("#dc2626"));
        p.setPen(Qt::NoPen);
        p.drawEllipse(QPointF(goal_px, goal_py), 4.0, 4.0);
        p.restore();
    }

    // 9) Scale bar + pose readout (bottom-right corner)
    {
        QFont sb = fontCaption();
        p.setFont(sb);
        QFontMetrics fm(sb);
        const QString posTxt = QString("位姿: x=%1m  y=%2m  yaw=%3°")
            .arg(pose.x, 0, 'f', 2)
            .arg(pose.y, 0, 'f', 2)
            .arg(pose.theta * 180.0 / M_PI, 0, 'f', 1);
        const QString resTxt = QString("分辨率: %1 m/格    1 m 网格")
            .arg(map_resolution_, 0, 'f', 2);
        const QString text = posTxt + "    " + resTxt;
        const int tw = fm.horizontalAdvance(text);
        QRectF box(xRight - tw - 16, yTop + 6, tw + 12, fm.height() + 6);
        p.fillRect(box, QColor(255, 255, 255, 220));
        p.setPen(QColor(40, 50, 70));
        p.drawText(box.adjusted(6, 0, 0, 0),
                   Qt::AlignVCenter | Qt::AlignLeft, text);
    }
}

} // namespace agv::ui
