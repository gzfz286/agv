#include "agv_ui/TaskHistory.h"

#include <gtest/gtest.h>
#include <QTemporaryDir>

TEST(TaskHistory, AppendsAndReadsNewestFirst) {
    QTemporaryDir dir;
    ASSERT_TRUE(dir.isValid());

    agv::ui::TaskHistoryRecord first;
    first.started_at = "2026-05-15T10:30:00+08:00";
    first.ended_at = "2026-05-15T10:32:20+08:00";
    first.mode = "delivery";
    first.task_id = "delivery_1";
    first.task_name = QString::fromUtf8("配送 - 601");
    first.map_id = "map_001";
    first.target = "601";
    first.result = "succeeded";
    first.detail = "completed";

    agv::ui::TaskHistoryRecord second = first;
    second.started_at = "2026-05-15T11:00:00+08:00";
    second.task_id = "cruise_1";
    second.mode = "cruise";
    second.result = "cancelled";
    second.cancelled = true;

    QString error;
    ASSERT_TRUE(agv::ui::appendTaskHistory(dir.path(), first, &error)) << error.toStdString();
    ASSERT_TRUE(agv::ui::appendTaskHistory(dir.path(), second, &error)) << error.toStdString();

    const auto rows = agv::ui::readTaskHistory(dir.path(), 10, &error);
    ASSERT_EQ(rows.size(), 2);
    EXPECT_EQ(rows[0].task_id, "cruise_1");
    EXPECT_TRUE(rows[0].cancelled);
    EXPECT_EQ(rows[1].task_id, "delivery_1");
}
