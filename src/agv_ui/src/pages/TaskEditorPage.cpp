#include "agv_ui/pages/TaskEditorPage.h"

#include "agv_ui/AppState.h"
#include "agv_ui/Theme.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QComboBox>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QListWidget>
#include <QSpinBox>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

namespace {
QFrame* makeEditorCard(const QString& title, const QString& hint, QVBoxLayout** body) {
    auto* card = new QFrame;
    card->setStyleSheet(QString(
        "QFrame { background:%1; border:1px solid %2; border-radius:8px; }"
        "QLabel { background:transparent; }")
        .arg(kBgSurface.name(), kBorder.name()));
    auto* lay = new QVBoxLayout(card);
    lay->setContentsMargins(16, 14, 16, 16);
    lay->setSpacing(10);

    auto* titleLabel = new QLabel(title);
    titleLabel->setFont(fontHeadline());
    titleLabel->setStyleSheet(QString("color:%1; font-weight:700;").arg(kText.name()));
    lay->addWidget(titleLabel);

    auto* hintLabel = new QLabel(hint);
    hintLabel->setWordWrap(true);
    hintLabel->setFont(fontCaption());
    hintLabel->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    lay->addWidget(hintLabel);

    *body = lay;
    return card;
}

QLabel* makeEmptyLabel(const QString& text) {
    auto* label = new QLabel(text);
    label->setAlignment(Qt::AlignCenter);
    label->setWordWrap(true);
    label->setFont(fontBody());
    label->setStyleSheet(QString(
        "background:#f8fafc; color:%1; border:1px dashed %2; border-radius:8px; padding:18px;")
        .arg(kTextMute.name(), kBorder.name()));
    return label;
}

bool isDoorAction(const QString& type) {
    return type == "open_door" || type == "close_door";
}

bool isPusherAction(const QString& type) {
    return type == "push_out" || type == "retract" ||
           type == "aux_push" || type == "aux_in";
}

int actionBayId(const NavActionConfig& action) {
    if (isDoorAction(action.type)) return action.params.value("door_id", 1).toInt();
    if (isPusherAction(action.type)) return action.params.value("pusher_id", 1).toInt();
    return 0;
}

QString actionDisplayName(const QString& type) {
    if (type == "rotate") return QString::fromUtf8("旋转");
    if (type == "move_relative") return QString::fromUtf8("平移");
    if (type == "open_door") return QString::fromUtf8("开门");
    if (type == "close_door") return QString::fromUtf8("关门");
    if (type == "push_out") return QString::fromUtf8("主推杆推进");
    if (type == "retract") return QString::fromUtf8("主推杆回退");
    if (type == "aux_push") return QString::fromUtf8("副推杆推进");
    if (type == "aux_in") return QString::fromUtf8("副推杆回退");
    if (type == "delay") return QString::fromUtf8("延时");
    if (type == "wait_confirm") return QString::fromUtf8("等待确认");
    return type;
}

QString actionListText(const NavActionConfig& action) {
    const int bay = actionBayId(action);
    const QString display = actionDisplayName(action.type);
    const QString suffix = (!action.name.isEmpty() &&
                            action.name != action.type &&
                            action.name != display)
        ? QString::fromUtf8("  %1").arg(action.name)
        : QString();
    if (bay >= 1 && bay <= 4) {
        return QString::fromUtf8("仓%1  %2%3").arg(bay).arg(display, suffix);
    }
    return QString("%1%2").arg(display, suffix);
}
} // namespace

