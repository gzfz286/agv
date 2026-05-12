#pragma once

#include <QWidget>

namespace agv::ui {
class RosBridge;
class ScanCanvas;
class LogPanel;

class DebugPage : public QWidget {
    Q_OBJECT
public:
    explicit DebugPage(RosBridge* bridge, QWidget* parent = nullptr);

    LogPanel* logPanel() { return log_; }

private:
    RosBridge*  bridge_;
    ScanCanvas* scan_{nullptr};
    LogPanel*   log_{nullptr};
};

} // namespace agv::ui
