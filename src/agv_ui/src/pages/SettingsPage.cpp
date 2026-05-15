#include "agv_ui/pages/SettingsPage.h"
#include "agv_ui/widgets/TouchButton.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/Theme.h"
#include "agv_ui/RosBridge.h"

#include <QGridLayout>
#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QFrame>
#include <QFile>
#include <QApplication>
#include <QHostInfo>
#include <QNetworkInterface>

namespace agv::ui {

using namespace theme;

namespace {
QString readVersion() {
    QFile f("/opt/agv/VERSION");
    if (!f.open(QFile::ReadOnly)) {
        QFile f2("VERSION");
        if (!f2.open(QFile::ReadOnly)) return "P1.0";
        return QString::fromUtf8(f2.readAll().left(64));
    }
    return QString::fromUtf8(f.readAll().left(64));
}
QString primaryIp() {
    for (const auto& a : QNetworkInterface::allAddresses())
        if (a.protocol() == QAbstractSocket::IPv4Protocol && !a.isLoopback())
            return a.toString();
    return "无";
}
QFrame* makeRowCard(const QString& key, const QString& val) {
    auto* card = new QFrame;
    card->setStyleSheet(QString("background:%1; border-radius:10px;")
        .arg(QColor("#f1f5f9").name()));
    auto* lay = new QHBoxLayout(card);
    lay->setContentsMargins(14, 12, 14, 12);
    auto* k = new QLabel(key); k->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    auto* v = new QLabel(val); v->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));
    v->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
    lay->addWidget(k);
    lay->addWidget(v, 1);
    return card;
}
} // namespace

SettingsPage::SettingsPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {

    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(20, 20, 20, 20);
    root->setSpacing(kCardGap);

    auto* infoCard = new QFrame;
    infoCard->setStyleSheet(qssCard());
    auto* infoLay = new QVBoxLayout(infoCard);
    infoLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    infoLay->setSpacing(10);

    auto* hd = new QLabel("系统信息");
    hd->setFont(fontHeadline());
    infoLay->addWidget(hd);

    infoLay->addWidget(makeRowCard("软件版本", readVersion().split('\n').first()));
    infoLay->addWidget(makeRowCard("主机名",   QHostInfo::localHostName()));
    infoLay->addWidget(makeRowCard("IP 地址",  primaryIp()));
    infoLay->addWidget(makeRowCard("ROS 命名空间", "/"));

    root->addWidget(infoCard);

    auto* speedCard = new QFrame;
    speedCard->setStyleSheet(qssCard());
    auto* speedLay = new QVBoxLayout(speedCard);
    speedLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    speedLay->setSpacing(10);

    auto* speedHd = new QLabel("导航速度");
    speedHd->setFont(fontHeadline());
    speedLay->addWidget(speedHd);

    auto* speedRow = new QHBoxLayout;
    speedRow->setSpacing(10);
    auto* btnSlow = new TouchButton("低速", TouchButton::Ghost);
    auto* btnStandard = new TouchButton("标准", TouchButton::Primary);
    auto* btnFast = new TouchButton("快速", TouchButton::Ghost);
    btnSlow->setMinimumHeight(kButtonHBig);
    btnStandard->setMinimumHeight(kButtonHBig);
    btnFast->setMinimumHeight(kButtonHBig);
    speedRow->addWidget(btnSlow, 1);
    speedRow->addWidget(btnStandard, 1);
    speedRow->addWidget(btnFast, 1);
    speedLay->addLayout(speedRow);
    speedLay->addWidget(makeRowCard("当前默认", "标准: 0.38 m/s, 柔和启动"));

    root->addWidget(speedCard);

    auto* sysCard = new QFrame;
    sysCard->setStyleSheet(qssCard());
    auto* sysLay = new QVBoxLayout(sysCard);
    sysLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    sysLay->setSpacing(10);

    auto* hd2 = new QLabel("系统操作");
    hd2->setFont(fontHeadline());
    sysLay->addWidget(hd2);

    auto* row = new QHBoxLayout;
    row->setSpacing(10);
    auto* btnRestart = new TouchButton("重启 UI", TouchButton::Ghost);
    auto* btnExit    = new TouchButton("退出程序", TouchButton::Danger);
    btnRestart->setMinimumHeight(kButtonHBig);
    btnExit->setMinimumHeight(kButtonHBig);
    row->addWidget(btnRestart, 1);
    row->addWidget(btnExit, 1);
    sysLay->addLayout(row);

    root->addWidget(sysCard);
    root->addStretch(1);

    connect(btnRestart, &TouchButton::clicked, this, [this](){
        if (ConfirmDialog::ask(this, "重启", "确认重启 UI 程序?")) {
            qApp->exit(42); // systemd / launcher 重启
        }
    });
    connect(btnExit, &TouchButton::clicked, this, [this](){
        if (ConfirmDialog::ask(this, "退出", "确认退出程序?")) {
            qApp->quit();
        }
    });
    connect(btnSlow, &TouchButton::clicked, this, [this](){
        if (bridge_) bridge_->requestNavigationSpeedProfile("slow");
    });
    connect(btnStandard, &TouchButton::clicked, this, [this](){
        if (bridge_) bridge_->requestNavigationSpeedProfile("standard");
    });
    connect(btnFast, &TouchButton::clicked, this, [this](){
        if (bridge_) bridge_->requestNavigationSpeedProfile("fast");
    });
}

} // namespace agv::ui
