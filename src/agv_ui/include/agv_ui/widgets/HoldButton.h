#pragma once

#include <QPushButton>

namespace agv::ui {

// Touch-friendly hold-to-act button: emits pressed() when finger touches,
// released() when lifted. Visually shows pressed state. Used for jog
// direction control and any other "act while held" interactions.
class HoldButton : public QPushButton {
    Q_OBJECT
public:
    enum Variant { Primary, Success, Warning, Danger, Neutral };

    explicit HoldButton(const QString& text, Variant v = Primary, QWidget* parent = nullptr);
    void setVariant(Variant v);
    void setBigIcon(const QString& iconChar);   // unicode glyph centered above text

protected:
    bool event(QEvent* event) override;
    void mousePressEvent(QMouseEvent*) override;
    void mouseReleaseEvent(QMouseEvent*) override;
    void leaveEvent(QEvent*) override;

private:
    void applyStyle();
    void beginHold();
    void endHold();
    Variant var_{Primary};
    bool    pressed_{false};
};

} // namespace agv::ui
