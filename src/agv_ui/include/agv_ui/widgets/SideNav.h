#pragma once

#include <QFrame>
#include <QList>

class QButtonGroup;
class QPushButton;

namespace agv::ui {

class SideNav : public QFrame {
    Q_OBJECT
public:
    explicit SideNav(QWidget* parent = nullptr);

    void addEntry(const QString& iconChar, const QString& label);
    void setCurrent(int idx);
    int  current() const { return current_; }

signals:
    void selected(int idx);

private:
    QPushButton* makeBtn(const QString& iconChar, const QString& label);

    QButtonGroup*       group_{nullptr};
    QList<QPushButton*> buttons_;
    int                 current_{0};
};

} // namespace agv::ui
