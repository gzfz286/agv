#pragma once

#include <QDateTime>
#include <QImage>
#include <QString>
#include <QVector>
#include <optional>

namespace agv::ui {

struct MapLibraryEntry {
    QString map_id;
    QString display_name;
    QString base_path;
    QString posegraph_path;
    QString data_path;
    QString yaml_path;
    QString pgm_path;
    QString nav_yaml_path;
    QDateTime modified_at;
    int nav_point_count{0};
    bool has_required_posegraph_pair{false};
};

QVector<MapLibraryEntry> scanMapLibrary(const QString& maps_dir);
std::optional<MapLibraryEntry> newestMap(const QVector<MapLibraryEntry>& maps);
QImage loadMapThumbnail(const MapLibraryEntry& entry, int max_side_px = 220);

}  // namespace agv::ui
