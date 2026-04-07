from PyQt5 import QtWidgets, QtCore
from PyQt5.QtCore import QTimer


class ChangeChannels(QtCore.QObject):
    """用于通过命令更改通道的类"""

    def __init__(self, main_window, tcp_connect_instance, command_sender_instance):
        super().__init__()
        self.main_window = main_window
        self.tcp_connect = tcp_connect_instance
        self.command_sender = command_sender_instance

    def set_channel_number(self):
        # 从UI获取模块号和通道号
        module = self.main_window.module.text()
        channel_number = self.main_window.lineEdit_ChannelNumber.text()

        # 将通道号从十进制转换为十六进制并填充
        channel_number_hex = format(int(channel_number), '04X')  # 使用至少4个字符来填充十六进制
        channel_number_hex = f"{channel_number_hex[:2]} {channel_number_hex[2:]}"  # 调整十六进制字符串格式为 "00 0*"

        # 创建命令字符串
        write_channel_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 02 {module} 90 {channel_number_hex} A5 A5"
        self.command_sender.send_order(write_channel_order)
        read_channel_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 02 {module} 90 A5 A5"
        QTimer.singleShot(2000, lambda: self.command_sender.send_order(read_channel_order))
