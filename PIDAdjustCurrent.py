"""
配合 PowerMoniter.py 实现电流的调控，从而达到波长的稳定
"""


class PIDAdjustCurrent:
    def __init__(self, main_window):
        self.main_window = main_window
        self.kp = None  # 比例系数
        self.ki = None  # 积分系数
        self.kd = None  # 微分系数
        self.set_point = None

        self.integral = 0  # 积分项
        self.prev_error = 0  # 上一次的误差

    def update_set_point(self, new_set_point):
        self.set_point = new_set_point  # 目标比值（峰值比值）

    def update_pid_coefficients(self):
        try:
            self.kp = float(self.main_window.lineEdit_kp.text())  # 比例系数
            self.ki = float(self.main_window.lineEdit_ki.text())  # 积分系数
            self.kd = float(self.main_window.lineEdit_kd.text())  # 微分系数
        except ValueError:
            print("Invalid PID coefficients. Please enter valid numbers.")

    def update(self, current_value):
        self.update_pid_coefficients()

        error = self.set_point - current_value  # 计算误差
        self.integral += error  # 更新积分项
        derivative = error - self.prev_error  # 计算微分项
        self.prev_error = error  # 更新上一次的误差

        # 计算PID输出
        output = self.kp * error + self.ki * self.integral + self.kd * derivative
        return output

    def apply_adjustment(self, power_monitor, ld2_current, ld3_current, output):
        module = self.main_window.module.text()
        # 根据PID输出计算新的电流值
        new_ld2 = ld2_current + output
        new_ld3 = ld3_current + output  # 根据实际情况调整
        # new_ld3 = ld3_current - 0.5 * output  # 假设ld3的调整与ld2有所不同

        # 发送新的电流值
        command = f"AA 55 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 A5 04 {module} AA {new_ld2} {new_ld3} A5 A5"
        power_monitor.send_order(command)

        # 继续监控功率比值
        power_monitor.monitor_power_ratio()
