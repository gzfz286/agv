#pragma once

#include <QColor>
#include <QFont>
#include <QString>

// Light, flat, touch-first design tokens.
namespace agv::ui::theme {

// ----- Layout -----
inline constexpr int kWindowMinW   = 1024;
inline constexpr int kWindowMinH   = 600;
inline constexpr int kSideNavW     = 110;
inline constexpr int kTopBarH      = 56;
inline constexpr int kEStopBarH    = 84;
inline constexpr int kCardRadius   = 14;
inline constexpr int kCardPad      = 18;
inline constexpr int kCardGap      = 14;
inline constexpr int kTouchMinHit  = 64;
inline constexpr int kButtonHBig   = 84;
inline constexpr int kButtonHMed   = 60;

// ----- Colors (light) -----
inline const QColor kBg          = QColor("#f4f6fa");
inline const QColor kBgSurface   = QColor("#ffffff");
inline const QColor kBgElevated  = QColor("#ffffff");
inline const QColor kBgHover     = QColor("#eef2f7");
inline const QColor kBorder      = QColor("#e4e8ef");
inline const QColor kBorderSoft  = QColor("#eef1f5");

inline const QColor kText        = QColor("#0f172a");
inline const QColor kTextDim     = QColor("#64748b");
inline const QColor kTextMute    = QColor("#94a3b8");

inline const QColor kAccent      = QColor("#2563eb");
inline const QColor kAccentHover = QColor("#1d4ed8");
inline const QColor kSuccess     = QColor("#16a34a");
inline const QColor kWarning     = QColor("#d97706");
inline const QColor kDanger      = QColor("#dc2626");
inline const QColor kInfo        = QColor("#0891b2");

inline const QColor kBatteryOk   = QColor("#16a34a");
inline const QColor kBatteryLow  = QColor("#d97706");
inline const QColor kBatteryCrit = QColor("#dc2626");

inline const QColor kScanPoint   = QColor("#16a34a");
inline const QColor kRobotBody   = QColor("#2563eb");
inline const QColor kPath        = QColor("#d97706");

// ----- Fonts -----
inline QFont fontTitle()      { QFont f; f.setPointSize(20); f.setWeight(QFont::DemiBold); return f; }
inline QFont fontHeadline()   { QFont f; f.setPointSize(16); f.setWeight(QFont::DemiBold); return f; }
inline QFont fontBody()       { QFont f; f.setPointSize(14); return f; }
inline QFont fontCaption()    { QFont f; f.setPointSize(12); return f; }
inline QFont fontStatLabel()  { QFont f; f.setPointSize(12); f.setWeight(QFont::Medium); return f; }
inline QFont fontStatNumber() { QFont f; f.setPointSize(38); f.setWeight(QFont::Bold); return f; }
inline QFont fontButton()     { QFont f; f.setPointSize(15); f.setWeight(QFont::DemiBold); return f; }

// QSS helpers
inline QString qssCard() {
    return QString(
        "background-color:%1; border:none; border-radius:%2px;"
    ).arg(kBgSurface.name()).arg(kCardRadius);
}

inline QString qssCardElevated() { return qssCard(); }

} // namespace agv::ui::theme
