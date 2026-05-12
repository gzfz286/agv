#include "agv_ui/widgets/SideNav.h"
#include "agv_ui/Theme.h"

#include <QVBoxLayout>
#include <QPushButton>
#include <QButtonGroup>

namespace agv::ui {

using namespace theme;

SideNav::SideNav(QWidget* parent) : QFrame(parent) {
    setFixedWidth(kSideNavW);
    setStyleSheet(QString("background:%1;").arg(kBg.name()));

    auto* lay = new QVBoxLayout(this);
    lay->setContentsMargins(8, 18, 8, 18);
    lay->setSpacing(6);

    group_ = new QButtonGroup(this);
    group_->setExclusive(true);
    connect(group_, &QButtonGroup::idClicked, this, [this](int id){
        current_ = id;
        emit selected(id);
    });
    setLayout(lay);
}

QPushButton* SideNav::makeBtn(const QString& iconChar, const QString& label) {
    auto* b = new QPushButton(QString("%1\n%2").arg(iconChar, label));
    b->setCheckable(true);
    b->setMinimumHeight(82);
    b->setCursor(Qt::PointingHandCursor);
    QFont f; f.setPointSize(11); f.setWeight(QFont::Medium);
    b->setFont(f);
    b->setFocusPolicy(Qt::NoFocus);
    b->setStyleSheet(QString(
        "QPushButton { background:transparent; color:%1; border:none;"
        "              border-radius:10px; padding:6px; text-align:center; }"
        "QPushButton:hover    { background:%2; color:%3; }"
        "QPushButton:checked  { background:%4; color:white; }"
    ).arg(kTextDim.name(), kBgHover.name(), kText.name(), kAccent.name()));
    return b;
}

void SideNav::addEntry(const QString& iconChar, const QString& label) {
    auto* lay = qobject_cast<QVBoxLayout*>(layout());
    auto* btn = makeBtn(iconChar, label);
    int idx = buttons_.size();
    buttons_.append(btn);
    group_->addButton(btn, idx);

    while (lay->count() > buttons_.size() - 1) {
        auto* item = lay->takeAt(lay->count() - 1);
        delete item;
    }
    lay->addWidget(btn);
    lay->addStretch(1);

    if (idx == 0) { btn->setChecked(true); current_ = 0; }
}

void SideNav::setCurrent(int idx) {
    if (idx < 0 || idx >= buttons_.size()) return;
    buttons_[idx]->setChecked(true);
    current_ = idx;
}

} // namespace agv::ui
