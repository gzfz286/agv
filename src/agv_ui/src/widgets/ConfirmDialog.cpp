#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/widgets/TouchButton.h"
#include "agv_ui/Theme.h"

#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QLabel>

namespace agv::ui {

using namespace theme;

ConfirmDialog::ConfirmDialog(QWidget* parent, const QString& title,
                             const QString& message, const QString& okText,
                             const QString& cancelText)
    : QDialog(parent) {
    setModal(true);
    setStyleSheet(QString("QDialog { background:%1; }").arg(kBgElevated.name()));
    setMinimumSize(440, 220);
    setWindowFlag(Qt::FramelessWindowHint);

    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(28, 24, 28, 24);
    root->setSpacing(16);

    auto* lblTitle = new QLabel(title);
    lblTitle->setFont(fontHeadline());
    lblTitle->setStyleSheet(QString("color:%1;").arg(kText.name()));
    root->addWidget(lblTitle);

    auto* lblMsg = new QLabel(message);
    lblMsg->setWordWrap(true);
    lblMsg->setFont(fontBody());
    lblMsg->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    root->addWidget(lblMsg, 1);

    auto* btns = new QHBoxLayout;
    btns->setSpacing(12);
    btns->addStretch(1);
    auto* bCancel = new TouchButton(cancelText, TouchButton::Ghost);
    auto* bOk     = new TouchButton(okText,     TouchButton::Primary);
    bCancel->setMinimumWidth(120);
    bOk->setMinimumWidth(120);
    btns->addWidget(bCancel);
    btns->addWidget(bOk);
    root->addLayout(btns);

    connect(bCancel, &TouchButton::clicked, this, &QDialog::reject);
    connect(bOk,     &TouchButton::clicked, this, &QDialog::accept);
}

bool ConfirmDialog::ask(QWidget* parent, const QString& title,
                        const QString& message, const QString& okText,
                        const QString& cancelText) {
    ConfirmDialog d(parent, title, message, okText, cancelText);
    return d.exec() == QDialog::Accepted;
}

} // namespace agv::ui
