"""
该文件通过调控温度，实现波长的监控和锁定(完善中)
Tx 与 Rx 使用同一个模块，验证程序的功能
"""
import math
from functools import partial

import numpy as np
import pandas as pd
from PyQt5.QtCore import QObject, QTimer
from matplotlib import pyplot as plt
from scipy.optimize import curve_fit
from ReceiveDataShow import SaveDataToFile


class PowerMonitorTempSelf(QObject):
    def __init__(self, main_window, command_sender, receive_datashow, temp_adjust_current_self):
        super().__init__()
        self.main_window = main_window
        self.command_sender = command_sender
        self.receive_datashow = receive_datashow
        self.temp_adjust_current_self = temp_adjust_current_self
        self.data_saver = SaveDataToFile()  # 实例化 SaveDataToFile

        self.is_running = False  # 添加标志位
        self.data_first = None  # 存放电流、温度的初始值
        self.tx_power_first = None
        self.tx_power_first_dBm = None
        self.temperature_first = None
        self.Temp_diff = None
        self.P0 = None
        self.K = None
        self.max_power_ratio = None
        self.min_power_ratio = None
        self.peak_power_ratio = None
        self.threshold_warning = None
        self.threshold_alert = None
        self.Temp_series = []  # 存放一系列的温度序列
        self.Temp_series_hex = []
        self.tx_power_local = []
        self.rx_power_local = []
        self.power_data = []

        # receive_datashow.dataReceived.connect(self.process_far_power_data)

        # 定义实例特性，初始化定时器
        self.check_enable_bit_timer = QTimer(self)

    def start_locking_process(self):
        if not self.is_running:  # 如果当前没有流程正在运行，则开始
            self.is_running = True  # 设置标志位为 True
            self.switch_to_page03_get_initial_current_values()  # 启动流程

    def close_locking_process(self):
        self.is_running = False  # 设置标志位为 False，停止流程

    # def determine_the_primary_position_of_HEE(self):
    #     # 发送 确定HEE端主体地位 的命令
    #     module = self.main_window.module.text()
    #     primary_position_of_HEE_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 01 {module} 86 01 A5 A5"
    #     self.command_sender.send_order(primary_position_of_HEE_order)
    #
    # def HEE_TEE_link(self):
    #     """发送切换Page04的命令，写入初始波长，然后发起HEE向TEE的链接，确定HEE和TEE是否链接成功"""
    #     # 切换到Page04
    #     module = self.main_window.module.text()
    #     switch_page04_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 01 {module} 7F 04 A5 A5"
    #     self.command_sender.send_order(switch_page04_order)
    #
    #     # 通过HEE端设置TEE端的波长(只要是在模块工作的范围内就可以)
    #     original_wavelength = self.main_window.lineEdit_WriteWavelength.text()
    #     reference_frequency = float(self.main_window.lineEdit_ReferenceFrequency.text())  # 转换为浮点数
    #
    #     # 将波长转换为频率
    #     if original_wavelength:
    #         wavelength_in_nm = float(original_wavelength)
    #         calculated_frequency = 299792.458 / wavelength_in_nm  # 单位是THz
    #
    #         # 计算与参考频率的偏差，并转换为十进制的偏差值（单位：10MHz）
    #         frequency_deviation = (calculated_frequency - reference_frequency) * 100000  # 单位是10MHz
    #         deviation_int = int(frequency_deviation)  # 转换为整数
    #
    #         # 将偏差值转换为16进制，考虑正负
    #         if deviation_int >= 0:
    #             hex_deviation = f"{deviation_int:06X}"  # 正数，格式化为六位16进制
    #         else:
    #             # 计算补码，首先转为32位无符号数的正数
    #             hex_deviation = f"{0xFFFFFFFF + deviation_int + 1:06X}"[-6:]  # 取后六位
    #         # 构造写入频率的命令
    #         set_frequency_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 03 {module} 94 {hex_deviation[:2]} {hex_deviation[2:4]} {hex_deviation[4:6]} A5 A5"
    #         QTimer.singleShot(500, lambda: self.command_sender.send_order(set_frequency_order))
    #
    #         # 检查HEE与TEE的链接状态
    #         check_link_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 04 {module} B2 A5 A5"  # 请求上报174寄存器内容
    #         QTimer.singleShot(500, lambda: self.command_sender.send_order(
    #             check_link_order))  # 发送命令，回传后上报信息接收，再由信号和槽传给process_received_data，不需要单独启动
    #
    # def process_received_data(self, data_hex):
    #     # 解析 data_hex 来判断链路状态,data_hex来自信号和槽,此方法现在由dataReceived信号触发，并且预期接收到由该信号发送的数据
    #     if len(data_hex) >= 16:  # 确保数据长度足够
    #         link_status_indicator = data_hex[14:16]  # 获取第15、16位数据
    #         if link_status_indicator == "00":
    #             self.main_window.update_log(f'链路无告警，物理链路正常\n')  # 添加日志文件到UI界面
    #             self.switch_to_page03_get_initial_current_values()
    #         else:
    #             self.main_window.update_log(f'链路存在告警，终止程序运行\n')
    #             self.close_locking_process()  # 终止程序
    #     else:
    #         print("接收的数据长度不足，无法判断链路状态")
    #         self.close_locking_process()

    def switch_to_page03_get_initial_current_values(self):
        # 发送切换到Page03的命令，然后读取 电流值和温控 、功率
        module = self.main_window.module.text()
        switch_page03_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 01 {module} 7F 03 A5 A5"
        QTimer.singleShot(1000, lambda: self.command_sender.send_order(switch_page03_order))
        check_page03_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 01 {module} 7F A5 A5"
        QTimer.singleShot(3000, lambda: self.command_sender.send_order(check_page03_order))
        read_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 20 {module} A6 A5 A5"  # 读取温控和电流
        QTimer.singleShot(5000, lambda: self.command_sender.send_order(read_order))  # 控件上显示后再由函数读取

        read_power_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 20 {module} 60 A5 A5"  # 读取功率信息
        QTimer.singleShot(7000, lambda: self.command_sender.send_order(read_power_order))  # 控件上显示后再由函数读取

        QTimer.singleShot(9000, self.read_initial_Temp_values)

    def read_initial_Temp_values(self):
        # 读取四个QLineEdit控件中的电流值和温度控制
        print("读取四个QLineEdit控件中的电流值和温度控制")
        self.data_first = {
            'LD1': float(self.main_window.lineEdit_22.text()),  # lineEdit_22显示LD1
            'LD2': float(self.main_window.lineEdit_23.text()),
            'LD3': float(self.main_window.lineEdit_24.text()),  # lineEdit_24显示LD3
            'Temp': float(self.main_window.lineEdit_Temp.text())  # lineEdit_Temp显示温度的数值
        }
        self.temperature_first = self.data_first['Temp']  # 获取初始温度T0
        print(f'初始温度为：{self.temperature_first}')
        self.tx_power_first = float(self.main_window.lineEdit_11.text())  # 获取初始功率Tx_0
        self.tx_power_first_dBm = 10 * math.log10(self.tx_power_first / 10000)
        print(f'初始tx_power为：{self.tx_power_first}')

        QTimer.singleShot(5000, self.leftandright_generate_temperature_series)

    def leftandright_generate_temperature_series(self):  # 取点方式：读取当前温度，上下浮动2℃
        print("创建温度梯度，准备扫描")
        step = 0.05  # 每一步的温度变化
        num_steps = int(2 / step)  # 从当前温度向上或向下变化的步数

        # 生成温度减少的序列，从初始温度向下
        for i in range(num_steps, 0, -1):
            Temp_value = round(self.temperature_first - i * step, 2)
            Temp_diff = abs(round(Temp_value - self.temperature_first, 2))  # 计算T-T0
            self.Temp_series.append({
                'Temp': Temp_value,
                'Temp_diff': Temp_diff,
            })

        # 将初始温度值加入序列中
        self.Temp_series.append({
            'Temp': round(self.temperature_first, 2),
            'Temp_diff': 0,
        })

        # 生成温度增加的序列，从初始温度向上
        for i in range(1, num_steps + 1):
            Temp_value = round(self.temperature_first + i * step, 2)
            Temp_diff = round(Temp_value - self.temperature_first, 2)  # 计算T-T0
            self.Temp_series.append({
                'Temp': Temp_value,
                'Temp_diff': Temp_diff,
            })

        # for idx, data in enumerate(self.Temp_series):  # 打印十进制的温度序列
        #     print(f"Temp Point {idx + 1}: Temp = {data['Temp']}, Temp_diff = {data['Temp_diff']}")

        # 转换温度数值为十六进制的“小端模式”，并存储在 self.Temp_series_hex 中
        for idx, data in enumerate(self.Temp_series):
            temp_hex = self.little_endian_temperature_mode(data['Temp'])
            self.Temp_series_hex.append({
                'Temp': data['Temp'],
                'Temp_hex': temp_hex,  # 转为针对温度的小端模式
                'Temp_diff': data['Temp_diff'],  # 这个Temp_diff就是每次与第一次上电后的温度值的差值，应该是0.05的倍数
            })
            print(f"Point {idx + 1}: Temp_hex = {temp_hex}, Temp = {data['Temp']}, Temp_diff = {data['Temp_diff']}")

        # 接下来可以调用发送温度数值并测量本地功率的方法
        self.send_temperature_values_and_local_power_command()

    def send_temperature_values_and_local_power_command(self, idx=0):
        if not self.is_running:  # 如果流程已经停止，直接返回
            return

        # 依次发送电流数值并测量功率,采用递归调用
        if idx < len(self.Temp_series_hex):
            module = self.main_window.module.text()
            data = self.Temp_series_hex[idx]
            Temp = data['Temp']
            Temp_hex = data['Temp_hex']
            Temp_diff = data['Temp_diff']
            self.Temp_diff = Temp_diff  # 将当前的Temp_diff存储到实例变量中

            # 构建完整的命令字符串
            '这里只发送 温控 的电流数值'
            command_write = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 02 {module} A6 {Temp_hex} A5 A5"  # 温度写入模块电流，寄存器是 A6
            self.command_sender.send_order(command_write)
            self.main_window.lineEdit_Temp.setText(str(Temp))  # 控件更新
            QTimer.singleShot(2000, lambda: self.read_local_power_values())   # 延时后读取本地功率
            QTimer.singleShot(4000, lambda: self.send_temperature_values_and_local_power_command(idx + 1))   # 递归调用自身，并延时
        else:
            self.evaluate_results()  # 温控扫描结束后，开始计算所有的比值Ratio

    """
    上述代码产生一系列温控数值，并写入模块寄存器中，但是还要插入读取功率信息的代码，即变化一次温度，读取并存储一次功率信息，这个功率信息包括  本地模块的Tx和Rx
    """
    def read_local_power_values(self):
        # 读取本地的功率
        if not self.is_running:  # 如果流程已经停止，直接返回
            return

        module = self.main_window.module.text()
        p0_text = self.main_window.lineEdit_P0.text().strip()

        if not p0_text:
            self.main_window.update_log("P0未填写，请重新启动并填写P0")
            self.is_running = False
            return

        try:
            Actual_P0 = float(p0_text)  # 从界面获取实际功率的P_0，上电读到的实际功率
        except ValueError:
            self.main_window.update_log("P0值无效，请重新启动并填写有效的P0值")
            self.is_running = False
            return

        try:
            self.K = float(self.main_window.lineEdit_K.text())  # 从界面获取K
        except ValueError:
            self.main_window.update_log("斜率无效，请重新启动并填写有效的K值")
            self.is_running = False
            return

        # 构建读取 本地功率 的命令字符串，并调用函数读取本地功率
        command_read_power = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 20 {module} 60 A5 A5"
        QTimer.singleShot(1000, lambda: self.command_sender.send_order(command_read_power))   # 使用 lambda 包装 send_order 调用，使其在延时后执行

        tx_power_local = float(self.main_window.lineEdit_11.text())  # 本地端模块的发射功率Tx_Power
        rx_power_local = float(self.main_window.lineEdit_13.text())  # 本地端模块的接收功率Rx_Power

        # 存储功率数据
        # self.power_data.append({'Tx_Power_local': tx_power_local, 'Rx_Power_local': rx_power_local})
        # Tx_diff = tx_power_local - self.tx_power_first  # 计算Tx-Tx0
        # print(f'Tx_diff :{Tx_diff}={tx_power_local}-{self.tx_power_first}')

        # 计算Tx_diff，以dBm为单位
        if tx_power_local > 0:
            Tx_diff_dBm = (10 * math.log10(tx_power_local / 10000))-self.tx_power_first_dBm  # uw转dBm
            print(f'Tx_diff_dBm :{Tx_diff_dBm}')
        else:
            Tx_diff_dBm = float('-inf')  # 如果Tx_diff为0或负值，结果为负无穷大

        Actual_P0_dBm = 10 * math.log10(Actual_P0 / 10000)  # uw转dBm，把实际功率的数值转为dBm
        print(f'Actual_P0_dBm:{Actual_P0_dBm}')

        P_in = Actual_P0_dBm + self.K * self.Temp_diff + Tx_diff_dBm  # 计算P_in，使用存储的Temp_diff，这个的目的就是用P0，和每次的测量值表示实际的功率
        P_out = 10 * math.log10(rx_power_local / 10000)

        self.power_data.append({
            'Tx_Power_local': tx_power_local,
            'Rx_Power_local': rx_power_local,  # 本地接收功率
            'P_in': P_in,
            'P_out': P_out
        })

    @staticmethod
    def little_endian_temperature_mode(temperature_celsius):
        scaled_temperature = (temperature_celsius - 30) / 40 * 4096  # 计算温度值调整和缩放
        integer_temperature = int(scaled_temperature)  # 将结果转换为整数
        hex_value = hex(integer_temperature)[2:].upper().zfill(4)  # 转换为四位十六进制字符串
        # 按小端模式重排十六进制字符串（每两位字符作为一组，反转这些组）
        little_endian_hex = ''.join([hex_value[i:i + 2] for i in range(0, len(hex_value), 2)][::-1])
        # 在每两位十六进制之间添加空格
        formatted_hex = ' '.join([little_endian_hex[i:i + 2] for i in range(0, len(little_endian_hex), 2)])

        return formatted_hex

    '''以下程序，为获取处理功率信息，得到Ratio，即插损'''

    # 主函数调用
    def evaluate_results(self):
        if not self.is_running:  # 如果流程已经停止，直接返回
            return

        # 计算功率比和斜率，并获取“最佳温控候选点”
        candidate_points, ratios, temperatures = self.calculate_power_ratios_and_slopes()

        # 评估并设置最佳温控设置
        self.evaluate_optimal_temperature_setting(candidate_points, ratios, temperatures)

    def calculate_power_ratios_and_slopes(self):
        min_power_ratio = float('inf')  # 初始化极小值
        closest_slope_to_zero = float('inf')  # 初始化一个大的斜率值
        candidate_points = []  # 增加一个变量来存储斜率为0或接近0的候选点
        ratios = []
        slopes = []
        temperatures = [data['Temp'] for data in self.Temp_series]  # 从 data_series 提取温度值

        # 打印以确认温度和功率数据的长度是否匹配
        print(f"Temperatures length: {len(temperatures)}")
        print(f"Power data length: {len(self.power_data)}")

        # 遍历每组电流值,计算并存储每个功率数据点的power_ratio
        for i, data in enumerate(self.power_data):  # enumerate 来同时获得索引和数据项
            P_in = data['P_in']
            P_out = data['P_out']
            if P_in != 0:
                power_ratio = P_out / P_in
            else:
                power_ratio = float('inf')  # 避免除以0的错误

            # 存储比值
            ratio = {
                'Temperature': temperatures[i],
                'Power_Ratio': power_ratio
            }
            self.data_saver.add_data_to_dataframe(ratio)  # 将单个字典添加到DataFrame中
            ratios.append(ratio)  # 同时将字典添加到列表，方便后续处理（如绘图等）

            # 更新极小值（最小power_ratio）
            "最小值的更新是为了后面计算 阈值"
            if power_ratio < min_power_ratio:
                min_power_ratio = power_ratio
                self.peak_power_ratio = min_power_ratio

            if i > 0:
                slope = (ratios[i]['Power_Ratio'] - ratios[i - 1]['Power_Ratio']) / (
                            temperatures[i] - temperatures[i - 1])
                slopes.append(slope)

                # 找到斜率为零或最接近零的位置
                if abs(slope) < abs(closest_slope_to_zero):
                    closest_slope_to_zero = slope

                    # 添加当前候选点到列表
                    candidate_points.append({
                        'slope': slope,
                        'Temp_series_hex': self.Temp_series_hex[i - 1],
                        'power_ratio': power_ratio
                    })

                    # 输出当前找到的候选点信息
                    current_temperature = self.temperature_from_little_endian(self.Temp_series_hex[i - 1]['Temp_hex'])
                    print(f"候选点: 温度 = {current_temperature} °C, 斜率 = {slope}, power_ratio = {power_ratio}")
                    self.main_window.update_log(
                        f"候选点: 温度 = {current_temperature} °C, 斜率 = {slope}, power_ratio = {power_ratio}")

        return candidate_points, ratios, temperatures

    def evaluate_optimal_temperature_setting(self, candidate_points, ratios, temperatures):
        """
        分离的绘图功能，不做延迟，直接调用
        """
        self.plot_temperature_vs_ratio(temperatures, ratios)
        QTimer.singleShot(3000, lambda: None)

        # 选择距离“比值的中位数”最近的候选点作为 optimal_temperature_current_setting
        optimal_temperature_current_setting = None  # 初始化最佳温控电流
        optimal_temperature_current = None  # 初始化最优温控电流
        if candidate_points:
            # 计算所有 power_ratio 的中位数
            power_ratios = [point['power_ratio'] for point in candidate_points]
            median_power_ratio = np.median(power_ratios)  # 找比值的中位数

            # 选择距离中位数最近的候选点
            optimal_point = min(candidate_points, key=lambda x: abs(x['power_ratio'] - median_power_ratio))

            # 设置最佳温度电流点
            optimal_temperature_current_setting = optimal_point['Temp_series_hex']
            optimal_temperature_current = self.temperature_from_little_endian(
                optimal_temperature_current_setting['Temp_hex'])

        # 在循环结束后，输出最优温控设置
        if optimal_temperature_current is not None:
            print(f"最优温控设置:{optimal_temperature_current}")
            self.main_window.update_log(f"最优温控设置:{optimal_temperature_current}")
        else:
            self.main_window.update_log("未找到最优温控设置。")

        # 设置最佳电流点位
        if optimal_temperature_current_setting is not None:
            self.set_optimal_current(optimal_temperature_current_setting)
        else:
            self.main_window.update_log("未找到最优温控设置，无法进行下一步操作。")
            self.is_running = False

        # 循环结束，调用方法,将新行添加到 DataFrame
        file_path = 'D:/①硕士研究生_文件/15.Lightip/1.波长锁定&远程定标/波长锁定_相关程序/py-lzr/数据/Calculate_Ratio.xlsx'
        self.data_saver.save_data_to_excel(file_path)  # 在每次处理数据后立即保存到 Excel

    def set_optimal_current(self, optimal_temperature_current_setting):
        if not self.is_running:  # 如果流程已经停止，直接返回
            return

        # 向客户端发送设置最优电流的命令
        module = self.main_window.module.text()
        # 先给电流纠正，回到上电位置，防止过偏
        temperature_first_hex = self.little_endian_temperature_mode(self.temperature_first)
        temperature_first_write_command = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 02 {module} A6 {temperature_first_hex} A5 A5"  # 写入程序寻峰后的最佳电流
        QTimer.singleShot(1000, lambda: self.command_sender.send_order(temperature_first_write_command))
        temperature_first_read_command = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 19 {module} A6 A5 A5"  # 写入程序寻峰后的最佳电流
        QTimer.singleShot(2000, lambda: self.command_sender.send_order(temperature_first_read_command))

        Temp_hex = optimal_temperature_current_setting['Temp_hex']
        write_command = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 02 {module} A6 {Temp_hex} A5 A5"  # 写入程序寻峰后的最佳电流
        QTimer.singleShot(3000, lambda: self.command_sender.send_order(write_command))
        read_command = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 21 {module} A6 A5 A5"  # 写入程序寻峰后的最佳电流
        QTimer.singleShot(4000, lambda: self.command_sender.send_order(read_command))

        temperature_celsius = self.temperature_from_little_endian(Temp_hex)
        QTimer.singleShot(6000, lambda: self.main_window.lineEdit_Temp.setText(f"{temperature_celsius:.2f}"))
        QTimer.singleShot(6000, lambda: self.main_window.update_log(f'当前的锁定波长输出功率对应的温控电流是：{temperature_celsius:.2f} °C \n'))  # 添加日志文件到UI界面

        # 在设置完最优电流之后开始监控功率比值
        QTimer.singleShot(8000, lambda: self.main_window.update_log(f'开启监控波长不间断锁定…………\n'))    # 添加日志文件到UI界面
        QTimer.singleShot(10000, lambda: self.monitor_power_ratio())

    @staticmethod
    def temperature_from_little_endian(hex_string):
        hex_string = hex_string.replace(' ', '')    # 去掉十六进制字符串中的空格
        # 将小端模式的十六进制字符串重新排列为正常模式（每两位字符作为一组，反转这些组）
        big_endian_hex = ''.join([hex_string[i:i + 2] for i in range(0, len(hex_string), 2)][::-1])
        integer_temperature = int(big_endian_hex, 16)   # 将十六进制字符串转换为整数
        temperature_celsius = (integer_temperature / 4096) * 40 + 30    # 反向计算温度值调整和缩放

        return temperature_celsius

    def monitor_power_ratio(self):
        if not self.is_running:  # 如果流程已经停止，直接返回
            return

        module = self.main_window.module.text()
        monitor_ratios = []
        self.threshold_warning = self.peak_power_ratio * 0.05  # 5%的阈值临近预警
        self.threshold_alert = self.peak_power_ratio * 0.10  # 10%的阈值警告
        # 更新阈值到对应的QLineEdit控件中
        self.main_window.lineEdit_threshold_warning.setText(f"{self.threshold_warning:.4f}")
        self.main_window.lineEdit_threshold_alert.setText(f"{self.threshold_alert:.4f}")

        # 读取功率信息 并 监控功率比值
        read_ddminfo_order = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 5A 25 {module} 60 A5 A5"
        self.command_sender.send_order(read_ddminfo_order)

        try:
            tx_power_local = float(self.main_window.lineEdit_11.text())  # 本地端模块的发射功率Tx_Power
            rx_power_local = float(self.main_window.lineEdit_13.text())  # 本端模块的接收功率Rx_Power
            temperature = float(self.main_window.lineEdit_Temp.text())

            Tx_diff_dBm = (10 * math.log10(tx_power_local / 10000)) - self.tx_power_first_dBm  # uw转dBm
            Actual_P0 = float(self.main_window.lineEdit_P0.text())
            Actual_P0_dBm = 10 * math.log10(Actual_P0 / 10000)  # uw转dBm，把实际功率的数值转为dBm

            P_in = Actual_P0_dBm + self.K * self.Temp_diff + Tx_diff_dBm  # 计算P_in，使用存储的Temp_diff，这个的目的就是用P0和每次的测量值表示实际的功率
            P_out = 10 * math.log10(rx_power_local / 10000)
        except ValueError:
            self.main_window.update_log("功率值读取失败，请检查功率输入")
            return

        if tx_power_local > 0:
            power_ratio = P_out / P_in
            # 存储比值
            monitor_ratio = {
                'Temperature': temperature,
                'Power_Ratio': power_ratio
            }
            self.data_saver.add_data_to_dataframe(monitor_ratio)  # 将单个字典添加到DataFrame中

            # 立即保存当前计算结果到 Excel
            file_path = 'D:/①硕士研究生_文件/15.Lightip/1.波长锁定&远程定标/波长锁定_相关程序/py-lzr/数据/Monitor_Ratio.xlsx'
            self.data_saver.save_data_to_excel(file_path)
            monitor_ratios.append(monitor_ratio)  # 同时将字典添加到列表，方便后续处理(如绘图等)

            print(f'当前计算的 Ratio 为: {power_ratio}')
            self.main_window.update_log(f"当前计算的 Ratio 为: {power_ratio}，与峰值差距为: {abs(self.peak_power_ratio - power_ratio)}")
        else:
            self.main_window.update_log("发射功率Tx_Power为零或负值，无法计算功率比")
            return

        # 检查比值是否在预设的阈值范围内
        if abs(self.peak_power_ratio - power_ratio) > self.threshold_warning:  # 5%
            if abs(self.peak_power_ratio - power_ratio) > self.threshold_alert:  # 10%
                print("超出阈值警告")
                self.main_window.update_log("超出阈值警告！！")
                self.main_window.update_log("调用温度电流调整算法…………\n")
                QTimer.singleShot(2000, lambda: self.temp_adjust_current_self.update_set_point_self(self.peak_power_ratio))
            else:
                print("阈值临近预警")
                self.main_window.update_log("阈值临近预警！！")
                QTimer.singleShot(2000, lambda: self.monitor_power_ratio())
        else:
            if self.is_running:
                self.monitor_power_ratio()
                QTimer.singleShot(2000, lambda: self.monitor_power_ratio())  # 未到警戒位，继续监控，2秒后再次执行，6000ms 是继 4000ms 后差值为 2000ms

    def plot_temperature_vs_ratio(self, temperatures, ratios):
        # 再次打印以确认比值数据的长度是否匹配
        print(f"Ratios length: {len(ratios)}")

        if len(temperatures) != len(ratios):
            self.main_window.update_log(f"温度和比值数据的长度不匹配！无法绘制散点图。")
            return

        # 定义拟合函数，例如二次多项式
        def poly_func(x, a, b, c):
            return a * x ** 2 + b * x + c

        try:
            # 打印输入数据以便调试
            print(f"Temperatures: {temperatures}")
            power_ratios = [r['Power_Ratio'] for r in ratios]    # 提取并打印 Power_Ratio 的数值
            print("Power_Ratios:", power_ratios)

            plt.scatter(temperatures, power_ratios, label='Data')  # 绘制温度与比值的散点图

            # 检查是否有足够的有效数据点
            if len(temperatures) < 3 or len(ratios) < 3:
                self.main_window.update_log("数据点不足，无法进行拟合")
                return

            # 过滤掉比值为零的点，因为这些点可能会导致拟合失败
            valid_data = [(t, r) for t, r in zip(temperatures, power_ratios) if r > 0]
            if len(valid_data) < 3:
                self.main_window.update_log("有效数据点不足，无法进行拟合")
                return

            temperatures, ratios = zip(*valid_data)

            popt, pcov = curve_fit(poly_func, temperatures, power_ratios)  # 最优拟合参数 popt 和协方差矩阵 pcov
            x_fit = np.linspace(min(temperatures), max(temperatures), 100)
            y_fit = poly_func(x_fit, *popt)
            plt.plot(x_fit, y_fit, 'r-', label=f'Fit: {popt[0]:.3e}x^2 + {popt[1]:.3e}x + {popt[2]:.3e}')
            # 打印拟合的函数表达式
            self.main_window.update_log(f'拟合函数表达式: {popt[0]:.3e}x^2 + {popt[1]:.3e}x + {popt[2]:.3e}')

            # 设置图像标签和标题
            plt.xlabel('Temperature (°C)')
            plt.ylabel('Power Ratio (P_out / P_in)')
            plt.title('Temperature vs Power Ratio')
            plt.legend()
            plt.show()  # 显示图像

        except ValueError as ve:
            self.main_window.update_log(f'ValueError: {str(ve)}')
        except RuntimeError as re:
            self.main_window.update_log(f'RuntimeError: {str(re)}')
        except Exception as e:
            self.main_window.update_log(f'曲线拟合失败: {str(e)}')

        # self.temp_adjust_current_self.update_set_point_self(max_power_ratio)  # 更新 Temp控制器 的 set_point,注意这里是为后面的调整准备的
        # 可以在这里添加额外的逻辑，比如更新UI显示等
