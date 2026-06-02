#pragma once

#include <QWidget>

class QListWidget;

namespace agv::ui {
class RosBridge;

class HistoryPage : public QWidget {
    Q_OBJECT
public:
    explicit HistoryPage(RosBridge* bridge, QWidget* parent = nullptr);

public slots:
    void reload();

signals:
    void backRequested();

private:
    RosBridge* bridge_;
    QListWidget* list_{nullptr};
};

} // namespace agv::ui
