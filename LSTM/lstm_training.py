# ==============================================
# 1. 导入必要库
# ==============================================
import os
import sys
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, os.path.join(BASE_DIR, "protobuf_3_19"))
import numpy as np
import pandas as pd
import h5py
import matplotlib.pyplot as plt
from scipy import interpolate
from scipy.signal import savgol_filter
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix,
    precision_recall_fscore_support
)
from sklearn.utils.class_weight import compute_class_weight
import joblib
import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout, BatchNormalization
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint

# 设置随机种子（保证结果可复现）
np.random.seed(42)
tf.random.set_seed(42)

# 以当前脚本所在目录为基准，找到与 LSTM 同级的 Model 目录
MODEL_DIR = os.path.join(BASE_DIR, "Model")
BEST_MODEL_PATH = os.path.join(MODEL_DIR, "best_lstm_signal_model.h5")
SCALER_PATH = os.path.join(MODEL_DIR, "scaler.pkl")
os.makedirs(MODEL_DIR, exist_ok=True)

# ==============================================
# 2. 数据准备（模拟/加载真实数据）
# ==============================================
def signal_data_preparation(h5_path=None):
    """Load the saved HDF5 signals and return a dict matching simulate_signal_data."""
    if h5_path is None:
        h5_path = os.path.join(SCRIPT_DIR, "H5", "train_data.h5")

    with h5py.File(h5_path, 'r') as f:
        ts_data = f['ts_data'][:]
        labels = f['labels'][:]

    signal_dict = {}
    for signal_id, sample in enumerate(ts_data):
        signal_dict[signal_id] = (
            sample[:, 0].copy(),  # time steps
            int(labels[signal_id])
        )
    return signal_dict
signal_dict = signal_data_preparation()

# 方式2：加载真实数据（示例，根据你的数据格式调整）
# def load_real_signal_data(csv_path):
#     df = pd.read_csv(csv_path)
#     signal_dict = {}
#     for signal_id in df["signal_id"].unique():
#         signal_df = df[df["signal_id"] == signal_id]
#         time_seq = signal_df["time"].values
#         value_seq = signal_df["value"].values
#         label = signal_df["class_label"].iloc[0]
#         signal_dict[signal_id] = (time_seq, value_seq, label)
#     return signal_dict
# signal_dict = load_real_signal_data("your_signal_data.csv")

# 提取信号值序列和标签
signals = []  # 存储所有信号值序列
labels = []   # 存储所有标签
for _, (value_seq, label) in signal_dict.items():
    signals.append(value_seq)
    labels.append(label)
labels = np.array(labels)
NUM_CLASSES = len(np.unique(labels))

# ==============================================
# 3. 数据预处理（核心步骤）
# ==============================================
# --------------------------
# 3.1 缺失值填充
# --------------------------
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

signals_filled = [fill_missing_values(seq) for seq in signals]

# --------------------------
# 3.2 信号去噪（可选，平滑噪声）
# --------------------------
def denoise_signal(seq, window_length=5, polyorder=2):
    """SG滤波器去噪（避免窗口长度为偶数）"""
    if window_length % 2 == 0:
        window_length += 1
    return savgol_filter(seq, window_length, polyorder)

signals_denoised = [denoise_signal(seq) for seq in signals_filled]

# --------------------------
# 3.3 序列长度对齐（统一输入维度）
# --------------------------
# 计算所有信号长度的中位数作为目标长度（适配不同长度的信号）
signal_lengths = [len(seq) for seq in signals_denoised]
target_length = int(np.median(signal_lengths))  # 本示例中约80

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

signals_aligned = np.array([align_sequence(seq, target_length) for seq in signals_denoised])

# --------------------------
# 3.4 标准化（消除量纲影响）
# --------------------------
scaler = StandardScaler()
# 标准化：(样本数, 时间步) → 按列标准化（每个时间步的特征均值0，方差1）
signals_scaled = scaler.fit_transform(signals_aligned)
joblib.dump(scaler, SCALER_PATH)
print(f"标准化器已保存至：{SCALER_PATH}")

