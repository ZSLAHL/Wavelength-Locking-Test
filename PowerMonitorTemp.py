"""
该文件通过调控温度，实现波长的监控和锁定(完善中)
"""
import json
import sys
import math
from PyQt5.QtCore import QObject, QTimer
from SendOrder import CommandSender  # 确保可以导入
from PIDAdjustCurrent import PIDAdjustCurrent


class PowerMonitorTemp(QObject):
    def __init__(self, main_window, command_sender, receive_datashow, temp_adjust):
        super().__init__()
        self.main_window = main_window
        self.command_sender = command_sender
        self.receive_datashow = receive_datashow
        self.temp_adjust = temp_adjust

        self.is_running = False  # 添加标志位
        self.data_first = None   # 存放电流、温度的初始值
        self.temperature_first = None
        self.tx_power_first = None
        self.Temp_diff = None
        self.data_series = []
        self.data_series_hex = []
        self.power_data = []

        receive_datashow.dataReceived.connect(self.process_far_power_data)

        # 定义实例特性，初始化定时器
        self.check_enable_bit_timer = QTimer(self)

    def start_locking_process(self):
        if not self.is_running:  # 如果当前没有流程正在运行，则开始
            self.is_running = True  # 设置标志位为 True
            self.HEE_TEE_link()  # 启动流程

    def close_locking_process(self):
        self.is_running = False  # 设置标志位为 False，停止流程

    def determine_the_primary_position_of_HEE(self):
        # 发送 确定HEE端主体地位 的命令
        module = self.main_window.module.text()
        primary_position_of_HEE_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 01 {module} 86 01 A5 A5"
        self.command_sender.send_order(primary_position_of_HEE_order)

    def HEE_TEE_link(self):
        """发送切换Page04的命令，写入初始波长，然后发起HEE向TEE的链接，确定HEE和TEE是否链接成功"""
        # 切换到Page04
        module = self.main_window.module.text()
        switch_page04_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 01 {module} 7F 04 A5 A5"
        self.command_sender.send_order(switch_page04_order)

        # 通过HEE端设置TEE端的波长(只要是在模块工作的范围内就可以)
        original_wavelength = self.main_window.lineEdit_WriteWavelength.text()
        reference_frequency = float(self.main_window.lineEdit_ReferenceFrequency.text())  # 转换为浮点数

        # 将波长转换为频率
        if original_wavelength:
            wavelength_in_nm = float(original_wavelength)
            calculated_frequency = 299792.458 / wavelength_in_nm  # 单位是THz

            # 计算与参考频率的偏差，并转换为十进制的偏差值（单位：10MHz）
            frequency_deviation = (calculated_frequency - reference_frequency) * 100000  # 单位是10MHz
            deviation_int = int(frequency_deviation)  # 转换为整数

            # 将偏差值转换为16进制，考虑正负
            if deviation_int >= 0:
                hex_deviation = f"{deviation_int:06X}"  # 正数，格式化为六位16进制
            else:
                # 计算补码，首先转为32位无符号数的正数
                hex_deviation = f"{0xFFFFFFFF + deviation_int + 1:06X}"[-6:]  # 取后六位
            # 构造写入频率的命令
            set_frequency_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 03 {module} 94 {hex_deviation[:2]} {hex_deviation[2:4]} {hex_deviation[4:6]} A5 A5"
            QTimer.singleShot(500, lambda: self.command_sender.send_order(set_frequency_order))

            # 检查HEE与TEE的链接状态
            check_link_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 04 {module} B2 A5 A5"  # 请求上报174寄存器内容
            QTimer.singleShot(500, lambda: self.command_sender.send_order(check_link_order))  # 发送命令，回传后上报信息接收，再由信号和槽传给process_received_data，不需要单独启动

    def process_received_data(self, data_hex):
        # 解析 data_hex 来判断链路状态,data_hex来自信号和槽,此方法现在由dataReceived信号触发，并且预期接收到由该信号发送的数据
        if len(data_hex) >= 16:  # 确保数据长度足够
            link_status_indicator = data_hex[14:16]  # 获取第15、16位数据
            if link_status_indicator == "00":
                self.main_window.update_log(f'链路无告警，物理链路正常\n')  # 添加日志文件到UI界面
                self.switch_to_page03_get_initial_current_values()
            else:
                self.main_window.update_log(f'链路存在告警，终止程序运行\n')
                self.close_locking_process()  # 终止程序
        else:
            print("接收的数据长度不足，无法判断链路状态")
            self.close_locking_process()

    def switch_to_page03_get_initial_current_values(self):
        # 发送切换到Page03的命令，然后读取 电流值和温控
        module = self.main_window.module.text()
        switch_page03_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 01 {module} 7F 03 A5 A5"
        self.command_sender.send_order(switch_page03_order)
        check_page03_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 01 {module} 7F A5 A5"
        QTimer.singleShot(500, lambda: self.command_sender.send_order(check_page03_order))

        read_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 20 {module} A6 A5 A5"  # 读取温控和电流
        QTimer.singleShot(500, lambda: self.command_sender.send_order(read_order))                           # 控件上显示后再由函数读取
        QTimer.singleShot(1000, self.read_initial_Temp_values)

    def read_initial_Temp_values(self):
        # 读取四个QLineEdit控件中的电流值和温度控制
        self.data_first = {
            'LD1': float(self.receive_datashow.lineEdit_22.text()),  # lineEdit_22显示LD1
            'LD2': float(self.receive_datashow.lineEdit_23.text()),  # lineEdit_23显示LD2,控件lineEdit_23在ReceiveDataShow.py中
            'LD3': float(self.receive_datashow.lineEdit_24.text()),  # lineEdit_24显示LD3
            'Temp': float(self.receive_datashow.lineEdit_Temp.text())  # lineEdit_Temp显示温度的数值
        }
        self.temperature_first = self.data_first['Temp']  # 获取初始温度T0
        self.tx_power_first = float(self.main_window.lineEdit_11.text())  # 获取初始功率Tx_0
        self.leftandright_generate_temperature_series()

    def leftandright_generate_temperature_series(self):  # 取点方式：读取当前温度，上下浮动2℃
        step = 0.05  # 每一步的温度变化
        num_steps = int(2 / step)  # 从当前温度向上或向下变化的步数

        # 生成温度减少的序列，从初始温度向下
        for i in range(num_steps, 0, -1):
            Temp_value = self.temperature_first['Temp'] - i * step
            Temp_diff = Temp_value - self.temperature_first  # 计算T-T0
            self.data_series.append({
                'Temp': Temp_value,
                'Temp_diff': Temp_diff,
            })

        # 将初始温度值加入序列中
        self.data_series.append({
            'Temp': self.temperature_first['Temp'],
            'Temp_diff': 0,
        })

        # 生成温度增加的序列，从初始温度向上
        for i in range(1, num_steps + 1):
            Temp_value = self.temperature_first['Temp'] + i * step
            Temp_diff = Temp_value - self.temperature_first  # 计算T-T0
            self.data_series.append({
                'Temp': Temp_value,
                'Temp_diff': Temp_diff,
            })

        # 转换温度数值转换为十六进制下的“小端模式”，存在 self.data_series_hex 中
        for data in self.data_series:
            self.data_series_hex.append({
                'Temp': self.little_endian_temperature_mode(data['Temp']),   # 转为针对温度的小端模式
                'Temp_diff': data['Temp_diff'],
            })

        # for idx, data in enumerate(self.data_series):    # 以下为调试输出，可根据需要开启或关闭
        #     print(f"Data Point {idx+1}: LD2 = {data['LD2']}, LD3 = {data['LD3']}")

        # 接下来可以调用发送温度数值并测量本地功率的方法
        self.send_temperature_values_and_local_power_command()

    def send_temperature_values_and_local_power_command(self):
        # 依次发送电流数值并测量功率
        module = self.main_window.module.text()
        # 遍历 温控 值序列并发送命令
        for data in self.data_series_hex:
            Temp_hex = data['Temp']
            Temp_diff = data['Temp_diff']
            self.Temp_diff = Temp_diff  # 将当前的Temp_diff存储到实例变量中

            # 构建完整的命令字符串
            '这里只发送 温控 的电流数值'
            command_write = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 02 {module} A6 {Temp_hex} A5 A5"  # 温度写入模块电流，寄存器是 A6
            self.command_sender.send_order(command_write)

            # command_read = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 04 {module} AA A5 A5"  # 读取模块电流
            # 等待一段时间以确保命令被处理
            QTimer.singleShot(1000, lambda: None)  # 这里的延时可能需要根据实际情况调整
            QTimer.singleShot(1000, self.read_local_power_values)  # read_local_power_values读取本地功率后会引动读取远端功率

    @staticmethod
    def little_endian_temperature_mode(temperature_celsius):
        scaled_temperature = (temperature_celsius - 30) / 40 * 4096  # 计算温度值调整和缩放
        integer_temperature = int(scaled_temperature)  # 将结果转换为整数
        hex_value = hex(integer_temperature)[2:].upper().zfill(4)  # 转换为四位十六进制字符串
        # 按小端模式重排十六进制字符串（每两位字符作为一组，反转这些组）
        little_endian_hex = ''.join([hex_value[i:i + 2] for i in range(0, len(hex_value), 2)][::-1])

        return little_endian_hex
    """
    上述代码产生一系列温控数值，并写入模块寄存器中，但是还要插入读取功率信息的代码，即变化一次温度，读取并存储一次功率信息，这个功率信息包括本地和远端
    """
    def read_local_power_values(self):
        # 读取本地的功率
        module = self.main_window.module.text()
        P_0 = float(self.main_window.lineEdit_P0.text())  # 从界面获取P_0
        K = float(self.main_window.lineEdit_K.text())     # 从界面获取K
        # 构建读取 本地功率 的命令字符串，并调用函数读取本地功率
        command_read_power = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 20 {module} 60 A5 A5"
        QTimer.singleShot(1000, self.command_sender.send_order(command_read_power))

        tx_power_local = self.main_window.lineEdit_11.text()  # 本地端模块的发射功率Tx_Power
        rx_power_local = self.main_window.lineEdit_13.text()  # 本地端模块的接收功率Rx_Power

        # 存储功率数据
        self.power_data.append({'Tx_Power_local': tx_power_local, 'Rx_Power_local': rx_power_local})
        Tx_diff = tx_power_local - self.tx_power_first  # 计算Tx-Tx0

        # 将Tx_diff从微瓦转换为dBm
        if Tx_diff > 0:
            Tx_diff_dBm = 10 * math.log10(Tx_diff / 10000)
        else:
            Tx_diff_dBm = float('-inf')  # 如果Tx_diff为0或负值，结果为负无穷大

        P_in = P_0 + K * self.Temp_diff + Tx_diff_dBm  # 计算P_in，使用存储的Temp_diff

        self.power_data.append({
            'Tx_Power_local': tx_power_local,
            'Rx_Power_local': self.main_window.lineEdit_13.text(),  # 本地接收功率
            'P_in': P_in,
        })

        QTimer.singleShot(1000, self.get_far_ddminfo)  # 连接远端的DDM，保证语段功率等数据能正常更新

    '''以下程序，为获取远端的功率信息'''

    def get_far_ddminfo(self, encoded_power_info):
        # 获取远端DDM信息的操作：先让远端将DDM信息  映射 到本地端模块，存在248寄存器中，再通过上位机命令读取该寄存器。具体分步实现
        module = self.main_window.module.text()
        switch_page81_order_write = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 01 {module} 7F 81 A5 A5"  # ①切换至Page81
        self.command_sender.send_order(switch_page81_order_write)
        makedo_order_write = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 01 {module} F8 01 A5 A5"  # ②寄存器的248使能位(默认是0)，写成1
        QTimer.singleShot(1000, self.command_sender.send_order(makedo_order_write))

        '''向TEE端发送使能位置1的命令之后，TEE将会把其DDM中的信息全部映射到HEE的指定寄存器中，通过读取该寄存器就能获得当前的Rosa功率，也就是能测到的P_out'''

        # ③监听寄存器的248使能位，直到变成默认值0，定时器check_enable_bit_timer已初始化
        # 等待1秒后处理远端功率数据，无需检查使能位
        QTimer.singleShot(1000, self.check_enable_bit_timer.timeout.connect(self.get_far_power_data))  # 修改此处，直接调用处理远端功率数据的方法
        QTimer.singleShot(1000, self.check_enable_bit_timer.start(1000))  # 每隔1秒执行一次

    def get_far_power_data(self):
        module = self.main_window.module.text()
        far_power_order_read = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 25 {module} E0 A5 A5"   # E0是寄存器224
        self.command_sender.send_order(far_power_order_read)

        # 使用QTimer单次定时器延迟获取数据和启动评估结果的方法
        QTimer.singleShot(1000, self.process_far_power_data)  # 假设延时为1000毫秒

    def process_far_power_data(self):
        try:
            tx_power_far = float(self.main_window.lineEdit_Tx_Power_far.text())
            rx_power_far = float(self.main_window.lineEdit_Rx_Power_far.text())   # 从控件中读取远端功率
            P_out = rx_power_far
            self.power_data.append({'Tx_Power_far': tx_power_far, 'Rx_Power_far': rx_power_far, 'P_out': P_out})
            self.evaluate_results([rx_power_far, P_out])
        except ValueError:
            # 处理可能的转换错误，比如如果lineEdit中的文本不是有效的浮点数
            print("Error: Failed to convert power values to float.")

    def evaluate_results(self, P_out_list):
        # 使用远端模块接收到的功率信息来评估结果 rx_power_far 是从远端模块获取的功率值列表
        max_power_ratio = 0
        optimal_current_setting = None

        # 遍历每组电流值，计算 Pout/Pin 比值
        for i, power_data in enumerate(self.power_data):
            P_in = power_data['P_in']  # 使用计算得到的P_in
            P_out = P_out_list[i]  # 使用远端功率值

            # 计算Pout/Pin
            power_ratio = P_out / P_in if P_in != 0 else 0  # P_out应当来自远端

            # 检查是否是最大比值
            if power_ratio > max_power_ratio:
                max_power_ratio = power_ratio
                optimal_current_setting = self.data_series_hex[i]
                self.main_window.update_log(f'最大功率比为：{max_power_ratio}')  # 将“最大的功率比”添加日志文件到UI界面

        self.temp_adjust.update_set_point(max_power_ratio)  # 更新 Temp控制器 的 set_point,注意这里是为后面的调整准备的

        # 可以在这里添加额外的逻辑，比如更新UI显示等

        # 定位到比值最大的电流设置
        if optimal_current_setting:
            self.set_optimal_current(optimal_current_setting)

    def set_optimal_current(self, optimal_temperature_setting):
        # 向客户端发送设置最优电流的命令
        module = self.main_window.module.text()
        Temp_hex = optimal_temperature_setting['Temp']
        command = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 02 {module} A6 {Temp_hex} A5 A5"
        self.command_sender.send_order(command)

        logmsg = f'当前的锁定波长输出功率对应的电流是：{Temp_hex}'
        self.main_window.update_log(logmsg)  # 添加日志文件到UI界面

        # 在设置完最优电流之后开始监控功率比值       # 其他需要的操作，例如更新UI或日志记录
        self.monitor_power_ratio()

    def monitor_power_ratio(self):
        # 监控功率比值
        tx_power_local = float(self.main_window.lineEdit_11.text())  # 本地端模块的发射功率Tx_Power
        rx_power_far = float(self.main_window.lineEdit_Rx_Power_far.text())  # 远端模块的接收功率Rx_Power，需要根据实际情况获取

        if tx_power_local != 0:
            power_ratio = rx_power_far / tx_power_local
            # 检查比值是否在预设的阈值范围内
            if not self.is_within_threshold(power_ratio):
                # 调用 PID 控制器的 update 方法，并处理返回的调整量
                self.temp_adjust.update(power_ratio)

                # 继续监控功率比值
                QTimer.singleShot(5000, self.monitor_power_ratio)
            else:
                # 如果比值在阈值范围内，继续监控
                QTimer.singleShot(5000, self.monitor_power_ratio)

    def is_within_threshold(self, power_ratio):
        # 判断功率比值是否在阈值范围内
        threshold_value = float(self.main_window.lineEdit_Threshold.text())  # 定义或获取阈值，输入0.3个nm
        # 判断当前功率比是否在阈值范围内
        return abs(power_ratio - 1) <= threshold_value
