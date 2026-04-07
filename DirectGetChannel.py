from PyQt5 import QtWidgets, QtCore


class DirectGetChannel(QtCore.QObject):
    """直接写入电流"""

    def __init__(self, main_window, tcp_connect_instance, command_sender_instance):
        super().__init__()
        self.main_window = main_window
        self.tcp_connect = tcp_connect_instance
        self.command_sender = command_sender_instance

    def get_channel_wavelength(self):
        module = self.main_window.module.text()
        get_channel_wavelength_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 07 {module} 90 A5 A5"
        self.command_sender.send_order(get_channel_wavelength_order)
