# 引入必要的库
import numpy as np

# 定义全局变量和初始化参数
INITIAL_CURRENT = [30, 30, 30]  # 初始电流值 [LD1, LD2, LD3]
STEP_SIZE = 0.2  # 步进值
MAX_ITERATIONS = 100  # 最大迭代次数


def write_current_to_module(ld1, ld2, ld3):  # 写入电流值到模块寄存器的函数
    print(f"Setting current to LD1={ld1}, LD2={ld2}, LD3={ld3}")


def read_power():  # 读取功率值的函数
    P_in = np.random.random()  # 本地功率
    P_out = np.random.random()  # 远端功率
    return P_in, P_out


def calculate_ratio(P_in, P_out):  # 计算功率比值的函数
    if P_in == 0:
        return 0
    return P_out / P_in


def find_channel_peak(ld1, ld2, ld3, step_size):  # 寻找信道峰值的函数
    ratio = []
    current = [ld1, ld2, ld3]

    for i in range(3):  # 初始三次循环
        write_current_to_module(*current)
        P_in, P_out = read_power()
        ratio.append(calculate_ratio(P_in, P_out))
        current[1] += step_size

    if ratio[1] > ratio[0] and ratio[2] > ratio[1]:  # 确定调整方向
        direction = 1
    elif ratio[1] < ratio[0] and ratio[2] < ratio[1]:
        direction = -1
    else:
        return None

    while True:  # 持续调整直到找到峰值
        current[1] += direction * step_size
        write_current_to_module(*current)
        P_in, P_out = read_power()
        new_ratio = calculate_ratio(P_in, P_out)
        if new_ratio < ratio[-1]:
            break
        ratio.append(new_ratio)
    return current[1] - direction * step_size


def calibrate_wavelength():  # 主定标函数
    ld1, ld2, ld3 = INITIAL_CURRENT
    # LD2的迭代
    while ld2 < 100:
        peak_ld2 = find_channel_peak(ld1, ld2, ld3, STEP_SIZE)
        if peak_ld2 is not None:
            print(f"Found peak at LD2 = {peak_ld2}")
            ld2 = peak_ld2 + STEP_SIZE * (peak_ld2 - INITIAL_CURRENT[1]) / abs(peak_ld2 - INITIAL_CURRENT[1])
        else:
            ld2 += STEP_SIZE
    ld2 = INITIAL_CURRENT[1]

    # LD3的迭代
    while ld3 < 100:
        peak_ld3 = find_channel_peak(ld1, ld2, ld3, STEP_SIZE)
        if peak_ld3 is not None:
            print(f"Found peak at LD3 = {peak_ld3}")
            ld3 = peak_ld3 + STEP_SIZE * (peak_ld3 - INITIAL_CURRENT[2]) / abs(peak_ld3 - INITIAL_CURRENT[2])
        else:
            ld3 += STEP_SIZE


if __name__ == "__main__":
    calibrate_wavelength()