TaskEditorPage::TaskEditorPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QHBoxLayout(this);
    root->setContentsMargins(0, 0, 0, 0);
    root->setSpacing(16);

    points_ = new QListWidget;
    route_points_ = new QListWidget;
    actions_ = new QListWidget;
    for (auto* list : {points_, route_points_, actions_}) {
        list->setStyleSheet(QString(
            "QListWidget { background:#f8fafc; border:1px solid %1; border-radius:8px; }"
            "QListWidget::item { padding:14px; color:%2; font-size:16px; border-bottom:1px solid %3; }"
            "QListWidget::item:selected { background:%4; color:white; }")
            .arg(kBorder.name(), kText.name(), kBorderSoft.name(), kAccent.name()));
    }

    QVBoxLayout* pointCardLay = nullptr;
    auto* pointCard = makeEditorCard(
        QString::fromUtf8("导航点列表"),
        QString::fromUtf8("选择一个导航点后，在右侧编辑到位动作。起点也可以作为导航点。"),
        &pointCardLay);
    point_empty_ = makeEmptyLabel(QString::fromUtf8("当前地图暂无导航点"));
    pointCardLay->addWidget(points_, 1);
    pointCardLay->addWidget(point_empty_, 1);
    root->addWidget(pointCard, 1);

    QVBoxLayout* routeCardLay = nullptr;
    auto* routeCard = makeEditorCard(
        QString::fromUtf8("巡航路线"),
        QString::fromUtf8("把左侧导航点加入这里，调整顺序后保存为巡航路线。"),
        &routeCardLay);
    route_empty_ = makeEmptyLabel(QString::fromUtf8("巡航路线为空，请先选择导航点并加入巡航"));
    routeCardLay->addWidget(route_points_, 1);
    routeCardLay->addWidget(route_empty_, 1);
    auto* routeRow = new QHBoxLayout;
    auto* addRoutePoint = new TouchButton(QString::fromUtf8("加入巡航"), TouchButton::Primary);
    auto* removeRoutePoint = new TouchButton(QString::fromUtf8("移出"), TouchButton::Warning);
    auto* routeUp = new TouchButton(QString::fromUtf8("上移"), TouchButton::Ghost);
    auto* routeDown = new TouchButton(QString::fromUtf8("下移"), TouchButton::Ghost);
    for (auto* btn : {addRoutePoint, removeRoutePoint, routeUp, routeDown}) btn->setMinimumHeight(48);
    routeRow->addWidget(addRoutePoint);
    routeRow->addWidget(removeRoutePoint);
    routeRow->addWidget(routeUp);
    routeRow->addWidget(routeDown);
    routeCardLay->addLayout(routeRow);
    root->addWidget(routeCard, 1);

    QVBoxLayout* actionCardLay = nullptr;
    auto* actionCard = makeEditorCard(
        QString::fromUtf8("到位动作"),
        QString::fromUtf8("编辑当前导航点到达后依次执行的动作，可添加、删除和排序。"),
        &actionCardLay);
    action_title_ = new QLabel(QString::fromUtf8("请选择左侧导航点"));
    action_title_->setFont(fontHeadline());
    action_title_->setStyleSheet(QString("color:%1; background:transparent;").arg(kAccent.name()));
    actionCardLay->addWidget(action_title_);
    action_empty_ = makeEmptyLabel(QString::fromUtf8("请选择左侧导航点，或为当前点添加到位动作"));
    actionCardLay->addWidget(actions_, 1);
    actionCardLay->addWidget(action_empty_, 1);

    action_type_ = new QComboBox;
    auto addActionType = [this](const QString& label, const char* value) {
        action_type_->addItem(label, QString::fromUtf8(value));
    };
    addActionType(QString::fromUtf8("旋转"), "rotate");
    addActionType(QString::fromUtf8("平移"), "move_relative");
    addActionType(QString::fromUtf8("开门"), "open_door");
    addActionType(QString::fromUtf8("关门"), "close_door");
    addActionType(QString::fromUtf8("主推杆推进"), "push_out");
    addActionType(QString::fromUtf8("主推杆回退"), "retract");
    addActionType(QString::fromUtf8("副推杆推进"), "aux_push");
    addActionType(QString::fromUtf8("副推杆回退"), "aux_in");
    addActionType(QString::fromUtf8("延时"), "delay");
    addActionType(QString::fromUtf8("等待确认"), "wait_confirm");
    action_type_->setMinimumHeight(48);
    action_bay_id_ = new QSpinBox;
    action_bay_id_->setRange(1, 4);
    action_bay_id_->setValue(1);
    action_bay_id_->setMinimumHeight(48);

    auto* actionParamRow = new QHBoxLayout;
    auto* bayLabel = new QLabel(QString::fromUtf8("仓号"));
    bayLabel->setStyleSheet(QString("color:%1; background:transparent;").arg(kText.name()));
    actionParamRow->addWidget(action_type_, 2);
    actionParamRow->addWidget(bayLabel);
    actionParamRow->addWidget(action_bay_id_, 1);
    actionCardLay->addLayout(actionParamRow);

    auto* row = new QHBoxLayout;
    auto* add = new TouchButton(QString::fromUtf8("添加"), TouchButton::Primary);
    auto* del = new TouchButton(QString::fromUtf8("删除"), TouchButton::Warning);
    auto* up = new TouchButton(QString::fromUtf8("上移"), TouchButton::Ghost);
    auto* down = new TouchButton(QString::fromUtf8("下移"), TouchButton::Ghost);
    auto* saveBtn = new TouchButton(QString::fromUtf8("保存"), TouchButton::Success);
    for (auto* btn : {add, del, up, down, saveBtn}) btn->setMinimumHeight(54);
    row->addWidget(add);
    row->addWidget(del);
    row->addWidget(up);
    row->addWidget(down);
    row->addWidget(saveBtn);
    actionCardLay->addLayout(row);
    root->addWidget(actionCard, 2);

    connect(points_, &QListWidget::currentRowChanged, this, &TaskEditorPage::selectPoint);
    connect(add, &TouchButton::clicked, this, &TaskEditorPage::addAction);
    connect(del, &TouchButton::clicked, this, &TaskEditorPage::removeAction);
    connect(up, &TouchButton::clicked, this, &TaskEditorPage::moveActionUp);
    connect(down, &TouchButton::clicked, this, &TaskEditorPage::moveActionDown);
    connect(addRoutePoint, &TouchButton::clicked, this, &TaskEditorPage::addPointToRoute);
    connect(removeRoutePoint, &TouchButton::clicked, this, &TaskEditorPage::removePointFromRoute);
    connect(routeUp, &TouchButton::clicked, this, &TaskEditorPage::moveRoutePointUp);
    connect(routeDown, &TouchButton::clicked, this, &TaskEditorPage::moveRoutePointDown);
    connect(saveBtn, &TouchButton::clicked, this, &TaskEditorPage::save);
    connect(&AppState::instance(), &AppState::navigationMapChanged,
            this, &TaskEditorPage::reloadFromState);

    reloadFromState();
}

