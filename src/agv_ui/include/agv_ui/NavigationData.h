#pragma once

#include <QMap>
#include <QPointF>
#include <QString>
#include <QVariant>
#include <QVector>
#include <optional>

#include "agv_msgs/msg/action.hpp"
#include "agv_msgs/msg/task.hpp"
#include "geometry_msgs/msg/pose2_d.hpp"

namespace agv::ui {

struct NavActionConfig {
    QString type;
    QString name;
    QMap<QString, QVariant> params;
    int timeout_ms{30000};
    bool critical{false};
};

struct NavPoint {
    QString id;
    QString name;
    QString semantic_node_id;
    geometry_msgs::msg::Pose2D pose;
    double position_tolerance_m{0.20};
    double heading_tolerance_rad{3.14};
    QVector<NavActionConfig> arrival_actions;
};

struct CruiseRoute {
    QString id;
    QString name;
    int loops{0};
    QVector<QString> point_ids;
};

struct MapNavigationData {
    int version{1};
    QString map_id;
    QString display_name;
    QString start_point_id{"np_start"};
    geometry_msgs::msg::Pose2D start_pose;
    double start_tolerance_position_m{0.30};
    double start_tolerance_yaw_rad{0.52};
    QVector<NavPoint> nav_points;
    QVector<CruiseRoute> cruise_routes;
};

struct SemanticRouteNode {
    QString id;
    QString name;
    QString type{"waypoint"};
    geometry_msgs::msg::Pose2D pose;
    double position_tolerance_m{0.20};
    double heading_tolerance_rad{0.20};
};

struct SemanticRouteEdge {
    QString id;
    QString from_id;
    QString to_id;
    double distance_m{0.0};
    double max_speed_mps{0.20};
    QVector<QString> zone_ids;
    bool enabled{true};
    bool bidirectional{true};
};

struct SemanticZone {
    QString id;
    QString type{"speed_limit"};
    double max_speed_mps{0.20};
    QVector<QPointF> polygon;
};

struct SemanticDockPoint {
    QString id;
    QString node_id;
    QString approach_node_id;
    double final_tolerance_m{0.05};
    double final_tolerance_rad{0.08};
};

struct SemanticMapData {
    int version{1};
    QString map_id;
    QVector<SemanticRouteNode> route_nodes;
    QVector<SemanticRouteEdge> route_edges;
    QVector<SemanticZone> zones;
    QVector<SemanticDockPoint> dock_points;
};

std::optional<MapNavigationData> loadNavigationData(const QString& path, QString* error = nullptr);
bool saveNavigationData(const QString& path, const MapNavigationData& data, QString* error = nullptr);
std::optional<SemanticMapData> loadSemanticMapData(const QString& path, QString* error = nullptr);
bool saveSemanticMapData(const QString& path, const SemanticMapData& data, QString* error = nullptr);

const NavPoint* findNavPoint(const MapNavigationData& data, const QString& id);
const SemanticRouteNode* findSemanticRouteNode(const SemanticMapData& data, const QString& id);
NavPoint ensureStartPoint(MapNavigationData data);

double normalizeAngle(double radians);
double yawError(double actual, double expected);
double poseDistance(const geometry_msgs::msg::Pose2D& a, const geometry_msgs::msg::Pose2D& b);
bool isStartPoseWithinTolerance(
    const MapNavigationData& data,
    const geometry_msgs::msg::Pose2D& current,
    double* distance_m = nullptr,
    double* yaw_error_rad = nullptr);

agv_msgs::msg::Action toRosAction(const NavActionConfig& action);
agv_msgs::msg::Task buildDeliveryTask(
    const MapNavigationData& data,
    const NavPoint& target,
    const QString& timestamp_id);
std::optional<agv_msgs::msg::Task> buildCruiseTask(
    const MapNavigationData& data,
    const CruiseRoute& route,
    const QString& timestamp_id,
    QString* error = nullptr);

}  // namespace agv::ui
