#include "agv_ui/NavigationData.h"

#include <gtest/gtest.h>
#include <QFile>
#include <QIODevice>
#include <QTemporaryDir>
#include <string>

using agv::ui::CruiseRoute;
using agv::ui::MapNavigationData;
using agv::ui::NavActionConfig;
using agv::ui::NavPoint;
using agv::ui::SemanticMapData;
using agv::ui::SemanticRouteEdge;
using agv::ui::SemanticRouteNode;
using agv::ui::SemanticZone;

TEST(NavigationData, SavesAndLoadsStartPointAndRoutes) {
    QTemporaryDir dir;
    ASSERT_TRUE(dir.isValid());
    const QString path = dir.path() + "/map_001.nav.yaml";

    MapNavigationData data;
    data.version = 1;
    data.map_id = "map_001";
    data.display_name = QString::fromUtf8("一层");
    data.start_point_id = "np_start";
    data.start_pose.x = 0.0;
    data.start_pose.y = 0.0;
    data.start_pose.theta = 0.0;
    data.start_tolerance_position_m = 0.30;
    data.start_tolerance_yaw_rad = 0.52;

    NavPoint start;
    start.id = "np_start";
    start.name = QString::fromUtf8("起点");
    start.pose = data.start_pose;
    start.position_tolerance_m = 0.30;
    start.heading_tolerance_rad = 0.52;
    data.nav_points.push_back(start);

    NavPoint p;
    p.id = "np_601";
    p.name = "601";
    p.pose.x = 3.2;
    p.pose.y = 1.1;
    p.pose.theta = 0.0;
    NavActionConfig action;
    action.type = "open_door";
    action.name = QString::fromUtf8("开 1 号仓门");
    action.params["door_id"] = 1;
    action.timeout_ms = 5000;
    action.critical = true;
    p.arrival_actions.push_back(action);
    data.nav_points.push_back(p);

    CruiseRoute route;
    route.id = "route_default";
    route.name = QString::fromUtf8("默认巡航");
    route.loops = 0;
    route.point_ids = {"np_start", "np_601"};
    data.cruise_routes.push_back(route);

    QString error;
    ASSERT_TRUE(agv::ui::saveNavigationData(path, data, &error)) << error.toStdString();

    auto loaded = agv::ui::loadNavigationData(path, &error);
    ASSERT_TRUE(loaded.has_value()) << error.toStdString();
    EXPECT_EQ(loaded->map_id, "map_001");
    EXPECT_EQ(loaded->start_point_id, "np_start");
    ASSERT_EQ(loaded->nav_points.size(), 2);
    EXPECT_EQ(loaded->nav_points[0].name, QString::fromUtf8("起点"));
    EXPECT_EQ(loaded->nav_points[1].arrival_actions[0].params.value("door_id").toInt(), 1);
    ASSERT_EQ(loaded->cruise_routes.size(), 1);
    EXPECT_EQ(loaded->cruise_routes[0].point_ids[1], "np_601");
}

TEST(NavigationData, SavesAndLoadsSemanticRouteMap) {
    QTemporaryDir dir;
    ASSERT_TRUE(dir.isValid());
    const QString path = dir.path() + "/map_001.semantic.yaml";

    SemanticMapData data;
    data.version = 1;
    data.map_id = "map_001";

    SemanticRouteNode home;
    home.id = "home";
    home.name = "Home";
    home.type = "waypoint";
    home.pose.x = 0.0;
    home.pose.y = 0.0;
    home.pose.theta = 0.0;
    data.route_nodes.push_back(home);

    SemanticRouteNode dock;
    dock.id = "cabin_dock";
    dock.name = "Cabin Dock";
    dock.type = "dock";
    dock.pose.x = 1.5;
    dock.pose.y = 2.0;
    dock.pose.theta = 1.5708;
    dock.position_tolerance_m = 0.05;
    dock.heading_tolerance_rad = 0.06;
    data.route_nodes.push_back(dock);

    SemanticRouteEdge edge;
    edge.id = "home_to_cabin";
    edge.from_id = "home";
    edge.to_id = "cabin_dock";
    edge.distance_m = 2.5;
    edge.max_speed_mps = 0.08;
    edge.zone_ids = {"dock_slow_zone"};
    edge.bidirectional = true;
    data.route_edges.push_back(edge);

    SemanticZone zone;
    zone.id = "dock_slow_zone";
    zone.type = "speed_limit";
    zone.max_speed_mps = 0.08;
    zone.polygon = {QPointF(0.0, 0.0), QPointF(2.0, 0.0), QPointF(2.0, 2.0)};
    data.zones.push_back(zone);

    QString error;
    ASSERT_TRUE(agv::ui::saveSemanticMapData(path, data, &error)) << error.toStdString();
    QFile saved(path);
    ASSERT_TRUE(saved.open(QIODevice::ReadOnly));
    const QString text = QString::fromUtf8(saved.readAll());
    EXPECT_TRUE(text.contains("route_nodes"));
    EXPECT_TRUE(text.contains("route_edges"));
    EXPECT_TRUE(text.contains("dock_slow_zone"));

    auto loaded = agv::ui::loadSemanticMapData(path, &error);
    ASSERT_TRUE(loaded.has_value()) << error.toStdString();
    EXPECT_EQ(loaded->map_id, "map_001");
    ASSERT_EQ(loaded->route_nodes.size(), 2);
    EXPECT_EQ(loaded->route_nodes[1].id, "cabin_dock");
    ASSERT_EQ(loaded->route_edges.size(), 1);
    EXPECT_EQ(loaded->route_edges[0].zone_ids[0], "dock_slow_zone");
    ASSERT_EQ(loaded->zones.size(), 1);
    EXPECT_NEAR(loaded->zones[0].polygon[2].y(), 2.0, 1e-6);
}