void TaskEditorPage::reloadFromState() {
    if (auto data = AppState::instance().currentNavigationData()) data_ = *data;
    if (auto entry = AppState::instance().currentMapEntry()) {
        nav_yaml_path_ = entry->nav_yaml_path.isEmpty()
            ? entry->base_path + ".nav.yaml"
            : entry->nav_yaml_path;
    }
    rebuildPoints();
}

void TaskEditorPage::rebuildPoints() {
    points_->clear();
    for (const auto& point : data_.nav_points) points_->addItem(point.name);
    const bool has_points = points_->count() > 0;
    points_->setVisible(has_points);
    if (point_empty_) point_empty_->setVisible(!has_points);
    if (has_points) {
        points_->setCurrentRow(0);
    } else {
        actions_->clear();
        if (action_title_) action_title_->setText(QString::fromUtf8("请选择左侧导航点"));
        if (action_empty_) action_empty_->setVisible(true);
        if (actions_) actions_->setVisible(false);
    }
    rebuildRoute();
}

void TaskEditorPage::selectPoint(int) {
    rebuildActions();
}

void TaskEditorPage::rebuildActions() {
    actions_->clear();
    const int row = points_->currentRow();
    if (row < 0 || row >= data_.nav_points.size()) {
        if (action_title_) action_title_->setText(QString::fromUtf8("请选择左侧导航点"));
        if (action_empty_) action_empty_->setVisible(true);
        actions_->setVisible(false);
        return;
    }
    if (action_title_) {
        action_title_->setText(QString::fromUtf8("到位动作：%1").arg(data_.nav_points[row].name));
    }
    const auto& list = data_.nav_points[row].arrival_actions;
    for (const auto& action : list) {
        actions_->addItem(actionListText(action));
    }
    const bool has_actions = actions_->count() > 0;
    actions_->setVisible(has_actions);
    if (action_empty_) action_empty_->setVisible(!has_actions);
}

CruiseRoute& TaskEditorPage::editableRoute() {
    if (data_.cruise_routes.isEmpty()) {
        CruiseRoute route;
        route.id = "route_default";
        route.name = QString::fromUtf8("默认巡航");
        route.loops = 0;
        data_.cruise_routes.push_back(route);
    }
    return data_.cruise_routes.front();
}

