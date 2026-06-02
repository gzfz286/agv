#include "agv_ui/widgets/MapCanvas.h"
#include "agv_ui/widgets/ScanOverlayProjection.h"
#include "agv_ui/AppState.h"
#include "agv_ui/Theme.h"

#include <QFont>
#include <QFontMetrics>
#include <QEvent>
#include <QMouseEvent>
#include <QPainter>
#include <QPen>
#include <QPolygonF>
#include <QShowEvent>
#include <QTouchEvent>
#include <QDateTime>
#include <algorithm>
#include <cmath>

namespace agv::ui {

using namespace theme;

namespace {

constexpr double kMajorGridM = 1.0;   // major gridline every 1 m
constexpr double kMinorGridM = 0.5;   // minor gridline every 0.5 m
constexpr qint64 kMapRenderIntervalMs = 300;
constexpr qint64 kScanRenderIntervalMs = 200;
constexpr qint64 kPoseRenderIntervalMs = 100;
constexpr double kMinZoom = 0.7;
constexpr double kMaxZoom = 6.0;
constexpr double kZoomStep = 1.25;
constexpr double kClickMoveTolerancePx = 8.0;

void drawRobotPoseArrow(QPainter& p, const QPointF& pos,
                        double theta_rad, double radius) {
    QPolygonF arrow;
    arrow << QPointF( radius,        0.0)
          << QPointF(-radius * 0.6,  radius * 0.6)
          << QPointF(-radius * 0.3,  0.0)
          << QPointF(-radius * 0.6, -radius * 0.6);
    p.save();
    p.translate(pos);
    p.rotate(-theta_rad * 180.0 / M_PI);  // ROS yaw CCW; Qt rotate CW
    p.setBrush(QColor("#2563eb"));
    p.setPen(QPen(QColor(255, 255, 255, 230), std::max(2.0, radius * 0.12)));
    p.drawPolygon(arrow);
    p.restore();
}

}  // namespace

MapCanvas::MapCanvas(QWidget* parent) : QWidget(parent) {
    setMinimumSize(400, 300);
    setAttribute(Qt::WA_AcceptTouchEvents, true);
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

void MapCanvas::zoomIn() {
    zoomBy(kZoomStep, rect().center());
}

void MapCanvas::zoomOut() {
    zoomBy(1.0 / kZoomStep, rect().center());
}

void MapCanvas::resetView() {
    resetViewTransform();
    update();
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

bool MapCanvas::updatesEnabled() const {
    return isVisible();
}

void MapCanvas::setSemanticMapOverlay(const SemanticMapData& data) {
    semantic_overlay_ = data;
    update();
}

void MapCanvas::clearSemanticMapOverlay() {
    semantic_overlay_.reset();
    selected_route_node_id_.clear();
    selected_route_edge_id_.clear();
    selected_zone_id_.clear();
    update();
}

void MapCanvas::setSemanticSelection(
    const QString& node_id,
    const QString& edge_id,
    const QString& zone_id) {
    selected_route_node_id_ = node_id;
    selected_route_edge_id_ = edge_id;
    selected_zone_id_ = zone_id;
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

void MapCanvas::setStaticMapImage(
    const QImage& image,
    double resolution_m,
    double origin_x,
    double origin_y) {
    if (image.isNull()) {
        static_map_active_ = false;
        rendered_ = QImage();
        map_width_ = 0;
        map_height_ = 0;
        update();
        return;
    }
    rendered_ = image.convertToFormat(QImage::Format_RGB32);
    map_width_ = rendered_.width();
    map_height_ = rendered_.height();
    map_resolution_ = resolution_m > 0.0 ? resolution_m : 0.05;
    map_origin_x_ = origin_x;
    map_origin_y_ = origin_y;
    static_map_active_ = true;
    resetViewTransform();
    update();
}

bool MapCanvas::event(QEvent* event) {
    if (event->type() == QEvent::TouchBegin ||
        event->type() == QEvent::TouchUpdate ||
        event->type() == QEvent::TouchEnd ||
        event->type() == QEvent::TouchCancel) {
        auto* touch = static_cast<QTouchEvent*>(event);
        if (touch->points().isEmpty()) return true;

        const QPointF pos = touch->points().first().position();
        if (event->type() == QEvent::TouchBegin) {
            pointer_active_ = true;
            pointer_moved_ = false;
            pointer_press_pos_ = pos;
            pointer_last_pos_ = pos;
            event->accept();
            return true;
        }
        if (event->type() == QEvent::TouchUpdate && pointer_active_) {
            const QPointF delta = pos - pointer_last_pos_;
            if (std::hypot(pos.x() - pointer_press_pos_.x(),
                           pos.y() - pointer_press_pos_.y()) > kClickMoveTolerancePx) {
                pointer_moved_ = true;
            }
            panBy(delta);
            pointer_last_pos_ = pos;
            event->accept();
            return true;
        }
        if (event->type() == QEvent::TouchEnd && pointer_active_) {
            finishClickOrPan(pos);
            pointer_active_ = false;
            event->accept();
            return true;
        }
        pointer_active_ = false;
        event->accept();
        return true;
    }
    return QWidget::event(event);
}

void MapCanvas::mousePressEvent(QMouseEvent* event) {
    if (event->button() == Qt::LeftButton && !rendered_.isNull()) {
        pointer_active_ = true;
        pointer_moved_ = false;
        pointer_press_pos_ = event->position();
        pointer_last_pos_ = event->position();
        setCursor(Qt::ClosedHandCursor);
        event->accept();
        return;
    }
    QWidget::mousePressEvent(event);
}

void MapCanvas::mouseMoveEvent(QMouseEvent* event) {
    if (pointer_active_ && (event->buttons() & Qt::LeftButton)) {
        const QPointF pos = event->position();
        const QPointF delta = pos - pointer_last_pos_;
        if (std::hypot(pos.x() - pointer_press_pos_.x(),
                       pos.y() - pointer_press_pos_.y()) > kClickMoveTolerancePx) {
            pointer_moved_ = true;
        }
        panBy(delta);
        pointer_last_pos_ = pos;
        event->accept();
        return;
    }
    QWidget::mouseMoveEvent(event);
}

void MapCanvas::mouseReleaseEvent(QMouseEvent* event) {
    if (pointer_active_ && event->button() == Qt::LeftButton) {
        finishClickOrPan(event->position());
        pointer_active_ = false;
        setCursor(goal_selection_ ? Qt::CrossCursor : Qt::ArrowCursor);
        event->accept();
        return;
    }
    QWidget::mouseReleaseEvent(event);
}

void MapCanvas::showEvent(QShowEvent* event) {
    QWidget::showEvent(event);
    onMapUpdated();
    onScanUpdated();
    onPoseUpdated();
}

void MapCanvas::onMapUpdated() {
    if (!updatesEnabled()) return;
    if (map_render_timer_.isValid() &&
        map_render_timer_.elapsed() < kMapRenderIntervalMs) {
        return;
    }
    map_render_timer_.restart();

    const auto map = AppState::instance().lastMap();
    map_width_ = static_cast<int>(map.info.width);
    map_height_ = static_cast<int>(map.info.height);
    map_resolution_ = map.info.resolution > 0.0 ? map.info.resolution : 0.05;
    map_origin_x_ = map.info.origin.position.x;
    map_origin_y_ = map.info.origin.position.y;

    if (map_width_ <= 0 || map_height_ <= 0 ||
        static_cast<int>(map.data.size()) < map_width_ * map_height_) {
        if (static_map_active_) {
            update();
            return;
        }
        rendered_ = QImage();
        update();
        return;
    }

    static_map_active_ = false;
    resetViewTransform();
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
    if (!updatesEnabled()) return;
    if (pose_render_timer_.isValid() &&
        pose_render_timer_.elapsed() < kPoseRenderIntervalMs) {
        return;
    }
    pose_render_timer_.restart();
    update();
}

void MapCanvas::onScanUpdated() {
    if (!updatesEnabled()) return;
    if (scan_render_timer_.isValid() &&
        scan_render_timer_.elapsed() < kScanRenderIntervalMs) {
        return;
    }
    scan_render_timer_.restart();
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
        const auto pose = AppState::instance().pose();
        const QPointF icon_pos(rect().center().x(), rect().center().y() - 70.0);
        drawRobotPoseArrow(p, icon_pos, pose.theta, 18.0);
        p.drawText(rect().adjusted(0, 48, 0, 0), Qt::AlignCenter,
            "等待地图\n\n点击 ▶ 开始建图,推车走完场地后地图会出现在这里");
        return;
    }

    // 1) Bitmap (scaled to fit, aspect-preserving)
    const QSize widgetSize = size();
    const double fit_scale = std::min(
        static_cast<double>(widgetSize.width()) / map_width_,
        static_cast<double>(widgetSize.height()) / map_height_);
    const double view_scale = std::max(0.01, fit_scale * zoom_scale_);
    const QSize scaled_size(
        std::max(1, static_cast<int>(std::round(map_width_ * view_scale))),
        std::max(1, static_cast<int>(std::round(map_height_ * view_scale))));
    const QImage scaled = rendered_.scaled(scaled_size, Qt::IgnoreAspectRatio,
                                           Qt::FastTransformation);
    const int xOff = (widgetSize.width()  - scaled.width())  / 2
        + static_cast<int>(std::round(pan_offset_px_.x()));
    const int yOff = (widgetSize.height() - scaled.height()) / 2
        + static_cast<int>(std::round(pan_offset_px_.y()));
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
    // Semantic route overlay: zones first, then lane edges and route nodes.
    if (semantic_overlay_) {
        const auto& semantic = *semantic_overlay_;
        p.save();
        for (const auto& zone : semantic.zones) {
            if (zone.polygon.size() < 3) continue;
            QPolygonF poly;
            for (const auto& point : zone.polygon) {
                poly << QPointF(worldXtoPx(point.x()), worldYtoPx(point.y()));
            }
            const bool zone_selected = zone.id == selected_zone_id_;
            QColor fill = zone.type == "forbidden"
                ? QColor(220, 38, 38, 45)
                : QColor(245, 158, 11, 45);
            QColor stroke = zone.type == "forbidden"
                ? QColor(185, 28, 28, 150)
                : QColor(217, 119, 6, 150);
            if (zone_selected) {
                fill.setAlpha(85);
                stroke = QColor("#f97316");
            }
            p.setPen(QPen(stroke, zone_selected ? 4.0 : 2.0, Qt::DashLine));
            p.setBrush(fill);
            p.drawPolygon(poly);
        }
        p.setBrush(Qt::NoBrush);
        for (const auto& edge : semantic.route_edges) {
            const auto* from = findSemanticRouteNode(semantic, edge.from_id);
            const auto* to = findSemanticRouteNode(semantic, edge.to_id);
            if (!from || !to) continue;
            const bool edge_selected = edge.id == selected_route_edge_id_;
            const QColor edge_color = edge_selected ? QColor("#f97316") : QColor("#0f766e");
            p.setPen(QPen(edge_color, edge_selected ? 5.0 : 3.0, Qt::SolidLine,
                          Qt::RoundCap, Qt::RoundJoin));
            p.drawLine(QPointF(worldXtoPx(from->pose.x), worldYtoPx(from->pose.y)),
                       QPointF(worldXtoPx(to->pose.x), worldYtoPx(to->pose.y)));
            if (!edge.bidirectional) {
                const QPointF a(worldXtoPx(from->pose.x), worldYtoPx(from->pose.y));
                const QPointF b(worldXtoPx(to->pose.x), worldYtoPx(to->pose.y));
                const QPointF mid = (a + b) / 2.0;
                const QPointF dir = b - a;
                const double len = std::hypot(dir.x(), dir.y());
                if (len > 1.0) {
                    const QPointF unit(dir.x() / len, dir.y() / len);
                    const QPointF side(-unit.y(), unit.x());
                    QPolygonF arrow;
                    arrow << (mid + unit * 10.0)
                          << (mid - unit * 8.0 + side * 6.0)
                          << (mid - unit * 8.0 - side * 6.0);
                    p.setBrush(edge_color);
                    p.drawPolygon(arrow);
                    p.setBrush(Qt::NoBrush);
                }
            }
        }
        p.setFont(fontCaption());
        for (const auto& node : semantic.route_nodes) {
            const double x = worldXtoPx(node.pose.x);
            const double y = worldYtoPx(node.pose.y);
            const bool node_selected = node.id == selected_route_node_id_;
            if (node_selected) {
                p.setPen(QPen(QColor("#f97316"), 3.0));
                p.setBrush(Qt::NoBrush);
                p.drawEllipse(QPointF(x, y), 12.0, 12.0);
            }
            p.setPen(QPen(QColor(255, 255, 255, 240), 2.0));
            p.setBrush(node.type == "dock" ? QColor("#dc2626") : QColor("#2563eb"));
            p.drawEllipse(QPointF(x, y), node_selected ? 8.0 : 7.0,
                          node_selected ? 8.0 : 7.0);
            p.setPen(QColor("#111827"));
            p.drawText(QPointF(x + 9.0, y - 7.0), node.id);
        }
        p.restore();
    }

    // 7) Current LaserScan overlay, projected into the map frame. The merged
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

    // 8) Robot pose arrow
    if (map_resolution_ > 0.0 && map_width_ > 0 && map_height_ > 0) {
        const double cell_x = (pose.x - map_origin_x_) / map_resolution_;
        const double cell_y = (pose.y - map_origin_y_) / map_resolution_;
        if (cell_x >= 0 && cell_x < map_width_ &&
            cell_y >= 0 && cell_y < map_height_) {
            const double px = worldXtoPx(pose.x);
            const double py = worldYtoPx(pose.y);
            const double r = std::max(8.0, std::min(sx, sy) * 5.0);
            drawRobotPoseArrow(p, QPointF(px, py), pose.theta, r);
        }
    }

    // 9) Navigation goal marker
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

    // 10) Scale bar + pose readout (bottom-right corner)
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

void MapCanvas::zoomBy(double factor, const QPointF& focus) {
    const double old_zoom = zoom_scale_;
    const double next_zoom = std::clamp(old_zoom * factor, kMinZoom, kMaxZoom);
    if (std::abs(next_zoom - old_zoom) < 1e-6) return;

    const QPointF widget_center = rect().center();
    const QPointF focus_offset = focus - widget_center - pan_offset_px_;
    pan_offset_px_ -= focus_offset * (next_zoom / old_zoom - 1.0);
    zoom_scale_ = next_zoom;
    update();
}

void MapCanvas::panBy(const QPointF& delta) {
    if (rendered_.isNull()) return;
    pan_offset_px_ += delta;
    update();
}

bool MapCanvas::widgetToWorld(const QPointF& widget_pos, QPointF* world) const {
    if (!world || rendered_.isNull() ||
        cached_sx_ <= 0.0 || cached_sy_ <= 0.0 ||
        map_width_ <= 0 || map_height_ <= 0) {
        return false;
    }
    const double cell_x = (widget_pos.x() - cached_x_off_) / cached_sx_;
    const double cell_y = (map_height_ - 1) - (widget_pos.y() - cached_y_off_) / cached_sy_;
    if (cell_x < 0 || cell_x >= map_width_ ||
        cell_y < 0 || cell_y >= map_height_) {
        return false;
    }
    world->setX(map_origin_x_ + cell_x * map_resolution_);
    world->setY(map_origin_y_ + cell_y * map_resolution_);
    return true;
}

void MapCanvas::finishClickOrPan(const QPointF& widget_pos) {
    if (pointer_moved_) return;
    QPointF world;
    if (!widgetToWorld(widget_pos, &world)) return;
    emit mapTapped(world.x(), world.y());
    if (goal_selection_) {
        const double wx = world.x();
        const double wy = world.y();
        setNavigationGoal(wx, wy);
        emit goalSelected(world.x(), world.y());
    }
}

void MapCanvas::resetViewTransform() {
    zoom_scale_ = 1.0;
    pan_offset_px_ = QPointF();
}

} // namespace agv::ui
