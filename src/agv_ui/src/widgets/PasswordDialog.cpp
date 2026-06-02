#include "agv_ui/widgets/PasswordDialog.h"

#include "agv_ui/Theme.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QGridLayout>
#include <QLabel>
#include <QLineEdit>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

namespace {
constexpr const char* kSettingsPassword = "88888888";
}

PasswordDialog::PasswordDialog(QWidget* parent) : QDialog(parent) {
    setModal(true);
    setWindowFlag(Qt::FramelessWindowHint);
    setMinimumSize(420, 500);
    setStyleSheet(QString("QDialog { background:%1; }").arg(kBgElevated.name()));

    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(28, 24, 28, 24);
    root->setSpacing(16);

    auto* title = new QLabel(QString::fromUtf8("设置密码"));
    title->setFont(fontHeadline());
    title->setStyleSheet(QString("color:%1;").arg(kText.name()));
    root->addWidget(title);

    input_ = new QLineEdit;
    input_->setEchoMode(QLineEdit::Password);
    input_->setAlignment(Qt::AlignCenter);
    input_->setMaxLength(8);
    input_->setMinimumHeight(58);
    input_->setStyleSheet(QString(
        "QLineEdit { background:#f8fafc; border:1px solid %1; border-radius:8px;"
        " color:%2; font-size:28px; letter-spacing:4px; }")
        .arg(kBorder.name(), kText.name()));
    root->addWidget(input_);

    auto* grid = new QGridLayout;
    grid->setSpacing(10);
    for (int i = 1; i <= 9; ++i) {
        auto* btn = new TouchButton(QString::number(i), TouchButton::Ghost);
        btn->setMinimumHeight(64);
        grid->addWidget(btn, (i - 1) / 3, (i - 1) % 3);
        connect(btn, &TouchButton::clicked, this, [this, i]() {
            input_->insert(QString::number(i));
        });
    }
    auto* clear = new TouchButton(QString::fromUtf8("清除"), TouchButton::Ghost);
    auto* zero = new TouchButton("0", TouchButton::Ghost);
    auto* ok = new TouchButton(QString::fromUtf8("确定"), TouchButton::Primary);
    clear->setMinimumHeight(64);
    zero->setMinimumHeight(64);
    ok->setMinimumHeight(64);
    grid->addWidget(clear, 3, 0);
    grid->addWidget(zero, 3, 1);
    grid->addWidget(ok, 3, 2);
    root->addLayout(grid, 1);

    auto* cancel = new TouchButton(QString::fromUtf8("取消"), TouchButton::Ghost);
    cancel->setMinimumHeight(58);
    root->addWidget(cancel);

    connect(clear, &TouchButton::clicked, input_, &QLineEdit::clear);
    connect(zero, &TouchButton::clicked, this, [this]() { input_->insert("0"); });
    connect(ok, &TouchButton::clicked, this, [this]() {
        if (input_->text() == QString::fromUtf8(kSettingsPassword)) {
            accept();
        } else {
            input_->clear();
            input_->setPlaceholderText(QString::fromUtf8("密码错误"));
        }
    });
    connect(cancel, &TouchButton::clicked, this, &QDialog::reject);
}

bool PasswordDialog::verify(QWidget* parent) {
    PasswordDialog dialog(parent);
    return dialog.exec() == QDialog::Accepted;
}

} // namespace agv::ui
