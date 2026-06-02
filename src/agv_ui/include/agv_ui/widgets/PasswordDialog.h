#pragma once

#include <QDialog>

class QLineEdit;

namespace agv::ui {

class PasswordDialog : public QDialog {
    Q_OBJECT
public:
    static bool verify(QWidget* parent);

private:
    explicit PasswordDialog(QWidget* parent = nullptr);

    QLineEdit* input_{nullptr};
};

} // namespace agv::ui
