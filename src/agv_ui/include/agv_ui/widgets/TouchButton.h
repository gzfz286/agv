#pragma once

#include <QPushButton>

namespace agv::ui {

// Touch-friendly button. Bigger min size, ripple-style press feedback.
class TouchButton : public QPushButton {
    Q_OBJECT
public:
    enum Variant { Primary, Success, Warning, Danger, Ghost };

    TouchButton(const QString& text, Variant v = Primary, QWidget* parent = nullptr);

    void setIconText(const QString& iconChar); // simple unicode glyph
    void setVariant(Variant v);

protected:
    void mousePressEvent(QMouseEvent*) override;
    void mouseReleaseEvent(QMouseEvent*) override;

private:
    void applyStyle();
    Variant var_{Primary};
    QString icon_;
};

} // namespace agv::ui