# ==============================================
# 4. 数据集划分（分层划分，保证类别平衡）
# ==============================================
# 划分训练集(70%)、验证集(10%)、测试集(20%)
X_train_val, X_test, y_train_val, y_test = train_test_split(
    signals_scaled, labels, test_size=0.2, random_state=42, stratify=labels
)
X_train, X_val, y_train, y_val = train_test_split(
    X_train_val, y_train_val, test_size=0.125, random_state=42, stratify=y_train_val
)


# 调整LSTM输入形状：(样本数, 时间步, 特征数) → 此处特征数=1（仅信号值）
X_train_lstm = X_train.reshape(X_train.shape[0], X_train.shape[1], 1)
X_val_lstm = X_val.reshape(X_val.shape[0], X_val.shape[1], 1)
X_test_lstm = X_test.reshape(X_test.shape[0], X_test.shape[1], 1)

print(f"训练集形状：{X_train_lstm.shape} (样本数, 时间步, 特征数)")
print(f"验证集形状：{X_val_lstm.shape}")
print(f"测试集形状：{X_test_lstm.shape}")

# ==============================================
# 5. 构建LSTM分类模型
# ==============================================
def build_lstm_model(input_shape, num_classes):
    """构建LSTM模型（可根据需求调整层数/神经元数）"""
    model = Sequential([
        # LSTM层1：捕捉时序依赖
        LSTM(256, input_shape=input_shape, return_sequences=True, kernel_regularizer=tf.keras.regularizers.l2(5e-4)),
        BatchNormalization(),  # 加速训练，防止过拟合
        Dropout(0.35),          # 随机失活，防止过拟合
        
        # LSTM层2：进一步提取时序特征
        LSTM(128, return_sequences=True, kernel_regularizer=tf.keras.regularizers.l2(1e-4)),
        BatchNormalization(),
        Dropout(0.3),     
        # LSTM层2：进一步提取时序特征
        LSTM(64, return_sequences=False, kernel_regularizer=tf.keras.regularizers.l2(1e-4)),
        BatchNormalization(),
        Dropout(0.25),  
        # 全连接层
        Dense(32, activation="relu"),
        Dropout(0.2),
        
        # 输出层：多分类用softmax
        Dense(num_classes, activation="softmax")
    ])
    
    # 编译模型
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=1e-4),
        loss="sparse_categorical_crossentropy",  # 使用Focal Loss自适应难易样本
        metrics=["accuracy"]
    )
    return model

# 初始化模型
input_shape = (target_length, 1)  # (时间步, 特征数)
model = build_lstm_model(input_shape, num_classes=NUM_CLASSES)
model.summary()  # 打印模型结构

# ==============================================
# 6. 模型训练（含早停、模型保存）
# ==============================================
# 回调函数：早停（防止过拟合）+ 保存最优模型
callbacks = [
    EarlyStopping(
        monitor="val_loss",    # 监控验证集损失
        patience=10,           # 10个epoch无提升则停止
        restore_best_weights=True,  # 恢复最优权重
        verbose=1
    ),
    ModelCheckpoint(
        filepath=BEST_MODEL_PATH,  # 保存路径
        monitor="val_accuracy",               # 监控验证集准确率
        save_best_only=True,                  # 只保存最优模型
        verbose=1
    )
]

# 训练模型
history = model.fit(
    X_train_lstm, y_train,
    validation_data=(X_val_lstm, y_val),
    epochs=100,               # 最大训练轮数
    batch_size=64,            # 批次大小（可根据显存调整）
    callbacks=callbacks,
    verbose=1
)

