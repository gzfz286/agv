#include "agv_ui/MapLibrary.h"

#include "agv_ui/NavigationData.h"

#include <QDir>
#include <QFileInfo>
#include <QMap>

namespace agv::ui {
namespace {

QString suffixFor(const QString& file_name) {
    if (file_name.endsWith(".semantic.yaml", Qt::CaseInsensitive)) return {};
    if (file_name.endsWith(".nav.yaml", Qt::CaseInsensitive)) return ".nav.yaml";
    if (file_name.endsWith(".posegraph", Qt::CaseInsensitive)) return ".posegraph";
    if (file_name.endsWith(".data", Qt::CaseInsensitive)) return ".data";
    if (file_name.endsWith(".yaml", Qt::CaseInsensitive)) return ".yaml";
    if (file_name.endsWith(".pgm", Qt::CaseInsensitive)) return ".pgm";
    return {};
}

QString baseNameFor(const QString& file_name, const QString& suffix) {
    QString base = file_name;
    base.chop(suffix.size());
    return base;
}

QDateTime preferredModifiedTime(const MapLibraryEntry& entry) {
    if (!entry.posegraph_path.isEmpty()) {
        const QDateTime t = QFileInfo(entry.posegraph_path).lastModified();
        if (t.isValid()) return t;
    }
    if (!entry.yaml_path.isEmpty()) {
        const QDateTime t = QFileInfo(entry.yaml_path).lastModified();
        if (t.isValid()) return t;
    }
    if (!entry.pgm_path.isEmpty()) {
        const QDateTime t = QFileInfo(entry.pgm_path).lastModified();
        if (t.isValid()) return t;
    }
    if (!entry.nav_yaml_path.isEmpty()) {
        return QFileInfo(entry.nav_yaml_path).lastModified();
    }
    return {};
}

bool isCompleteNavigationMap(const MapLibraryEntry& entry) {
    return !entry.posegraph_path.isEmpty() &&
           !entry.data_path.isEmpty() &&
           !entry.yaml_path.isEmpty() &&
           !entry.pgm_path.isEmpty();
}

}  // namespace

QVector<MapLibraryEntry> scanMapLibrary(const QString& maps_dir) {
    QDir dir(maps_dir);
    QVector<MapLibraryEntry> result;
    if (!dir.exists()) return result;

    QMap<QString, MapLibraryEntry> by_base;
    const QFileInfoList files = dir.entryInfoList(QDir::Files | QDir::Readable, QDir::Name);
    for (const QFileInfo& file : files) {
        const QString suffix = suffixFor(file.fileName());
        if (suffix.isEmpty()) continue;
        const QString base = baseNameFor(file.fileName(), suffix);
        auto& entry = by_base[base];
        if (entry.map_id.isEmpty()) {
            entry.map_id = base;
            entry.display_name = base;
            entry.base_path = dir.absoluteFilePath(base);
        }
        const QString abs = file.absoluteFilePath();
        if (suffix == ".posegraph") entry.posegraph_path = abs;
        else if (suffix == ".data") entry.data_path = abs;
        else if (suffix == ".yaml") entry.yaml_path = abs;
        else if (suffix == ".pgm") entry.pgm_path = abs;
        else if (suffix == ".nav.yaml") entry.nav_yaml_path = abs;
    }

    for (auto it = by_base.begin(); it != by_base.end(); ++it) {
        MapLibraryEntry entry = it.value();
        entry.modified_at = preferredModifiedTime(entry);
        entry.has_required_posegraph_pair =
            !entry.posegraph_path.isEmpty() && !entry.data_path.isEmpty();
        if (!entry.nav_yaml_path.isEmpty()) {
            QString error;
            if (auto data = loadNavigationData(entry.nav_yaml_path, &error)) {
                entry.nav_point_count = static_cast<int>(data->nav_points.size());
                if (!data->display_name.isEmpty()) entry.display_name = data->display_name;
            }
        }
        result.push_back(entry);
    }
    return result;
}

std::optional<MapLibraryEntry> newestMap(const QVector<MapLibraryEntry>& maps) {
    if (maps.empty()) return std::nullopt;
    const MapLibraryEntry* best = nullptr;
    for (const auto& entry : maps) {
        if (!isCompleteNavigationMap(entry)) continue;
        if (best == nullptr ||
            !best->modified_at.isValid() ||
            (entry.modified_at.isValid() && entry.modified_at > best->modified_at)) {
            best = &entry;
        }
    }
    if (best != nullptr) return *best;

    MapLibraryEntry fallback = maps.front();
    for (const auto& entry : maps) {
        if (!fallback.modified_at.isValid() ||
            (entry.modified_at.isValid() && entry.modified_at > fallback.modified_at)) {
            fallback = entry;
        }
    }
    return fallback;
}

QImage loadMapThumbnail(const MapLibraryEntry& entry, int max_side_px) {
    if (entry.pgm_path.isEmpty() || max_side_px <= 0) return {};
    QImage image(entry.pgm_path);
    if (image.isNull()) return {};
    return image.scaled(
        max_side_px,
        max_side_px,
        Qt::KeepAspectRatio,
        Qt::SmoothTransformation);
}

}  // namespace agv::ui
