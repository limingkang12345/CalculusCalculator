# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'shouyemFgyfg.ui'
##
## Created by: Qt User Interface Compiler version 6.11.2
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QGridLayout, QLabel, QSizePolicy,
    QWidget)

class Ui_shouye(object):
    def setupUi(self, shouye):
        if not shouye.objectName():
            shouye.setObjectName(u"shouye")
        shouye.setWindowModality(Qt.WindowModality.NonModal)
        shouye.resize(1440, 855)
        self.gridLayout_2 = QGridLayout(shouye)
        self.gridLayout_2.setObjectName(u"gridLayout_2")
        self.gridLayout_2.setContentsMargins(0, 0, 0, 0)
        self.gridLayout = QGridLayout()
        self.gridLayout.setObjectName(u"gridLayout")
        self.shouye_welcome = QLabel(shouye)
        self.shouye_welcome.setObjectName(u"shouye_welcome")
        self.shouye_welcome.setStyleSheet(u"background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:1, stop:0 rgba(0, 120, 240, 255), stop:1 rgba(255, 255, 255, 255));")
        self.shouye_welcome.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.shouye_welcome.setWordWrap(True)

        self.gridLayout.addWidget(self.shouye_welcome, 0, 0, 1, 1)


        self.gridLayout_2.addLayout(self.gridLayout, 0, 0, 1, 1)


        self.retranslateUi(shouye)

        QMetaObject.connectSlotsByName(shouye)
    # setupUi

    def retranslateUi(self, shouye):
        shouye.setWindowTitle(QCoreApplication.translate("shouye", u"Form", None))
        self.shouye_welcome.setText(QCoreApplication.translate("shouye", u"<html><head/><body><table border=\"0\" style=\" margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"0\"><tr><td><p align=\"center\"><span style=\" font-family:'Times New Roman','Times','serif'; font-size:64pt; font-weight:700; color:#16233a;\">CalculusCalculator</span></p><p align=\"center\"><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:12pt; color:#1f6feb;\">\u5fae\u79ef\u5206 \u00b7 \u65b9\u7a0b\u4e0e\u4e0d\u7b49\u5f0f \u00b7 \u89e3\u6790\u51e0\u4f55 \u00b7 \u51e0\u4f55\u7ed8\u56fe \u00b7 \u79ef\u6728\u7f16\u7a0b</span></p><p align=\"center\"><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:9pt; color:#5a6b85;\">\u57fa\u4e8ePython+Sympy+PySide6</span></p></td></tr></table><table border=\"0\" style=\" margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"40\"><tr><td><table border=\"0\" style=\" margin-top:0px; marg"
                        "in-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"16\" cellpadding=\"0\"><tr><td width=\"33%\" style=\" vertical-align:top;\"><table border=\"1\" style=\" border-color:#cfdcf0; border-style:solid; margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"0\" bgcolor=\"#ffffff\"><tr><td bgcolor=\"#1f6feb\" style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:2pt; background-color:#1f6feb;\"/></p></td></tr><tr><td style=\" vertical-align:top;\"><table border=\"0\" style=\" margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"16\"><tr><td style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-weight:700; color:#16233a;\">\u529f\u80fd\u96c6\u6210</span></p><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:9pt; col"
                        "or:#5a6b85;\">\u6c42\u5bfc \u00b7 \u79ef\u5206 \u00b7 \u51fd\u6570\u6027\u8d28 \u00b7 \u65b9\u7a0b\u4e0e\u4e0d\u7b49\u5f0f<br/>\u5411\u91cf \u00b7 \u89e3\u4e09\u89d2\u5f62 \u00b7 \u51fd\u6570\u7ed8\u56fe</span></p></td></tr></table></td></tr></table></td><td width=\"33%\" style=\" vertical-align:top;\"><table border=\"1\" style=\" border-color:#cfdcf0; border-style:solid; margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"0\" bgcolor=\"#ffffff\"><tr><td bgcolor=\"#1f6feb\" style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:2pt; background-color:#1f6feb;\"/></p></td></tr><tr><td style=\" vertical-align:top;\"><table border=\"0\" style=\" margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"16\"><tr><td style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-weight:7"
                        "00; color:#16233a;\">\u89e3\u51e0\u8ba1\u7b97\u5668</span></p><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:9pt; color:#5a6b85;\">\u8868\u8fbe\u5f0f\u753b\u5e03\u4e0e\u5706\u9525\u66f2\u7ebf\u5185\u6838<br/>\u8282\u70b9\u53d8\u5f62 \u00b7 \u97e6\u8fbe\u4ee3\u5165 \u00b7 \u542b\u53c2\u5b9a\u70b9</span></p></td></tr></table></td></tr></table></td><td width=\"33%\" style=\" vertical-align:top;\"><table border=\"1\" style=\" border-color:#cfdcf0; border-style:solid; margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"0\" bgcolor=\"#ffffff\"><tr><td bgcolor=\"#1f6feb\" style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:2pt; background-color:#1f6feb;\"/></p></td></tr><tr><td style=\" vertical-align:top;\"><table border=\"0\" style=\" margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"1"
                        "6\"><tr><td style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-weight:700; color:#16233a;\">\u51e0\u4f55\u7ed8\u56fe</span></p><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:9pt; color:#5a6b85;\">\u5e73\u9762 19 \u6784\u9020 + 32 \u8ba1\u7b97\uff0c\u7acb\u4f53 12 + 22<br/>2D / 3D \u7ed8\u56fe\u4e0e\u659c\u4e8c\u6d4b\u753b\u6cd5</span></p></td></tr></table></td></tr></table></td></tr><tr><td style=\" vertical-align:top;\"><table border=\"1\" style=\" border-color:#cfdcf0; border-style:solid; margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"0\" bgcolor=\"#ffffff\"><tr><td bgcolor=\"#1f6feb\" style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:2pt; background-color:#1f6feb;\"/></p></td></tr><tr><td style=\" vertical-align:top;\"><table border=\"0\" style=\" margin-top:0px; margin-bottom:0px;"
                        " margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"16\"><tr><td style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-weight:700; color:#16233a;\">\u79ef\u6728\u7f16\u8f91\u5668</span></p><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:9pt; color:#5a6b85;\">\u62d6\u62fd\u79ef\u6728\u642d\u51fa\u8ba1\u7b97\u6d41\u7a0b<br/>\u6bcf\u4e00\u6b65\u7ed3\u679c\u5b9e\u65f6\u6e32\u67d3</span></p></td></tr></table></td></tr></table></td><td style=\" vertical-align:top;\"><table border=\"1\" style=\" border-color:#cfdcf0; border-style:solid; margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"0\" bgcolor=\"#ffffff\"><tr><td bgcolor=\"#1f6feb\" style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:2pt; background-color:#1f6feb;\"/></p></td></tr><tr><td style=\" vertical-align:t"
                        "op;\"><table border=\"0\" style=\" margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"16\"><tr><td style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-weight:700; color:#16233a;\">\u7f13\u5b58\u533a</span></p><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:9pt; color:#5a6b85;\">\u8868\u8fbe\u5f0f\u7f13\u5b58\u4e0e MathLive \u53ef\u89c6\u5316\u8f93\u5165<br/>\u6587\u4ef6\u83dc\u5355\u7684 .cca \u5b58\u6863\u53ef\u8fd8\u539f\u73b0\u573a</span></p></td></tr></table></td></tr></table></td><td style=\" vertical-align:top;\"><table border=\"1\" style=\" border-color:#cfdcf0; border-style:solid; margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"0\" bgcolor=\"#ffffff\"><tr><td bgcolor=\"#1f6feb\" style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-se"
                        "rif'; font-size:2pt; background-color:#1f6feb;\"/></p></td></tr><tr><td style=\" vertical-align:top;\"><table border=\"0\" style=\" margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"16\"><tr><td style=\" vertical-align:top;\"><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-weight:700; color:#16233a;\">\u5e2e\u52a9 \u00b7 \u8bbe\u7f6e</span></p><p><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:9pt; color:#5a6b85;\">\u5b8c\u6574\u5e2e\u52a9\u6587\u6863\u4e0e\u65b0\u624b\u5f15\u5bfc\u6559\u5b66<br/>\u4e2d\u82f1\u6587\u754c\u9762\u3001\u660e\u6697\u4e3b\u9898</span></p></td></tr></table></td></tr></table></td></tr></table></td></tr></table><table border=\"0\" style=\" margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px;\" width=\"100%\" cellspacing=\"0\" cellpadding=\"0\"><tr><td><p align=\"center\"><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif';"
                        " font-size:9pt; color:#5a6b85;\">\u8f93\u5165\u4f7f\u7528&quot;$&quot;+Latex\u516c\u5f0f\u6216\u76f4\u63a5\u8f93\u5165Sympy\u8868\u8fbe\u5f0f</span></p><p align=\"center\"><span style=\" font-family:'Microsoft YaHei','Segoe UI','sans-serif'; font-size:8.5pt; color:#7a8aa3;\">v{version} \u00b7 Author: Li Mingkang \u00b7 Contributor: CuberAHZ</span></p></td></tr></table></body></html>", None))
    # retranslateUi

