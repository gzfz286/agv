#pragma once

#include <QWidget>

namespace agv::ui {
class RosBridge;

class SettingsPage : public QWidget {
    Q_OBJECT
public:
    explicit SettingsPage(RosBridge* bridge, QWidget* parent = nullptr);

private:
    RosBridge* bridge_;
};

} // namespace agv::ui
