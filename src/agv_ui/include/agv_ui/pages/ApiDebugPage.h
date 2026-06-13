#pragma once

#include <QByteArray>
#include <QString>
#include <QVector>
#include <QWidget>

class QComboBox;
class QLabel;
class QLineEdit;
class QNetworkAccessManager;
class QNetworkReply;
class QPlainTextEdit;

namespace agv::ui {
class TouchButton;

class ApiDebugPage : public QWidget {
    Q_OBJECT
public:
    explicit ApiDebugPage(QWidget* parent = nullptr);

private:
    struct Preset {
        QString name;
        QString method;
        QString path;
        QString body;
    };

    void buildUi();
    void addPreset(const QString& method, const QString& path, const QString& name, const QString& body = QString());
    void onPresetChanged(int index);
    void sendSelectedRequest();
    void onReplyFinished(QNetworkReply* reply);
    bool requiresConfirmation(const QString& method, const QString& path) const;
    QString currentUrl() const;
    QString prettyJson(const QByteArray& data) const;
    void setBusy(bool busy);

    QNetworkAccessManager* network_{nullptr};
    QLineEdit* base_url_edit_{nullptr};
    QLineEdit* token_edit_{nullptr};
    QComboBox* preset_combo_{nullptr};
    QLineEdit* method_edit_{nullptr};
    QLineEdit* path_edit_{nullptr};
    QPlainTextEdit* request_view_{nullptr};
    QPlainTextEdit* response_view_{nullptr};
    QLabel* status_label_{nullptr};
    TouchButton* send_btn_{nullptr};
    QVector<Preset> presets_;
};

} // namespace agv::ui