# ==============================================
# 7. 可视化训练过程
# ==============================================
def plot_training_history(history):
    """绘制训练/验证的准确率和损失曲线"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))
    
    # 准确率曲线
    ax1.plot(history.history["accuracy"], label="trainning Accuracy")
    ax1.plot(history.history["val_accuracy"], label="validation Accuracy")
    ax1.set_xlabel("Epoch")
    ax1.set_ylabel("Accuracy")
    ax1.set_title("trainning/validation Accuracy")
    ax1.legend()
    ax1.grid(True)
    
    # 损失曲线
    ax2.plot(history.history["loss"], label="training Loss")
    ax2.plot(history.history["val_loss"], label="validation Loss")
    ax2.set_xlabel("Epoch")
    ax2.set_ylabel("Loss")
    ax2.set_title("training/validation Loss")
    ax2.legend()
    ax2.grid(True)
    
    plt.tight_layout()
    plt.show()

plot_training_history(history)

# ==============================================
# 8. 模型评估（测试集）
# ==============================================
# 加载最优模型（可选，若训练中保存了）
best_model = tf.keras.models.load_model(BEST_MODEL_PATH)
saved_scaler = joblib.load(SCALER_PATH)

# 测试集预测
y_test_pred_prob = best_model.predict(X_test_lstm, verbose=0)
y_test_pred = np.argmax(y_test_pred_prob, axis=1)  # 概率→类别

# 1. 基础准确率
test_acc = accuracy_score(y_test, y_test_pred)
print(f"\n==================== 测试集评估结果 ====================")
print(f"测试集准确率：{test_acc:.4f}")

# 2. 分类报告（精确率、召回率、F1-score）
print("\n分类报告：")
print(classification_report(
    y_test, y_test_pred,
    target_names=["类别0", "类别1", "类别2"],
    digits=4
))

# 3. 宏平均F1（多分类核心指标）
precision, recall, f1, _ = precision_recall_fscore_support(
    y_test, y_test_pred, average="macro"
)
print(f"宏平均精确率：{precision:.4f}")
print(f"宏平均召回率：{recall:.4f}")
print(f"宏平均F1-score：{f1:.4f}")

# 4. 混淆矩阵可视化
def plot_confusion_matrix(y_true, y_pred, class_names):
    cm = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(8, 6))
    plt.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
    plt.title("混淆矩阵")
    plt.colorbar()
    tick_marks = np.arange(len(class_names))
    plt.xticks(tick_marks, class_names, rotation=45)
    plt.yticks(tick_marks, class_names)
    
    # 标注数值
    thresh = cm.max() / 2.
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            plt.text(j, i, format(cm[i, j], "d"),
                     ha="center", va="center",
                     color="white" if cm[i, j] > thresh else "black")
    
    plt.ylabel("真实类别")
    plt.xlabel("预测类别")
    plt.tight_layout()
    plt.show()

plot_confusion_matrix(y_test, y_test_pred, class_names=["类别0", "类别1", "类别2"])

# ==============================================
# 9. 单条信号预测（最终部署用）
# ==============================================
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
    # 调整LSTM输入形状, "类别3"
    lstm_input = scaled_seq.reshape(1, target_length, 1)
    # 预测
    pred_prob = model.predict(lstm_input, verbose=0)[0]
    pred_class = np.argmax(pred_prob)
    return pred_class, pred_prob

# 测试：随机选一条测试集信号预测
test_signal_idx = 100
raw_test_seq = signals[test_signal_idx]  # 原始信号值序列（含缺失值、长度不固定）
true_label = labels[test_signal_idx]
pred_class, pred_prob = predict_single_signal(
    raw_test_seq, saved_scaler, best_model, target_length
)

print(f"\n==================== 单条信号预测示例 ====================")
print(f"真实类别：{true_label}")
print(f"预测类别：{pred_class}")
print(f"各类别概率：类别0={pred_prob[0]:.4f}, 类别1={pred_prob[1]:.4f}, 类别2={pred_prob[2]:.4f}")