TEST(NavigationData, ChecksStartToleranceByDistanceAndYaw) {
    MapNavigationData data;
    data.start_pose.x = 1.0;
    data.start_pose.y = 2.0;
    data.start_pose.theta = 0.0;
    data.start_tolerance_position_m = 0.30;
    data.start_tolerance_yaw_rad = 0.52;

    geometry_msgs::msg::Pose2D ok;
    ok.x = 1.10;
    ok.y = 2.10;
    ok.theta = 0.20;
    double distance = 0.0;
    double yaw = 0.0;
    EXPECT_TRUE(agv::ui::isStartPoseWithinTolerance(data, ok, &distance, &yaw));
    EXPECT_LT(distance, 0.30);
    EXPECT_LT(yaw, 0.52);

    geometry_msgs::msg::Pose2D far = ok;
    far.x = 1.50;
    EXPECT_FALSE(agv::ui::isStartPoseWithinTolerance(data, far));

    geometry_msgs::msg::Pose2D turned = ok;
    turned.theta = 1.0;
    EXPECT_FALSE(agv::ui::isStartPoseWithinTolerance(data, turned));
}

TEST(NavigationData, BuildsDeliveryAndCruiseTasks) {
    MapNavigationData data;
    data.map_id = "map_001";

    NavPoint start;
    start.id = "np_start";
    start.name = QString::fromUtf8("起点");
    data.nav_points.push_back(start);

    NavPoint target;
    target.id = "np_601";
    target.name = "601";
    target.semantic_node_id = "route_601";
    target.pose.x = 3.0;
    target.pose.y = 1.0;
    NavActionConfig action;
    action.type = "delay";
    action.name = QString::fromUtf8("等待");
    action.params["ms"] = 3000;
    target.arrival_actions.push_back(action);
    data.nav_points.push_back(target);

    const auto delivery = agv::ui::buildDeliveryTask(data, target, "20260515_103000");
    EXPECT_EQ(delivery.mode, agv_msgs::msg::Task::MODE_DELIVERY);
    EXPECT_EQ(delivery.map_id, "map_001");
    ASSERT_EQ(delivery.waypoints.size(), 1);
    EXPECT_EQ(delivery.waypoints[0].name, "route_601");
    ASSERT_EQ(delivery.waypoints[0].actions_on_arrival.size(), 1);

    NavActionConfig aux_action;
    aux_action.type = "aux_push";
    aux_action.name = "aux bay 3";
    aux_action.params["pusher_id"] = 3;
    aux_action.timeout_ms = 7000;
    aux_action.critical = true;
    const auto aux_msg = agv::ui::toRosAction(aux_action);
    EXPECT_EQ(aux_msg.type, agv_msgs::msg::Action::TYPE_AUX_PUSH);
    EXPECT_EQ(aux_msg.name, "aux bay 3");
    EXPECT_EQ(aux_msg.timeout_ms, 7000);
    EXPECT_TRUE(aux_msg.critical);
    EXPECT_NE(aux_msg.params_json.find("\"pusher_id\":3"), std::string::npos);

    CruiseRoute route;
    route.id = "route_default";
    route.name = QString::fromUtf8("默认巡航");
    route.loops = 0;
    route.point_ids = {"np_start", "np_601"};
    QString error;
    const auto cruise = agv::ui::buildCruiseTask(data, route, "20260515_103000", &error);
    ASSERT_TRUE(cruise.has_value()) << error.toStdString();
    EXPECT_EQ(cruise->mode, agv_msgs::msg::Task::MODE_CRUISE);
    ASSERT_EQ(cruise->waypoints.size(), 2);
    EXPECT_EQ(cruise->waypoints[0].name, "np_start");
}
