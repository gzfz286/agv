#include "agv_ui/NavigationData.h"

#include <QDir>
#include <QFileInfo>
#include <QJsonDocument>
#include <QJsonObject>
#include <cmath>
#include <fstream>
#include <yaml-cpp/yaml.h>

namespace agv::ui {
namespace {

std::string utf8(const QString& value) {
    const QByteArray bytes = value.toUtf8();
    return std::string(bytes.constData(), static_cast<size_t>(bytes.size()));
}

QString qstr(const std::string& value) {
    return QString::fromUtf8(value.data(), static_cast<int>(value.size()));
}

template <typename T>
T yamlValue(const YAML::Node& node, const char* key, const T& fallback) {
    try {
        return node && node[key] ? node[key].as<T>() : fallback;
    } catch (const std::exception&) {
        return fallback;
    }
}

QString yamlString(const YAML::Node& node, const char* key, const QString& fallback = {}) {
    if (!node || !node[key]) return fallback;
    try {
        return qstr(node[key].as<std::string>());
    } catch (const std::exception&) {
        return fallback;
    }
}

geometry_msgs::msg::Pose2D yamlPose(const YAML::Node& node) {
    geometry_msgs::msg::Pose2D pose;
    pose.x = yamlValue<double>(node, "x", 0.0);
    pose.y = yamlValue<double>(node, "y", 0.0);
    pose.theta = yamlValue<double>(node, "theta", 0.0);
    return pose;
}

void emitPose(YAML::Emitter& out, const geometry_msgs::msg::Pose2D& pose) {
    out << YAML::BeginMap
        << YAML::Key << "x" << YAML::Value << pose.x
        << YAML::Key << "y" << YAML::Value << pose.y
        << YAML::Key << "theta" << YAML::Value << pose.theta
        << YAML::EndMap;
}

QVariant yamlScalarToVariant(const YAML::Node& node) {
    if (!node || !node.IsScalar()) return {};
    try {
        return node.as<int>();
    } catch (const std::exception&) {
    }
    try {
        return node.as<double>();
    } catch (const std::exception&) {
    }
    try {
        return node.as<bool>();
    } catch (const std::exception&) {
    }
    try {
        return qstr(node.as<std::string>());
    } catch (const std::exception&) {
        return {};
    }
}

QMap<QString, QVariant> yamlParams(const YAML::Node& node) {
    QMap<QString, QVariant> out;
    if (!node || !node.IsMap()) return out;
    for (auto it = node.begin(); it != node.end(); ++it) {
        const QString key = qstr(it->first.as<std::string>());
        out[key] = yamlScalarToVariant(it->second);
    }
    return out;
}

void emitVariant(YAML::Emitter& out, const QVariant& value) {
    if (value.typeId() == QMetaType::Bool) {
        out << value.toBool();
    } else if (value.typeId() == QMetaType::Int ||
               value.typeId() == QMetaType::LongLong ||
               value.typeId() == QMetaType::UInt ||
               value.typeId() == QMetaType::ULongLong) {
        out << value.toLongLong();
    } else if (value.canConvert<double>() &&
               value.typeId() != QMetaType::QString &&
               value.typeId() != QMetaType::QByteArray) {
        out << value.toDouble();
    } else {
        out << utf8(value.toString());
    }
}

void emitParams(YAML::Emitter& out, const QMap<QString, QVariant>& params) {
    out << YAML::BeginMap;
    for (auto it = params.begin(); it != params.end(); ++it) {
        out << YAML::Key << utf8(it.key()) << YAML::Value;
        emitVariant(out, it.value());
    }
    out << YAML::EndMap;
}

uint8_t actionType(const QString& type) {
    using A = agv_msgs::msg::Action;
    if (type == "delay") return A::TYPE_DELAY;
    if (type == "open_door") return A::TYPE_OPEN_DOOR;
    if (type == "close_door") return A::TYPE_CLOSE_DOOR;
    if (type == "push_out" || type == "push") return A::TYPE_PUSH_OUT;
    if (type == "retract") return A::TYPE_RETRACT;
    if (type == "aux_push") return A::TYPE_AUX_PUSH;
    if (type == "aux_in") return A::TYPE_AUX_IN;
    if (type == "rotate") return A::TYPE_ROTATE;
    if (type == "wait_signal") return A::TYPE_WAIT_SIGNAL;
    if (type == "sound_cue") return A::TYPE_SOUND_CUE;
    if (type == "move_relative") return A::TYPE_MOVE_RELATIVE;
    if (type == "wait_confirm") return A::TYPE_WAIT_CONFIRM;
    return A::TYPE_CUSTOM;
}

QJsonObject paramsToJson(const QMap<QString, QVariant>& params) {
    QJsonObject obj;
    for (auto it = params.begin(); it != params.end(); ++it) {
        const QVariant& value = it.value();
        if (value.typeId() == QMetaType::Bool) obj[it.key()] = value.toBool();
        else if (value.typeId() == QMetaType::Int ||
                 value.typeId() == QMetaType::LongLong ||
                 value.typeId() == QMetaType::UInt ||
                 value.typeId() == QMetaType::ULongLong) obj[it.key()] = value.toLongLong();
        else if (value.canConvert<double>() &&
                 value.typeId() != QMetaType::QString &&
                 value.typeId() != QMetaType::QByteArray) obj[it.key()] = value.toDouble();
        else obj[it.key()] = value.toString();
    }
    return obj;
}

QString actionTypeName(uint8_t type) {
    using A = agv_msgs::msg::Action;
    switch (type) {
        case A::TYPE_DELAY: return "delay";
        case A::TYPE_OPEN_DOOR: return "open_door";
        case A::TYPE_CLOSE_DOOR: return "close_door";
        case A::TYPE_PUSH_OUT: return "push_out";
        case A::TYPE_RETRACT: return "retract";
        case A::TYPE_AUX_PUSH: return "aux_push";
        case A::TYPE_AUX_IN: return "aux_in";
        case A::TYPE_ROTATE: return "rotate";
        case A::TYPE_WAIT_SIGNAL: return "wait_signal";
        case A::TYPE_SOUND_CUE: return "sound_cue";
        case A::TYPE_MOVE_RELATIVE: return "move_relative";
        case A::TYPE_WAIT_CONFIRM: return "wait_confirm";
        default: return "custom";
    }
}

QString waypointRouteNodeId(const NavPoint& point) {
    if (!point.semantic_node_id.isEmpty()) return point.semantic_node_id;
    if (!point.id.isEmpty()) return point.id;
    return point.name;
}

NavActionConfig parseAction(const YAML::Node& node) {
    NavActionConfig action;
    action.type = yamlString(node, "type", "delay");
    action.name = yamlString(node, "name", actionTypeName(actionType(action.type)));
    action.timeout_ms = yamlValue<int>(node, "timeout_ms", 30000);
    action.critical = yamlValue<bool>(node, "critical", false);
    action.params = yamlParams(node["params"]);
    return action;
}

NavPoint parsePoint(const YAML::Node& node) {
    NavPoint point;
    point.id = yamlString(node, "id");
    point.name = yamlString(node, "name", point.id);
    point.semantic_node_id = yamlString(node, "semantic_node_id", point.id);
    point.pose = yamlPose(node["pose"]);
    point.position_tolerance_m = yamlValue<double>(node, "position_tolerance_m", 0.20);
    point.heading_tolerance_rad = yamlValue<double>(node, "heading_tolerance_rad", 3.14);
    const YAML::Node actions = node["arrival_actions"];
    if (actions && actions.IsSequence()) {
        for (const auto& action_node : actions) {
            point.arrival_actions.push_back(parseAction(action_node));
        }
    }
    return point;
}

CruiseRoute parseRoute(const YAML::Node& node) {
    CruiseRoute route;
    route.id = yamlString(node, "id");
    route.name = yamlString(node, "name", route.id);
    route.loops = yamlValue<int>(node, "loops", 0);
    const YAML::Node points = node["point_ids"];
    if (points && points.IsSequence()) {
        for (const auto& point : points) {
            route.point_ids.push_back(qstr(point.as<std::string>()));
        }
    }
    return route;
}

QVector<QString> yamlStringList(const YAML::Node& node) {
    QVector<QString> values;
    if (!node || !node.IsSequence()) return values;
    for (const auto& item : node) {
        try {
            values.push_back(qstr(item.as<std::string>()));
        } catch (const std::exception&) {
        }
    }
    return values;
}

QVector<QPointF> yamlPolygon(const YAML::Node& node) {
    QVector<QPointF> points;
    if (!node || !node.IsSequence()) return points;
    for (const auto& item : node) {
        if (!item || !item.IsSequence() || item.size() < 2) continue;
        try {
            points.push_back(QPointF(item[0].as<double>(), item[1].as<double>()));
        } catch (const std::exception&) {
        }
    }
    return points;
}

SemanticRouteNode parseSemanticRouteNode(const YAML::Node& node) {
    SemanticRouteNode route_node;
    route_node.id = yamlString(node, "id");
    route_node.name = yamlString(node, "name", route_node.id);
    route_node.type = yamlString(node, "type", "waypoint");
    route_node.pose = yamlPose(node["pose"]);
    route_node.position_tolerance_m = yamlValue<double>(node, "position_tolerance_m", 0.20);
    route_node.heading_tolerance_rad = yamlValue<double>(node, "heading_tolerance_rad", 0.20);
    return route_node;
}

SemanticRouteEdge parseSemanticRouteEdge(const YAML::Node& node) {
    SemanticRouteEdge edge;
    edge.id = yamlString(node, "id");
    edge.from_id = yamlString(node, "from");
    edge.to_id = yamlString(node, "to");
    edge.distance_m = yamlValue<double>(node, "distance_m", 0.0);
    edge.max_speed_mps = yamlValue<double>(node, "max_speed_mps", 0.20);
    edge.zone_ids = yamlStringList(node["zone_ids"]);
    edge.enabled = yamlValue<bool>(node, "enabled", true);
    edge.bidirectional = yamlValue<bool>(node, "bidirectional", true);
    return edge;
}

SemanticZone parseSemanticZone(const YAML::Node& node) {
    SemanticZone zone;
    zone.id = yamlString(node, "id");
    zone.type = yamlString(node, "type", "speed_limit");
    zone.max_speed_mps = yamlValue<double>(node, "max_speed_mps", 0.20);
    zone.polygon = yamlPolygon(node["polygon"]);
    return zone;
}

SemanticDockPoint parseSemanticDockPoint(const YAML::Node& node) {
    SemanticDockPoint dock;
    dock.id = yamlString(node, "id");
    dock.node_id = yamlString(node, "node_id", dock.id);
    dock.approach_node_id = yamlString(node, "approach_node_id");
    dock.final_tolerance_m = yamlValue<double>(node, "final_tolerance_m", 0.05);
    dock.final_tolerance_rad = yamlValue<double>(node, "final_tolerance_rad", 0.08);
    return dock;
}

void emitAction(YAML::Emitter& out, const NavActionConfig& action) {
    out << YAML::BeginMap
        << YAML::Key << "type" << YAML::Value << utf8(action.type)
        << YAML::Key << "name" << YAML::Value << utf8(action.name)
        << YAML::Key << "params" << YAML::Value;
    emitParams(out, action.params);
    out << YAML::Key << "timeout_ms" << YAML::Value << action.timeout_ms
        << YAML::Key << "critical" << YAML::Value << action.critical
        << YAML::EndMap;
}

void emitPoint(YAML::Emitter& out, const NavPoint& point) {
    out << YAML::BeginMap
        << YAML::Key << "id" << YAML::Value << utf8(point.id)
        << YAML::Key << "name" << YAML::Value << utf8(point.name)
        << YAML::Key << "semantic_node_id" << YAML::Value << utf8(waypointRouteNodeId(point))
        << YAML::Key << "pose" << YAML::Value;
    emitPose(out, point.pose);
    out << YAML::Key << "position_tolerance_m" << YAML::Value << point.position_tolerance_m
        << YAML::Key << "heading_tolerance_rad" << YAML::Value << point.heading_tolerance_rad
        << YAML::Key << "arrival_actions" << YAML::Value << YAML::BeginSeq;
    for (const auto& action : point.arrival_actions) emitAction(out, action);
    out << YAML::EndSeq << YAML::EndMap;
}

void emitStringList(YAML::Emitter& out, const QVector<QString>& values) {
    out << YAML::BeginSeq;
    for (const auto& value : values) out << utf8(value);
    out << YAML::EndSeq;
}

void emitPolygon(YAML::Emitter& out, const QVector<QPointF>& polygon) {
    out << YAML::BeginSeq;
    for (const auto& point : polygon) {
        out << YAML::Flow << YAML::BeginSeq << point.x() << point.y() << YAML::EndSeq;
    }
    out << YAML::Block << YAML::EndSeq;
}

void emitSemanticRouteNode(YAML::Emitter& out, const SemanticRouteNode& node) {
    out << YAML::BeginMap
        << YAML::Key << "id" << YAML::Value << utf8(node.id)
        << YAML::Key << "name" << YAML::Value << utf8(node.name)
        << YAML::Key << "type" << YAML::Value << utf8(node.type)
        << YAML::Key << "pose" << YAML::Value;
    emitPose(out, node.pose);
    out << YAML::Key << "position_tolerance_m" << YAML::Value << node.position_tolerance_m
        << YAML::Key << "heading_tolerance_rad" << YAML::Value << node.heading_tolerance_rad
        << YAML::EndMap;
}

void emitSemanticRouteEdge(YAML::Emitter& out, const SemanticRouteEdge& edge) {
    out << YAML::BeginMap
        << YAML::Key << "id" << YAML::Value << utf8(edge.id)
        << YAML::Key << "from" << YAML::Value << utf8(edge.from_id)
        << YAML::Key << "to" << YAML::Value << utf8(edge.to_id)
        << YAML::Key << "distance_m" << YAML::Value << edge.distance_m
        << YAML::Key << "max_speed_mps" << YAML::Value << edge.max_speed_mps
        << YAML::Key << "zone_ids" << YAML::Value;
    emitStringList(out, edge.zone_ids);
    out << YAML::Key << "enabled" << YAML::Value << edge.enabled
        << YAML::Key << "bidirectional" << YAML::Value << edge.bidirectional
        << YAML::EndMap;
}

void emitSemanticZone(YAML::Emitter& out, const SemanticZone& zone) {
    out << YAML::BeginMap
        << YAML::Key << "id" << YAML::Value << utf8(zone.id)
        << YAML::Key << "type" << YAML::Value << utf8(zone.type)
        << YAML::Key << "max_speed_mps" << YAML::Value << zone.max_speed_mps
        << YAML::Key << "polygon" << YAML::Value;
    emitPolygon(out, zone.polygon);
    out << YAML::EndMap;
}

void emitSemanticDockPoint(YAML::Emitter& out, const SemanticDockPoint& dock) {
    out << YAML::BeginMap
        << YAML::Key << "id" << YAML::Value << utf8(dock.id)
        << YAML::Key << "node_id" << YAML::Value << utf8(dock.node_id)
        << YAML::Key << "approach_node_id" << YAML::Value << utf8(dock.approach_node_id)
        << YAML::Key << "final_tolerance_m" << YAML::Value << dock.final_tolerance_m
        << YAML::Key << "final_tolerance_rad" << YAML::Value << dock.final_tolerance_rad
        << YAML::EndMap;
}

}  // namespace

std::optional<MapNavigationData> loadNavigationData(const QString& path, QString* error) {
    try {
        const YAML::Node root = YAML::LoadFile(utf8(path));
        MapNavigationData data;
        data.version = yamlValue<int>(root, "version", 1);
        data.map_id = yamlString(root, "map_id");
        data.display_name = yamlString(root, "display_name", data.map_id);
        data.start_point_id = yamlString(root, "start_point_id", "np_start");
        data.start_pose = yamlPose(root["start_pose"]);
        const YAML::Node tol = root["start_tolerance"];
        data.start_tolerance_position_m = yamlValue<double>(tol, "position_m", 0.30);
        data.start_tolerance_yaw_rad = yamlValue<double>(tol, "yaw_rad", 0.52);

        const YAML::Node points = root["nav_points"];
        if (points && points.IsSequence()) {
            for (const auto& point : points) data.nav_points.push_back(parsePoint(point));
        }

        const YAML::Node routes = root["cruise_routes"];
        if (routes && routes.IsSequence()) {
            for (const auto& route : routes) data.cruise_routes.push_back(parseRoute(route));
        }
        return data;
    } catch (const std::exception& ex) {
        if (error) *error = QString::fromUtf8(ex.what());
        return std::nullopt;
    }
}

bool saveNavigationData(const QString& path, const MapNavigationData& data, QString* error) {
    QFileInfo info(path);
    if (!info.dir().exists() && !info.dir().mkpath(".")) {
        if (error) *error = QString("failed to create %1").arg(info.dir().absolutePath());
        return false;
    }

    YAML::Emitter out;
    out << YAML::BeginMap
        << YAML::Key << "version" << YAML::Value << data.version
        << YAML::Key << "map_id" << YAML::Value << utf8(data.map_id)
        << YAML::Key << "display_name" << YAML::Value << utf8(data.display_name)
        << YAML::Key << "start_point_id" << YAML::Value << utf8(data.start_point_id)
        << YAML::Key << "start_pose" << YAML::Value;
    emitPose(out, data.start_pose);
    out << YAML::Key << "start_tolerance" << YAML::Value << YAML::BeginMap
        << YAML::Key << "position_m" << YAML::Value << data.start_tolerance_position_m
        << YAML::Key << "yaw_rad" << YAML::Value << data.start_tolerance_yaw_rad
        << YAML::EndMap
        << YAML::Key << "nav_points" << YAML::Value << YAML::BeginSeq;
    for (const auto& point : data.nav_points) emitPoint(out, point);
    out << YAML::EndSeq
        << YAML::Key << "cruise_routes" << YAML::Value << YAML::BeginSeq;
    for (const auto& route : data.cruise_routes) {
        out << YAML::BeginMap
            << YAML::Key << "id" << YAML::Value << utf8(route.id)
            << YAML::Key << "name" << YAML::Value << utf8(route.name)
            << YAML::Key << "loops" << YAML::Value << route.loops
            << YAML::Key << "point_ids" << YAML::Value << YAML::BeginSeq;
        for (const auto& point_id : route.point_ids) out << utf8(point_id);
        out << YAML::EndSeq << YAML::EndMap;
    }
    out << YAML::EndSeq << YAML::EndMap;

    if (!out.good()) {
        if (error) *error = QString::fromUtf8(out.GetLastError().c_str());
        return false;
    }

    std::ofstream file(utf8(path), std::ios::binary | std::ios::trunc);
    if (!file) {
        if (error) *error = QString("failed to open %1").arg(path);
        return false;
    }
    file << out.c_str() << "\n";
    return true;
}

std::optional<SemanticMapData> loadSemanticMapData(const QString& path, QString* error) {
    try {
        const YAML::Node root = YAML::LoadFile(utf8(path));
        SemanticMapData data;
        data.version = yamlValue<int>(root, "version", 1);
        data.map_id = yamlString(root, "map_id");

        const YAML::Node route_nodes = root["route_nodes"];
        if (route_nodes && route_nodes.IsSequence()) {
            for (const auto& node : route_nodes) {
                data.route_nodes.push_back(parseSemanticRouteNode(node));
            }
        }

        const YAML::Node route_edges = root["route_edges"];
        if (route_edges && route_edges.IsSequence()) {
            for (const auto& node : route_edges) {
                data.route_edges.push_back(parseSemanticRouteEdge(node));
            }
        }

        const YAML::Node zones = root["zones"];
        if (zones && zones.IsSequence()) {
            for (const auto& node : zones) {
                data.zones.push_back(parseSemanticZone(node));
            }
        }

        const YAML::Node dock_points = root["dock_points"];
        if (dock_points && dock_points.IsSequence()) {
            for (const auto& node : dock_points) {
                data.dock_points.push_back(parseSemanticDockPoint(node));
            }
        }
        return data;
    } catch (const std::exception& ex) {
        if (error) *error = QString::fromUtf8(ex.what());
        return std::nullopt;
    }
}

bool saveSemanticMapData(const QString& path, const SemanticMapData& data, QString* error) {
    QFileInfo info(path);
    if (!info.dir().exists() && !info.dir().mkpath(".")) {
        if (error) *error = QString("failed to create %1").arg(info.dir().absolutePath());
        return false;
    }

    YAML::Emitter out;
    out << YAML::BeginMap
        << YAML::Key << "version" << YAML::Value << data.version
        << YAML::Key << "map_id" << YAML::Value << utf8(data.map_id)
        << YAML::Key << "route_nodes" << YAML::Value << YAML::BeginSeq;
    for (const auto& node : data.route_nodes) emitSemanticRouteNode(out, node);
    out << YAML::EndSeq
        << YAML::Key << "route_edges" << YAML::Value << YAML::BeginSeq;
    for (const auto& edge : data.route_edges) emitSemanticRouteEdge(out, edge);
    out << YAML::EndSeq
        << YAML::Key << "zones" << YAML::Value << YAML::BeginSeq;
    for (const auto& zone : data.zones) emitSemanticZone(out, zone);
    out << YAML::EndSeq
        << YAML::Key << "dock_points" << YAML::Value << YAML::BeginSeq;
    for (const auto& dock : data.dock_points) emitSemanticDockPoint(out, dock);
    out << YAML::EndSeq << YAML::EndMap;

    if (!out.good()) {
        if (error) *error = QString::fromUtf8(out.GetLastError().c_str());
        return false;
    }

    std::ofstream file(utf8(path), std::ios::binary | std::ios::trunc);
    if (!file) {
        if (error) *error = QString("failed to open %1").arg(path);
        return false;
    }
    file << out.c_str() << "\n";
    return true;
}

const NavPoint* findNavPoint(const MapNavigationData& data, const QString& id) {
    for (const auto& point : data.nav_points) {
        if (point.id == id) return &point;
    }
    return nullptr;
}

const SemanticRouteNode* findSemanticRouteNode(const SemanticMapData& data, const QString& id) {
    for (const auto& node : data.route_nodes) {
        if (node.id == id) return &node;
    }
    return nullptr;
}

NavPoint ensureStartPoint(MapNavigationData data) {
    if (const NavPoint* existing = findNavPoint(data, data.start_point_id)) return *existing;
    NavPoint start;
    start.id = data.start_point_id.isEmpty() ? "np_start" : data.start_point_id;
    start.name = QString::fromUtf8("起点");
    start.pose = data.start_pose;
    start.position_tolerance_m = data.start_tolerance_position_m;
    start.heading_tolerance_rad = data.start_tolerance_yaw_rad;
    return start;
}

double normalizeAngle(double radians) {
    while (radians > M_PI) radians -= 2.0 * M_PI;
    while (radians < -M_PI) radians += 2.0 * M_PI;
    return radians;
}

double yawError(double actual, double expected) {
    return std::abs(normalizeAngle(actual - expected));
}

double poseDistance(const geometry_msgs::msg::Pose2D& a, const geometry_msgs::msg::Pose2D& b) {
    return std::hypot(a.x - b.x, a.y - b.y);
}

bool isStartPoseWithinTolerance(
    const MapNavigationData& data,
    const geometry_msgs::msg::Pose2D& current,
    double* distance_m,
    double* yaw_error_rad) {
    const double distance = poseDistance(current, data.start_pose);
    const double yaw = yawError(current.theta, data.start_pose.theta);
    if (distance_m) *distance_m = distance;
    if (yaw_error_rad) *yaw_error_rad = yaw;
    return distance <= data.start_tolerance_position_m &&
           yaw <= data.start_tolerance_yaw_rad;
}

agv_msgs::msg::Action toRosAction(const NavActionConfig& action) {
    agv_msgs::msg::Action msg;
    msg.type = actionType(action.type);
    msg.name = action.name.toStdString();
    msg.params_json = QJsonDocument(paramsToJson(action.params))
        .toJson(QJsonDocument::Compact)
        .toStdString();
    msg.timeout_ms = action.timeout_ms;
    msg.critical = action.critical;
    return msg;
}

agv_msgs::msg::Task buildDeliveryTask(
    const MapNavigationData& data,
    const NavPoint& target,
    const QString& timestamp_id) {
    agv_msgs::msg::Task task;
    task.id = QString("delivery_%1_%2").arg(timestamp_id, target.id).toStdString();
    task.name = QString::fromUtf8("配送 - %1").arg(target.name).toStdString();
    task.mode = agv_msgs::msg::Task::MODE_DELIVERY;
    task.map_id = data.map_id.toStdString();
    task.on_fail = agv_msgs::msg::Task::FAIL_RETRY;
    task.max_retries = 2;

    agv_msgs::msg::Waypoint waypoint;
    waypoint.name = waypointRouteNodeId(target).toStdString();
    waypoint.pose = target.pose;
    waypoint.position_tolerance_m = target.position_tolerance_m;
    waypoint.heading_tolerance_rad = target.heading_tolerance_rad;
    for (const auto& action : target.arrival_actions) {
        waypoint.actions_on_arrival.push_back(toRosAction(action));
    }
    task.waypoints.push_back(waypoint);
    return task;
}

std::optional<agv_msgs::msg::Task> buildCruiseTask(
    const MapNavigationData& data,
    const CruiseRoute& route,
    const QString& timestamp_id,
    QString* error) {
    agv_msgs::msg::Task task;
    task.id = QString("cruise_%1_%2").arg(timestamp_id, route.id).toStdString();
    task.name = QString::fromUtf8("巡航 - %1").arg(route.name).toStdString();
    task.mode = agv_msgs::msg::Task::MODE_CRUISE;
    task.map_id = data.map_id.toStdString();
    task.cruise_loops = route.loops;
    task.on_fail = agv_msgs::msg::Task::FAIL_RETRY;
    task.max_retries = 2;

    for (const auto& point_id : route.point_ids) {
        const NavPoint* point = findNavPoint(data, point_id);
        if (!point) {
            if (error) *error = QString("missing nav point %1").arg(point_id);
            return std::nullopt;
        }
        agv_msgs::msg::Waypoint waypoint;
        waypoint.name = waypointRouteNodeId(*point).toStdString();
        waypoint.pose = point->pose;
        waypoint.position_tolerance_m = point->position_tolerance_m;
        waypoint.heading_tolerance_rad = point->heading_tolerance_rad;
        for (const auto& action : point->arrival_actions) {
            waypoint.actions_on_arrival.push_back(toRosAction(action));
        }
        task.waypoints.push_back(waypoint);
    }
    return task;
}

}  // namespace agv::ui
