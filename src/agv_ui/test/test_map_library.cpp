#include "agv_ui/MapLibrary.h"

#include <gtest/gtest.h>
#include <QFile>
#include <QTemporaryDir>
#include <QThread>

namespace {
void touch(const QString& path, const QByteArray& content = "x") {
    QFile f(path);
    ASSERT_TRUE(f.open(QFile::WriteOnly));
    f.write(content);
}
}  // namespace

TEST(MapLibrary, ScansMapGroupsAndSelectsNewest) {
    QTemporaryDir dir;
    ASSERT_TRUE(dir.isValid());

    touch(dir.path() + "/old_map.posegraph");
    touch(dir.path() + "/old_map.data");
    touch(dir.path() + "/old_map.yaml", "image: old_map.pgm\nresolution: 0.05\norigin: [0, 0, 0]\n");
    touch(dir.path() + "/old_map.nav.yaml", "version: 1\nmap_id: old_map\nnav_points: []\n");

    QThread::msleep(20);

    touch(dir.path() + "/new_map.posegraph");
    touch(dir.path() + "/new_map.data");
    touch(dir.path() + "/new_map.yaml", "image: new_map.pgm\nresolution: 0.05\norigin: [0, 0, 0]\n");
    touch(dir.path() + "/new_map.nav.yaml", "version: 1\nmap_id: new_map\nnav_points: []\n");

    const auto maps = agv::ui::scanMapLibrary(dir.path());
    ASSERT_EQ(maps.size(), 2);
    const auto newest = agv::ui::newestMap(maps);
    ASSERT_TRUE(newest.has_value());
    EXPECT_EQ(newest->map_id, "new_map");
    EXPECT_TRUE(newest->posegraph_path.endsWith("new_map.posegraph"));
    EXPECT_TRUE(newest->nav_yaml_path.endsWith("new_map.nav.yaml"));
}

TEST(MapLibrary, IgnoresSemanticYamlCompanionFiles) {
    QTemporaryDir dir;
    ASSERT_TRUE(dir.isValid());

    touch(dir.path() + "/floor.posegraph");
    touch(dir.path() + "/floor.data");
    touch(dir.path() + "/floor.yaml", "image: floor.pgm\nresolution: 0.05\norigin: [0, 0, 0]\n");
    touch(dir.path() + "/floor.nav.yaml", "version: 1\nmap_id: floor\nnav_points: []\n");
    touch(dir.path() + "/floor.semantic.yaml", "map_id: floor\nroute_nodes: []\n");

    const auto maps = agv::ui::scanMapLibrary(dir.path());
    ASSERT_EQ(maps.size(), 1);
    EXPECT_EQ(maps.front().map_id, "floor");
    EXPECT_TRUE(maps.front().yaml_path.endsWith("floor.yaml"));
}

TEST(MapLibrary, NewestMapSkipsIncompleteStaticMapCompanions) {
    QTemporaryDir dir;
    ASSERT_TRUE(dir.isValid());

    touch(dir.path() + "/complete.posegraph");
    touch(dir.path() + "/complete.data");
    touch(dir.path() + "/complete.yaml", "image: complete.pgm\nresolution: 0.05\norigin: [0, 0, 0]\n");
    touch(dir.path() + "/complete.pgm");
    touch(dir.path() + "/complete.nav.yaml", "version: 1\nmap_id: complete\nnav_points: []\n");

    QThread::msleep(20);

    touch(dir.path() + "/incomplete.posegraph");
    touch(dir.path() + "/incomplete.data");
    touch(dir.path() + "/incomplete.nav.yaml", "version: 1\nmap_id: incomplete\nnav_points: []\n");

    const auto maps = agv::ui::scanMapLibrary(dir.path());
    ASSERT_EQ(maps.size(), 2);
    const auto newest = agv::ui::newestMap(maps);
    ASSERT_TRUE(newest.has_value());
    EXPECT_EQ(newest->map_id, "complete");
    EXPECT_TRUE(newest->yaml_path.endsWith("complete.yaml"));
    EXPECT_TRUE(newest->pgm_path.endsWith("complete.pgm"));
}
