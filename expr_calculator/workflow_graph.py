"""计算流程导图（测试版）：分层有向图布局 + Qt 绘制。

本文件只负责流程图的算法与绘制；数据由画布在外部整理后传入。
"""

from __future__ import annotations

from collections import defaultdict

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsPathItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
)

NODE_WIDTH = 220
NODE_HEIGHT = 58
COLUMN_WIDTH = 320
ROW_HEIGHT = 112
MARGIN = 36


def build_flow_data(items, sources, methods, titles):
    """把画布卡片整理成节点与边。无来源的卡片作为左侧起始卡片。"""
    nodes = []
    edges = []
    known = {item.item_id for item in items}
    for index, item in enumerate(items):
        item_id = item.item_id
        title = titles.get(item_id, "")
        text = str(item.tree)
        if len(text) > 24:
            text = text[:22] + "…"
        incoming = sources.get(item_id, [])
        label = title or text
        if not incoming:
            label = "添加：" + label
        nodes.append({
            "key": item_id,
            "label": label,
            "index": index,
            "method": methods.get(item_id, ""),
        })
        for source in incoming:
            if source in known:
                edges.append({
                    "source": source,
                    "target": item_id,
                    "method": methods.get(item_id, "创建"),
                })
    return nodes, edges


def layered_layout(nodes, edges):
    """分层布局：按依赖深度分列，重心法减少交叉，返回坐标字典。"""
    lookup = {node["key"]: dict(node) for node in nodes}
    if not lookup:
        return {}, []
    incoming = defaultdict(list)
    outgoing = defaultdict(list)
    for edge in edges:
        source = edge.get("source")
        target = edge.get("target")
        if source not in lookup or target not in lookup or source == target:
            continue
        incoming[target].append(source)
        outgoing[source].append(target)

    for node in lookup.values():
        node["layer"] = 0
    for _ in range(len(lookup)):
        changed = False
        for edge in edges:
            source = edge.get("source")
            target = edge.get("target")
            if source not in lookup or target not in lookup:
                continue
            candidate = lookup[source]["layer"] + 1
            if candidate > lookup[target]["layer"]:
                lookup[target]["layer"] = candidate
                changed = True
        if not changed:
            break

    layers = defaultdict(list)
    for node in lookup.values():
        layers[node["layer"]].append(node)
    for layer_nodes in layers.values():
        layer_nodes.sort(key=lambda item: item["index"])

    def assign_y(layer_nodes):
        for position, node in enumerate(layer_nodes):
            node["y"] = position * ROW_HEIGHT + MARGIN

    numbers = sorted(layers)
    for number in numbers:
        assign_y(layers[number])
    for _ in range(5):
        for number in numbers:
            layer_nodes = layers[number]
            for node in layer_nodes:
                parents = incoming[node["key"]]
                values = [lookup[parent]["y"] for parent in parents if parent in lookup]
                node["barycenter"] = sum(values) / len(values) if values else node["y"]
            layer_nodes.sort(key=lambda item: (item["barycenter"], item["index"]))
            assign_y(layer_nodes)
        for number in reversed(numbers):
            layer_nodes = layers[number]
            for node in layer_nodes:
                children = outgoing[node["key"]]
                values = [lookup[child]["y"] for child in children if child in lookup]
                node["barycenter"] = sum(values) / len(values) if values else node["y"]
            layer_nodes.sort(key=lambda item: (item["barycenter"], item["index"]))
            assign_y(layer_nodes)

    positions = {}
    for number in numbers:
        layer_nodes = layers[number]
        offset = MARGIN
        for node in layer_nodes:
            positions[node["key"]] = (
                MARGIN + number * COLUMN_WIDTH,
                node["y"] + offset,
            )
    return positions, edges


class WorkflowView(QGraphicsView):
    """把计算流程画成分层卡片与带标注箭头。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.Antialiasing, True)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setStyleSheet("QGraphicsView {border: 0;}")

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.ControlModifier:
            factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
            self.scale(factor, factor)
            return
        super().wheelEvent(event)

    def update_graph(self, nodes, edges) -> None:
        self._scene.clear()
        positions, valid_edges = layered_layout(nodes, edges)
        if not positions:
            self._scene.setSceneRect(QRectF(0, 0, 200, 60))
            return

        for edge in valid_edges:
            source = positions.get(edge.get("source"))
            target = positions.get(edge.get("target"))
            if source is None or target is None:
                continue
            start_x = source[0] + NODE_WIDTH
            start_y = source[1] + NODE_HEIGHT / 2
            end_x = target[0]
            end_y = target[1] + NODE_HEIGHT / 2
            path = QPainterPath()
            path.moveTo(start_x, start_y)
            middle = (start_x + end_x) / 2
            path.cubicTo(middle, start_y, middle, end_y, end_x, end_y)
            line = QGraphicsPathItem(path)
            line.setPen(QPen(QColor("#8c959f"), 1.5))
            self._scene.addItem(line)

            arrow = self._scene.addEllipse(
                end_x - 4, end_y - 4, 8, 8,
                QPen(QColor("#8c959f")), QColor("#8c959f"))
            arrow.setFlag(QGraphicsEllipseItem.ItemIsMovable, False)
            method = edge.get("method", "")
            if method:
                label = QGraphicsTextItem(method)
                label.setFont(QFont("Microsoft YaHei", 11))
                label.setDefaultTextColor(QColor("#57606a"))
                label.setPos(middle - label.boundingRect().width() / 2,
                             min(start_y, end_y) - 20)
                self._scene.addItem(label)

        for node in nodes:
            position = positions.get(node["key"])
            if position is None:
                continue
            rect = QGraphicsRectItem(
                position[0], position[1], NODE_WIDTH, NODE_HEIGHT)
            rect.setPen(QPen(QColor("#0969da"), 1.2))
            rect.setBrush(QColor("#ffffff"))
            self._scene.addItem(rect)

            text = QGraphicsTextItem(node.get("label", ""))
            text.setFont(QFont("Microsoft YaHei", 12))
            text.setDefaultTextColor(QColor("#1f2328"))
            text.setTextWidth(NODE_WIDTH - 12)
            text.setPos(position[0] + 6, position[1] + 5)
            self._scene.addItem(text)

            if node.get("method"):
                badge = QGraphicsTextItem(node["method"])
                badge.setFont(QFont("Microsoft YaHei", 9))
                badge.setDefaultTextColor(QColor("#8c959f"))
                badge.setPos(position[0] + 6, position[1] + NODE_HEIGHT - 17)
                self._scene.addItem(badge)

        self._scene.setSceneRect(self._scene.itemsBoundingRect().adjusted(
            -MARGIN, -MARGIN, MARGIN, MARGIN))
        self.resetTransform()
        first = nodes[0]["key"] if nodes else None
        if first in positions:
            self.centerOn(QPointF(
                positions[first][0] + NODE_WIDTH / 2,
                positions[first][1] + NODE_HEIGHT / 2))
