#include "agv_ui/widgets/LogPanel.h"
#include "agv_ui/Theme.h"

#include <QVBoxLayout>
#include <QPlainTextEdit>
#include <QDateTime>

namespace agv::ui {

using namespace theme;

LogPanel::LogPanel(QWidget* parent) : QWidget(parent) {
    auto* lay = new QVBoxLayout(this);
    lay->setContentsMargins(0, 0, 0, 0);

    text_ = new QPlainTextEdit;
    text_->setReadOnly(true);
    text_->setMaximumBlockCount(2000);
    text_->setStyleSheet(QString(
        "QPlainTextEdit { background:%1; color:%2; "
        "                 font-family:'DejaVu Sans Mono','Consolas',monospace; "
        "                 font-size:11px; border:1px solid %3; border-radius:8px;"
        "                 padding:6px; }")
        .arg("#f8fafc", kText.name(), kBorderSoft.name()));
    lay->addWidget(text_);
}

void LogPanel::append(const QString& level, const QString& message) {
    QString ts = QDateTime::currentDateTime().toString("HH:mm:ss");
    QString colorHex = "#9aa3b2";
    QString tag = level.toUpper();
    if (level == "info")  colorHex = "#22c55e";
    if (level == "warn")  colorHex = "#f59e0b";
    if (level == "error") colorHex = "#ef4444";

    text_->appendHtml(QString(
        "<span style='color:#94a3b8'>[%1]</span> "
        "<span style='color:%2'><b>%3</b></span> "
        "<span style='color:#1e293b'>%4</span>")
        .arg(ts, colorHex, tag, message.toHtmlEscaped()));
}

} // namespace agv::ui
