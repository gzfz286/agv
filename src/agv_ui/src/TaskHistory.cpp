#include "agv_ui/TaskHistory.h"

#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <algorithm>

namespace agv::ui {
namespace {

QJsonObject toJson(const TaskHistoryRecord& record) {
    QJsonObject obj;
    obj["started_at"] = record.started_at;
    obj["ended_at"] = record.ended_at;
    obj["mode"] = record.mode;
    obj["task_id"] = record.task_id;
    obj["task_name"] = record.task_name;
    obj["map_id"] = record.map_id;
    obj["target"] = record.target;
    obj["result"] = record.result;
    obj["cancelled"] = record.cancelled;
    obj["emergency_stop"] = record.emergency_stop;
    obj["detail"] = record.detail;
    return obj;
}

TaskHistoryRecord fromJson(const QJsonObject& obj) {
    TaskHistoryRecord record;
    record.started_at = obj.value("started_at").toString();
    record.ended_at = obj.value("ended_at").toString();
    record.mode = obj.value("mode").toString();
    record.task_id = obj.value("task_id").toString();
    record.task_name = obj.value("task_name").toString();
    record.map_id = obj.value("map_id").toString();
    record.target = obj.value("target").toString();
    record.result = obj.value("result").toString();
    record.cancelled = obj.value("cancelled").toBool(false);
    record.emergency_stop = obj.value("emergency_stop").toBool(false);
    record.detail = obj.value("detail").toString();
    return record;
}

QString historyFileName(const TaskHistoryRecord& record) {
    QString month = record.started_at.left(7).remove("-");
    if (month.size() != 6) {
        month = QDateTime::currentDateTime().toString("yyyyMM");
    }
    return QString("task_history_%1.jsonl").arg(month);
}

}  // namespace

QString defaultTaskHistoryDir() {
    return QDir::home().filePath("agv_ws/log/task_history");
}

bool appendTaskHistory(const QString& history_dir, const TaskHistoryRecord& record, QString* error) {
    QDir dir(history_dir);
    if (!dir.exists() && !dir.mkpath(".")) {
        if (error) *error = QString("failed to create %1").arg(history_dir);
        return false;
    }

    QFile file(dir.filePath(historyFileName(record)));
    if (!file.open(QFile::WriteOnly | QFile::Append | QFile::Text)) {
        if (error) *error = file.errorString();
        return false;
    }

    const QByteArray line = QJsonDocument(toJson(record)).toJson(QJsonDocument::Compact);
    file.write(line);
    file.write("\n");
    return true;
}

QVector<TaskHistoryRecord> readTaskHistory(const QString& history_dir, int limit, QString* error) {
    QVector<TaskHistoryRecord> records;
    QDir dir(history_dir);
    if (!dir.exists()) return records;

    const QFileInfoList files = dir.entryInfoList(
        QStringList{"task_history_*.jsonl"},
        QDir::Files | QDir::Readable,
        QDir::Name);

    for (const QFileInfo& info : files) {
        QFile file(info.absoluteFilePath());
        if (!file.open(QFile::ReadOnly | QFile::Text)) {
            if (error) *error = file.errorString();
            continue;
        }
        while (!file.atEnd()) {
            const QByteArray line = file.readLine().trimmed();
            if (line.isEmpty()) continue;
            QJsonParseError parse_error;
            const QJsonDocument doc = QJsonDocument::fromJson(line, &parse_error);
            if (parse_error.error != QJsonParseError::NoError || !doc.isObject()) continue;
            records.push_back(fromJson(doc.object()));
        }
    }

    std::sort(records.begin(), records.end(), [](const auto& a, const auto& b) {
        return a.started_at > b.started_at;
    });
    if (limit > 0 && records.size() > limit) {
        records.resize(limit);
    }
    return records;
}

}  // namespace agv::ui
