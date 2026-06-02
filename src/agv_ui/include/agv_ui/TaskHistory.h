#pragma once

#include <QString>
#include <QVector>

namespace agv::ui {

struct TaskHistoryRecord {
    QString started_at;
    QString ended_at;
    QString mode;
    QString task_id;
    QString task_name;
    QString map_id;
    QString target;
    QString result;
    bool cancelled{false};
    bool emergency_stop{false};
    QString detail;
};

bool appendTaskHistory(const QString& history_dir, const TaskHistoryRecord& record, QString* error = nullptr);
QVector<TaskHistoryRecord> readTaskHistory(const QString& history_dir, int limit, QString* error = nullptr);
QString defaultTaskHistoryDir();

}  // namespace agv::ui
