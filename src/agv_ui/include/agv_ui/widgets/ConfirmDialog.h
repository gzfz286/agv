#pragma once

#include <QDialog>

namespace agv::ui {

class ConfirmDialog : public QDialog {
    Q_OBJECT
public:
    static bool ask(QWidget* parent, const QString& title, const QString& message,
                    const QString& okText = "确定", const QString& cancelText = "取消");

private:
    ConfirmDialog(QWidget* parent, const QString& title, const QString& message,
                  const QString& okText, const QString& cancelText);
};

} // namespace agv::ui