int TaskEditorPage::selectedBayId() const {
    return action_bay_id_ ? action_bay_id_->value() : 1;
}

void TaskEditorPage::rebuildRoute() {
    if (!route_points_) return;
    route_points_->clear();
    const auto& route = editableRoute();
    for (const auto& point_id : route.point_ids) {
        const NavPoint* point = findNavPoint(data_, point_id);
        route_points_->addItem(point ? point->name : point_id);
    }
    const bool has_route_points = route_points_->count() > 0;
    route_points_->setVisible(has_route_points);
    if (route_empty_) route_empty_->setVisible(!has_route_points);
}

NavActionConfig TaskEditorPage::makeAction(const QString& type) const {
    NavActionConfig action;
    action.type = type;
    action.name = actionDisplayName(type);
    action.timeout_ms = 30000;
    action.critical = false;
    if (type == "rotate") {
        action.params["yaw_rad"] = 0.0;
    } else if (type == "move_relative") {
        action.params["distance_m"] = 0.10;
        action.params["speed_mps"] = 0.05;
    } else if (isDoorAction(type)) {
        action.params["door_id"] = selectedBayId();
    } else if (isPusherAction(type)) {
        action.params["pusher_id"] = selectedBayId();
    } else if (type == "delay") {
        action.params["duration_ms"] = 1000;
    } else if (type == "wait_confirm") {
        action.timeout_ms = 0;
        action.name = QString::fromUtf8("等待人工确认");
    }
    return action;
}

void TaskEditorPage::addAction() {
    const int row = points_->currentRow();
    if (row < 0 || row >= data_.nav_points.size()) return;
    data_.nav_points[row].arrival_actions.push_back(
        makeAction(action_type_->currentData().toString()));
    rebuildActions();
}

void TaskEditorPage::removeAction() {
    const int p = points_->currentRow();
    const int a = actions_->currentRow();
    if (p < 0 || p >= data_.nav_points.size()) return;
    auto& list = data_.nav_points[p].arrival_actions;
    if (a < 0 || a >= list.size()) return;
    list.removeAt(a);
    rebuildActions();
}

void TaskEditorPage::moveActionUp() {
    const int p = points_->currentRow();
    const int a = actions_->currentRow();
    if (p < 0 || p >= data_.nav_points.size() || a <= 0) return;
    auto& list = data_.nav_points[p].arrival_actions;
    list.move(a, a - 1);
    rebuildActions();
    actions_->setCurrentRow(a - 1);
}

void TaskEditorPage::moveActionDown() {
    const int p = points_->currentRow();
    const int a = actions_->currentRow();
    if (p < 0 || p >= data_.nav_points.size()) return;
    auto& list = data_.nav_points[p].arrival_actions;
    if (a < 0 || a >= list.size() - 1) return;
    list.move(a, a + 1);
    rebuildActions();
    actions_->setCurrentRow(a + 1);
}

void TaskEditorPage::addPointToRoute() {
    const int p = points_->currentRow();
    if (p < 0 || p >= data_.nav_points.size()) return;
    editableRoute().point_ids.push_back(data_.nav_points[p].id);
    rebuildRoute();
}

void TaskEditorPage::removePointFromRoute() {
    const int row = route_points_->currentRow();
    auto& route = editableRoute();
    if (row < 0 || row >= route.point_ids.size()) return;
    route.point_ids.removeAt(row);
    rebuildRoute();
}

void TaskEditorPage::moveRoutePointUp() {
    const int row = route_points_->currentRow();
    auto& route = editableRoute();
    if (row <= 0 || row >= route.point_ids.size()) return;
    route.point_ids.move(row, row - 1);
    rebuildRoute();
    route_points_->setCurrentRow(row - 1);
}

void TaskEditorPage::moveRoutePointDown() {
    const int row = route_points_->currentRow();
    auto& route = editableRoute();
    if (row < 0 || row >= route.point_ids.size() - 1) return;
    route.point_ids.move(row, row + 1);
    rebuildRoute();
    route_points_->setCurrentRow(row + 1);
}

void TaskEditorPage::save() {
    if (nav_yaml_path_.isEmpty()) return;
    QString error;
    saveNavigationData(nav_yaml_path_, data_, &error);
}

} // namespace agv::ui
