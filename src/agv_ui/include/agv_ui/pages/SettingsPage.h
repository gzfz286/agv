#pragma once

#include <QWidget>

class QLabel;
class QString;

namespace agv::ui {
class ApiDebugPage;
class HardwareConfigPage;
class MapEditorPage;
class NewMapPage;
class RosBridge;
class TaskEditorPage;
class TouchButton;

class SettingsPage : public QWidget {
    Q_OBJECT
public:
    explicit SettingsPage(RosBridge* bridge, QWidget* parent = nullptr);

signals:
    void backRequested();

private:
    QWidget* buildSystemTab();
    QWidget* buildDockAlignmentModeCard();
    QWidget* buildVisualDockingCard();
    QWidget* buildPhoneRemoteCard();
    QWidget* buildTofCollisionCard();
    QWidget* buildDepthObstacleModeCard();
    QWidget* buildDiagnosticsModeCard();
    void updateDockAlignmentMode(const QString& mode);
    void setDockAlignmentMode(const QString& mode);
    void onDockAlignmentModeSetResult(bool success, const QString& message);
    void updatePhoneRemoteEnabled(bool enabled);
    void togglePhoneRemote();
    void onPhoneRemoteSetResult(bool success, const QString& message);
    void updateVisualDockingEnabled(bool enabled);
    void toggleVisualDocking();
    void onVisualDockingSetResult(bool success, const QString& message);
    void updateTofCollisionEnabled(bool enabled);
    void toggleTofCollision();
    void onTofCollisionSetResult(bool success, const QString& message);
    void updateDepthObstacleMode(const QString& mode);
    void setDepthObstacleMode(const QString& mode);
    void onDepthObstacleModeSetResult(bool success, const QString& message);
    void showDepthObstacleRestartDialog();
    void restartFullProgram();
    void updateDiagnosticsMode(const QString& mode);
    void toggleDiagnosticsMode();
    void onDiagnosticsModeSetResult(bool success, const QString& message);

    RosBridge* bridge_;
    ApiDebugPage* api_debug_page_{nullptr};
    HardwareConfigPage* hardware_page_{nullptr};
    MapEditorPage* map_editor_{nullptr};
    NewMapPage* new_map_page_{nullptr};
    TaskEditorPage* task_editor_{nullptr};
    QLabel* dock_alignment_mode_label_{nullptr};
    TouchButton* dock_alignment_laser_btn_{nullptr};
    TouchButton* dock_alignment_reflector_btn_{nullptr};
    TouchButton* dock_alignment_hybrid_btn_{nullptr};
    QLabel* visual_docking_label_{nullptr};
    TouchButton* visual_docking_toggle_btn_{nullptr};
    QLabel* phone_remote_label_{nullptr};
    TouchButton* phone_remote_toggle_btn_{nullptr};
    QLabel* tof_collision_label_{nullptr};
    TouchButton* tof_collision_toggle_btn_{nullptr};
    QLabel* depth_obstacle_mode_label_{nullptr};
    TouchButton* depth_obstacle_off_btn_{nullptr};
    TouchButton* depth_obstacle_simple_btn_{nullptr};
    TouchButton* depth_obstacle_costmap_btn_{nullptr};
    QLabel* diagnostics_mode_label_{nullptr};
    TouchButton* diagnostics_toggle_btn_{nullptr};
    QString dock_alignment_mode_{"hybrid"};
    bool visual_docking_enabled_{false};
    bool phone_remote_enabled_{false};
    bool tof_collision_enabled_{true};
    QString depth_obstacle_mode_{"simple"};
    bool diagnostics_debug_enabled_{false};
};

} // namespace agv::ui
