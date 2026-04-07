import time

from PyQt5 import QtCore
from PyQt5.QtCore import QTimer

from SendOrder import CommandSender  # 确保 SendOrder.py 中的 CommandSender 类可以被导入


class WaveChannelMonitor(QtCore.QObject):
    dataReceived = QtCore.pyqtSignal(str)

    def __init__(self, command_sender, main_window):
        super().__init__()
        self.command_sender = command_sender
        self.main_window = main_window

        self.command_sender.dataReceived.connect(self.handle_received_data)

        self.data_hex_WC = None
        self.is_collecting = False
        self.page_switch_attempts = 0

    def handle_received_data(self, received_data):
        """处理从 SendOrder.py 接收的数据"""
        self.data_hex_WC = received_data
        self.check_page_switch()  # 将参数 data_hex_WC 传递给使用的函数方法

    '''以下函数方法是实现 PB68_信道波长循环采集 的函数方法'''

    def start_periodic_query(self):  # 开始循环采集
        self.is_collecting = True
        self.send_switch_page_command()   # 启动第一个实际意义的函数方法

    def stop_periodic_query(self):  # 停止循环采集
        self.is_collecting = False

    def send_switch_page_command(self):
        """发送切换页面命令，然后查询页面状态"""
        if not self.is_collecting:
            return
        if self.page_switch_attempts >= 5:
            self.main_window.update_log("\n 页面切换失败: 尝试次数超过限制。 \n")  # UI界面提示用户切换Page失败
            return
        self.page_switch_attempts += 1  # 递增尝试次数

        # 获取当前模块号
        present_module = self.main_window.module.text()

        switch_page02_order_write = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 01 {present_module} 7F 02 A5 A5"
        self.command_sender.send_order(switch_page02_order_write)
        switch_page02_order_read = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 01 {present_module} 7F A5 A5"
        QtCore.QTimer.singleShot(100, self.command_sender.send_order(switch_page02_order_read))  # 等待0.1秒之后发送查询当前Page信息的命令

        QtCore.QTimer.singleShot(100, lambda: self.command_sender.send_order(switch_page02_order_read))  # 稍后发送查询命令

    def check_page_switch(self):
        """检查是否成功切换到 Page 02"""
        if not self.is_collecting:
            return
        if len(self.data_hex_WC) > 19 and self.data_hex_WC[18:20] == "02":
            page_switch_success = True
            self.main_window.update_log("\n Page切换成功至02\n ")  # UI界面提示Page切换成功
        else:
            page_switch_success = False
            # 页面切换失败，尝试重新切换
            if self.page_switch_attempts < 5:
                QTimer.singleShot(1000, self.send_switch_page_command)  # 延时1秒后再次尝试
            else:
                self.main_window.update_log("页面切换失败: 尝试次数超过限制。")  # UI界面提示用户切换Page失败

        # 如果切换成功，请求信道/波长信息
        if page_switch_success:
            self.collect_channel_wavelength_info()

    def collect_channel_wavelength_info(self):
        present_module = self.main_window.module.text()
        obtain_WaveChannelInfo_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 10 {present_module} 90 A5 A5"
        self.command_sender.send_order(obtain_WaveChannelInfo_order)
        # 设置下一次调用以在一定间隔后再次收集数据。
        QTimer.singleShot(1000, self.collect_channel_wavelength_info)  # 延时1秒后再次尝试
