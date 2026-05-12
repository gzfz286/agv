#pragma once

#include <QWidget>
class QPlainTextEdit;

namespace agv::ui {

class LogPanel : public QWidget {
    Q_OBJECT
public:
    explicit LogPanel(QWidget* parent = nullptr);

public slots:
    void append(const QString& level, const QString& message);

private:
    QPlainTextEdit* text_{nullptr};
};

} // namespace agv::ui
