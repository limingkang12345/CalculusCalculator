# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'blockly.ui'
##
## Created by: Qt User Interface Compiler version 6.11.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QMetaObject, QUrl)
from PySide6.QtWidgets import QHBoxLayout, QWidget

class Ui_blockly(object):
    def setupUi(self, blockly):
        if not blockly.objectName():
            blockly.setObjectName(u"blockly")
        blockly.resize(801, 551)
        self.horizontalLayout = QHBoxLayout(blockly)
        self.horizontalLayout.setObjectName(u"horizontalLayout")
        self.horizontalLayout.setContentsMargins(0, 0, 0, 0)

        self.retranslateUi(blockly)

        QMetaObject.connectSlotsByName(blockly)
    # setupUi

    def retranslateUi(self, blockly):
        blockly.setWindowTitle(QCoreApplication.translate("blockly", u"Form", None))
    # retranslateUi
