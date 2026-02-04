import sys
import os
proto_path = os.path.dirname(os.path.abspath(__file__)) + '/protobuf_3_19'
sys.path.insert(0, proto_path)
import joblib

import tensorflow as tf
import matplotlib.pyplot as plt
import numpy as np
from scipy import interpolate
from scipy.signal import savgol_filter
from sklearn.preprocessing import StandardScaler
from key_metrics import MetricItem

import json
# best_model = tf.keras.models.load_model("Model/best_lstm_signal_model.h5")
MODEL_DIR = "Model"
BEST_MODEL_PATH = os.path.join(MODEL_DIR,"best_lstm_signal_model.h5")
SCALER_PATH = os.path.join(MODEL_DIR,"scaler.pkl")
def denoise_signal(seq, window_length=5, polyorder=2):
    """SG滤波器去噪（避免窗口长度为偶数）"""
    if window_length % 2 == 0:
        window_length += 1
    return savgol_filter(seq, window_length, polyorder)

def align_sequence(seq, target_len):
    """截断/填充序列到目标长度"""
    seq_len = len(seq)
    if seq_len > target_len:
        # 截断：取中间部分（保留信号核心特征）
        start = (seq_len - target_len) // 2
        return seq[start:start+target_len]
    elif seq_len < target_len:
        # 填充：用序列均值填充（避免引入0值噪声）
        pad_len = target_len - seq_len
        pad_val = np.mean(seq)
        return np.pad(seq, (0, pad_len), mode="constant", constant_values=pad_val)
    else:
        return seq
    
def fill_missing_values(seq):
    """插值填充缺失值（线性插值，保留时序趋势）"""
    if not np.isnan(seq).any():
        return seq
    # 非缺失值的索引和值
    non_nan_idx = np.where(~np.isnan(seq))[0]
    non_nan_vals = seq[non_nan_idx]
    # 插值函数（外推填充首尾缺失值）
    f = interpolate.interp1d(non_nan_idx, non_nan_vals, kind="linear", fill_value="extrapolate")
    filled_seq = f(np.arange(len(seq)))
    return filled_seq

def predict_single_signal(raw_value_seq, scaler, model, target_length):
    """
    输入单条原始信号值序列，返回预测类别和概率
    :param raw_value_seq: 原始信号值序列（一维数组，可含缺失值、长度不固定）
    :param scaler: 训练好的标准化器
    :param model: 训练好的LSTM模型
    :param target_length: 序列目标长度
    :return: 预测类别（0/1/2）、各类别概率
    """
    # 预处理（与训练时一致）
    filled_seq = fill_missing_values(raw_value_seq)
    denoised_seq = denoise_signal(filled_seq)
    aligned_seq = align_sequence(denoised_seq, target_length)
    scaled_seq = scaler.transform(aligned_seq.reshape(1, -1))  # 标准化
    # 调整LSTM输入形状
    lstm_input = scaled_seq.reshape(1, target_length, 1)
    # 预测
    pred_prob = model.predict(lstm_input, verbose=0)[0]
    pred_class = np.argmax(pred_prob)
    return pred_class, pred_prob
if __name__ == "__main__":
    with open('JSON/bq.json') as f:
        series = json.load(f)
        target_angle = series["0"]['ADAS_PinionAgReq']
        real_angle = series["0"]['SteerWhlAg']
        target_angle_list = [item['value'] for item in target_angle]
        real_angle_list = [item['value'] for item in real_angle]
        target_time_list = [item['timestamp'] for item in target_angle]
        real_time_list = [item['timestamp'] for item in real_angle]

    best_model = tf.keras.models.load_model(BEST_MODEL_PATH)
    saved_scaler = joblib.load(SCALER_PATH)
    last_seq = None
    last_class = -1
    last_prob = 0
    result = []
    index = 0
    min_confidence = 0.5
    plt.plot(target_angle_list)
    plt.plot(real_angle_list)
    plt.show()
    metric = MetricItem(target_angle_list,real_angle_list,target_time_list,real_time_list)
    for start in range(0, len(target_angle_list), 100):
        end = start + 500
        if end > len(target_angle_list):
            break
        case = target_angle_list[start:end]
        raw_seq = np.array(case)
        if len(np.unique(raw_seq)) <5 :
            continue
        pred_class, pred_prob = predict_single_signal(
            raw_seq, saved_scaler, best_model, 500
        )
        if max(pred_prob) < min_confidence:
            pred_class = 0
        if pred_class != 0:
            if pred_class != last_class:
                if last_class + pred_class == 3: #上一帧为1，当前为2或者上一帧为2，当前为1
                    result[-1]["end"] = end
                else:                            #上一帧为0，当前为1或2
                    if len(result) >0 and abs(result[-1]['end'] -end) <=200:
                        result[-1]["end"] = end 
                    else:
                        result.append({
                            "class": pred_class,
                            "end": end,
                            "start": start
                        })
            else:                                #与上一帧类别相同，更新结束位置
                result[-1]["end"] = end
        
        last_class = pred_class   

    index = 0
    for item in result:
        if item['end'] - item['start'] >= 2000:
            continue
        # arr = np.array(target_angle_list[item['start']:item['end']])
        temp_end = item['end']
        temp_start = item['start']
        arr = np.array(target_angle_list[temp_start:item['end']])
        nonzero_indices = np.nonzero(arr)[0]
        if len(nonzero_indices) == 0:
            first_index = item['start']
            last_index = item['end']
        else:
            first_index = max(nonzero_indices[1] + item['start'] - 100, 0)
            last_index = min(nonzero_indices[-2] + temp_start + 100, len(target_angle_list))
        plt.plot(target_angle_list[first_index:last_index], label='Target Angle')
        plt.plot(real_angle_list[first_index:last_index], label='Real Angle')
        plt.show()
        # if index == 0:
        #     index = index + 1
        #     continue
        # index = index + 1
        metric.update(first_index,last_index,2,'Sine')
        metric.CalculateTDL()
        print("TDL:",metric.tdl)
        # metric.CalculateTD_FOL()