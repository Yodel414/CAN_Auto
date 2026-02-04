import os
import sys
from datetime import datetime
from io import BytesIO
from pathlib import Path

sys.path.insert(0, './protobuf_3_19')

import joblib
import matplotlib.pyplot as plt
import numpy as np
import tensorflow as tf
from matplotlib.ticker import MaxNLocator
from openpyxl import load_workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Font
from openpyxl.utils.cell import coordinate_from_string, column_index_from_string
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from scipy import interpolate
from scipy.signal import savgol_filter

from key_metrics import MetricItem
from case_construction import Case
ADAS_EPS_SHEET = 3
class ReportGenerator:
    MODEL_DIR = "Model"
    ASSET_PATH = "Assets"
    # existing_file = os.path.join(ASSET_PATH, "auto_ctrl_script.xlsx")
    REPORT_OUTPUT_DIR = os.environ.get("CASE_PLOT_DIR", os.path.join("output", "report"))
    BEST_MODEL_PATH = os.path.join(MODEL_DIR, "best_lstm_signal_model.h5")
    SCALER_PATH = os.path.join(MODEL_DIR, "scaler.pkl")
    best_model = tf.keras.models.load_model(BEST_MODEL_PATH)
    saved_scaler = joblib.load(SCALER_PATH)
    BATCH_SIZE = 500
    PLOT_OUTPUT_DIR = os.environ.get("CASE_PLOT_DIR", os.path.join("output", "critical_cases"))
    adas_eps_sheet_initial = False
    def manual_init(self, path):
        self.wb = load_workbook(path)
    def __init__(self, path):
        self.manual_init(path)
        self._ensure_directories()
        self.date_str = datetime.now().strftime("%Y%m%d")
        self.output_file = os.path.join(
            self.REPORT_OUTPUT_DIR, f"analysis_report_{self.date_str}.xlsx"
        )

    def _ensure_directories(self):
        os.makedirs(self.PLOT_OUTPUT_DIR, exist_ok=True)
        os.makedirs(self.REPORT_OUTPUT_DIR, exist_ok=True)
    
    def denoise_signal(self,seq, window_length=5, polyorder=2):
        """SG滤波器去噪（避免窗口长度为偶数）"""
        if window_length % 2 == 0:
            window_length += 1
        return savgol_filter(seq, window_length, polyorder)

    def align_sequence(self, seq, target_len):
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
        
    def fill_missing_values(self,seq):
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

    def predict_single_signal(self,raw_value_seq, scaler, model, target_length):
        """
        输入单条原始信号值序列，返回预测类别和概率
        :param raw_value_seq: 原始信号值序列（一维数组，可含缺失值、长度不固定）
        :param scaler: 训练好的标准化器
        :param model: 训练好的LSTM模型
        :param target_length: 序列目标长度
        :return: 预测类别（0/1/2）、各类别概率
        """
        # 预处理（与训练时一致）
        filled_seq = self.fill_missing_values(raw_value_seq)
        denoised_seq = self.denoise_signal(filled_seq)
        aligned_seq = self.align_sequence(denoised_seq, target_length)
        scaled_seq = scaler.transform(aligned_seq.reshape(1, -1))  # 标准化
        # 调整LSTM输入形状
        lstm_input = scaled_seq.reshape(1, target_length, 1)
        # 预测
        pred_prob = model.predict(lstm_input, verbose=0)[0]
        pred_class = np.argmax(pred_prob)
        return pred_class, pred_prob


    def _prepare_segment_data(self, metric):
        segment_start = metric.start
        segment_end = metric.terminate
        segment_samples = np.arange(segment_start, segment_end)
        segment_time = (segment_samples - segment_start) * 0.01
        segment_target = np.array(metric.target[segment_start:segment_end])
        segment_real = np.array(metric.response[segment_start:segment_end])
        return segment_start, segment_end, segment_time, segment_target, segment_real

    def _annotate_tdl(self, ax, segment_time, segment_target, segment_real, metric):
        tdl_value = metric.tdl
        tdl_idx1 = max(0, min(metric.TDL_index1, len(segment_time) - 1))
        tdl_idx2 = max(0, min(metric.TDL_index2, len(segment_time) - 1))
        total_length  = 0.01 * (len(segment_time) - 1)
        left_idx, right_idx = min(tdl_idx1, tdl_idx2), max(tdl_idx1, tdl_idx2)
        combined = np.concatenate([segment_target, segment_real])
        span = combined.max() - combined.min()
        padding = span * 0.15 if span > 0 else 0.1
        arrow_y = combined.min() - padding * 1.5
        # TDL
        arrow_x1 = segment_time[left_idx]
        arrow_x2 = segment_time[right_idx]
        ax.annotate(
            "",
            xy=(arrow_x2, arrow_y),
            xytext=(arrow_x1, arrow_y),
            arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
        )
        ax.text(
            (arrow_x1 + arrow_x2) / 2,
            arrow_y - padding * 0.2,
            f"TDL={tdl_value:.6f}ms",
            ha='center',
            va='top',
            fontweight='bold',
        )
        top_y = combined.max() + padding
        ax.vlines(
            [arrow_x1, arrow_x2],
            ymin=arrow_y,
            ymax=top_y,
            linestyles='--',
            colors='cyan',
            linewidth=1,
        )
        # Td_Fol
        arrow_x1 = segment_time[metric.tdl_fol_index1] + metric.td_fol_relative_t
        arrow_x2 = segment_time[metric.tdl_fol_index2]
        arrow_y2 = metric.tdl_fol_y_ref
        ax.annotate(
            "",
            xy=(arrow_x2, arrow_y2),
            xytext=(arrow_x1, arrow_y2),
            arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
        )
        ax.text(
            (arrow_x1 + arrow_x2) / 2,
            arrow_y2 - padding * 0.2,
            f"TD_FOL={metric.Td_FOL:.6f}ms",
            ha='center',
            va='top',
            fontweight='bold',
        )
        top_y = combined.max() + padding
        ax.vlines(
            [arrow_x1, arrow_x2],
            ymin=arrow_y2,
            ymax=top_y,
            linestyles='--',
            colors='gray',
            linewidth=1,
        )
        # OverShoot
        arrow_x1 = 0.2 * total_length
        vertical_1 = metric.target_max_top
        vertical_2 = metric.response_max_top
        lower, upper = min(vertical_1, vertical_2), max(vertical_1, vertical_2)
        
        ax.annotate(
            "",
            xy=(arrow_x1, lower),
            xytext=(arrow_x1, upper),
            arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
        )
        ax.text(
            arrow_x1,
            upper + metric.Over_Shoot_top,
            f"OverShoot_top={metric.Over_Shoot_top:.4f}deg",
            ha='center',
            va='top',
            fontweight='bold',
        )
        # 终点水平线
        ax.plot([0, segment_time[-1]], 
                [lower, lower], 
                '-', color='gray', lw=1)
    
        ax.plot([0, segment_time[-1]],
                [upper, upper], 
                '-', color='gray', lw=1)
        # OverShoot_bottom
        arrow_x1 = 0.8 * total_length
        vertical_1 = metric.target_max_bottom
        vertical_2 = metric.response_max_bottom
        lower, upper = min(vertical_1, vertical_2), max(vertical_1, vertical_2)
        
        ax.annotate(
            "",
            xy=(arrow_x1, lower),
            xytext=(arrow_x1, upper),
            arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
        )
        ax.text(
            arrow_x1,
            upper + metric.Over_Shoot_bottom,
            f"OverShoot_bottom={metric.Over_Shoot_bottom:.4f}deg",
            ha='center',
            va='top',
            fontweight='bold',
        )
        ax.plot([0, segment_time[-1]], 
                [lower, lower], 
                '-', color='gray', lw=1)
        
        # 终点水平线
        ax.plot([0, segment_time[-1]],
                [upper, upper], 
                '-', color='gray', lw=1)
        # ESS_Thr   
        if metric.ESS_Thr_top >=100.0:
            arrow_x1 = segment_time[metric.ess_thr_index_top]
            arrow_x2 = segment_time[metric.ess_thr_settle_index_top]
            arrow_y2 = 0.3*metric.target_max_top
            ax.annotate(
                "",
                xy=(arrow_x2, arrow_y2),
                xytext=(arrow_x1, arrow_y2),
                arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
            )
            ax.text(
                (arrow_x1 + arrow_x2) / 2,
                arrow_y2 - padding * 0.2,
                f"ESS_Thr={metric.ESS_Thr_top:.6f}ms",
                ha='center',
                va='top',
                fontweight='bold',
            )
            top_y = metric.target_max_top + abs(10 * metric.Over_Shoot_top)
            ax.vlines(
                [arrow_x1, arrow_x2],
                ymin=arrow_y2,
                ymax=top_y,
                linestyles='--',
                colors='gray',
                linewidth=1,
            )
        if metric.ESS_Thr_bottom >=100.0:
            arrow_x1 = segment_time[metric.ess_thr_index_bottom]
            arrow_x2 = segment_time[metric.ess_thr_settle_index_bottom]
            arrow_y2 = 1.2*metric.target_max_bottom
            ax.annotate(
                "",
                xy=(arrow_x2, arrow_y2),
                xytext=(arrow_x1, arrow_y2),
                arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
            )
            ax.text(
                (arrow_x1 + arrow_x2) / 2,
                arrow_y2 - padding * 0.2,
                f"ESS_Thr={metric.ESS_Thr_bottom:.6f}ms",
                ha='center',
                va='top',
                fontweight='bold',
            )
            top_y = metric.target_max_bottom + abs(10 * metric.Over_Shoot_bottom)
            ax.vlines(
                [arrow_x1, arrow_x2],
                ymin=arrow_y2,
                ymax=top_y,
                linestyles='--',
                colors='gray',
                linewidth=1,
            )

    def generate_output(self,case_instance:Case,png_name,metric):
        segment_start, segment_end, segment_time, segment_target, segment_real = self._prepare_segment_data(metric)
        fig, ax = plt.subplots(figsize=(14, 7))
        ax.plot(segment_time, segment_target, label="Target steering angle", color="C0", linewidth=2)
        ax.plot(segment_time, segment_real, label="Actual steering angle", color="C1", linewidth=1.5)
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Steering angle value (deg)")
        ax.set_title(f"Critical window classification (Index: {png_name})")
        ax.grid(True, linestyle="--", linewidth=0.8, alpha=1.0)
        ax.set_facecolor("#f4f6fb")
        ax.xaxis.set_major_locator(MaxNLocator(6))
        legend = ax.legend(loc="best", frameon=True)
        legend.set_title("Signal trace")
        ax.text(
            0.01,
            0.95,
            f"source: {png_name}",
            transform=ax.transAxes,
            fontsize=9,
            color="#2f4f4f",
            bbox=dict(facecolor="white", alpha=0.8, edgecolor="none"),
        )
        self._annotate_tdl(ax, segment_time, segment_target, segment_real, metric)
        fig.tight_layout()
        file_name = f"{png_name}_start{segment_start}_end{segment_end}.png"
        save_path = os.path.join(self.PLOT_OUTPUT_DIR, file_name)
        fig.savefig(save_path, dpi=150)
        img_stream = BytesIO()
        fig.savefig(img_stream, format='png', dpi=100, bbox_inches='tight')
        plt.close(fig)
        self.InsertIntoExcel(img_stream,case_instance,metric)

    def InsertIntoExcel(self,img_stream,case_instance:Case,metric):
        img_stream.seek(0)
        img = Image(img_stream)
        if case_instance.sheet_index == 3:
            self.create_adas_eps_sheet(img,metric,case_instance)
        else:
            pass
        
    # ------------------------------------------------------------------
    # Detection helpers
    # ------------------------------------------------------------------
    def _extract_series(self, series):
        target_angle = series[0]['ADAS_PinionAgReq']
        real_angle = series[0]['SteerWhlAg']
        target_angle_list = [item['value'] for item in target_angle]
        real_angle_list = [item['value'] for item in real_angle]
        target_time_list = [item['timestamp'] for item in target_angle]
        real_time_list = [item['timestamp'] for item in real_angle]
        return target_angle_list, real_angle_list, target_time_list, real_time_list

    def _classify_windows(self, target_angle_list):
        last_class = -1
        result = []
        min_confidence = 0.5
        for start in range(0, len(target_angle_list), 100):
            end = start + self.BATCH_SIZE
            if end > len(target_angle_list):
                break
            case = target_angle_list[start:end]
            raw_seq = np.array(case)
            if len(np.unique(raw_seq)) < 5:
                continue
            pred_class, pred_prob = self.predict_single_signal(
                raw_seq, self.saved_scaler, self.best_model, self.BATCH_SIZE
            )
            if max(pred_prob) < min_confidence:
                pred_class = 0
            if pred_class != 0:
                if pred_class != last_class:
                    if last_class + pred_class == 3: #上一帧为1，当前为2或者上一帧为2，当前为1
                        result[-1]['end'] = end
                    else:                           #上一帧为0，当前为1或2
                        if len(result) >0 and abs(result[-1]['end'] -end) <= 200:
                            result[-1]["end"] = end 
                        result.append({
                            'class': pred_class,
                            'end': end,
                            'start': start,
                        })
                else:                                #与上一帧类别相同，更新结束位置
                    result[-1]['end'] = end
            last_class = pred_class
        return result

    def _calculate_segment_bounds(self, item, target_angle_list):
        arr = np.array(target_angle_list[item['start']:item['end']])
        nonzero_indices = np.nonzero(arr)[0]
        if len(nonzero_indices) == 0:
            return item['start'], item['end']
        begin_offset = nonzero_indices[1] if len(nonzero_indices) > 1 else nonzero_indices[0]
        end_offset = nonzero_indices[-2] if len(nonzero_indices) > 1 else nonzero_indices[-1]
        first_index = max(begin_offset + item['start'] - 100, 0)
        last_index = min(end_offset + item['start'] + 100, len(target_angle_list))
        return first_index, last_index

    def CriticalAreaDetection(self, series, case_instance: Case):
        blf_path = Path(case_instance.name)
        png_name = os.path.splitext(blf_path.name)[-2]
        test_type_int = int(case_instance.lonlat_type)
        case_item = case_instance.case_item
        if test_type_int == 1:
            (
                target_angle_list,
                real_angle_list,
                target_time_list,
                real_time_list,
            ) = self._extract_series(series)
            metric = MetricItem(
                target_angle_list,
                real_angle_list,
                target_time_list,
                real_time_list,
            )
            result = self._classify_windows(target_angle_list)
            for item in result:
                temp_start = item['start']
                temp_end = item['end']
                if temp_end - temp_start >= 2000:
                    continue
                first_index, last_index = self._calculate_segment_bounds(item, target_angle_list)
                metric.update(first_index, last_index, test_type_int, case_item)
                self.generate_output(case_instance,png_name,metric)
                break
        elif test_type_int == 2:
            pass


    def create_adas_eps_sheet(self,img,metric,case_instance:Case):
        ws = self.wb["ADAS_EPS"]
        image_place = 'L' + str(case_instance.row_num)
        img.width, img.height = 550, 200
        col_letter, row_number = coordinate_from_string(image_place)
        col_index_zero = column_index_from_string(col_letter) - 1

        col_dim = ws.column_dimensions[col_letter]
        row_dim = ws.row_dimensions[row_number]

        # Approximate px conversion: excel col width chars→px(~7px/char), row height pt→px(96/72)
        cell_width_px = int((col_dim.width if col_dim.width else 8.43) * 7)
        cell_height_px = int((row_dim.height if row_dim.height else 15) * 96 / 72)

        col_off_px = max((cell_width_px - img.width) // 2, 0)
        row_off_px = max((cell_height_px - img.height) // 2, 0)

        EMU_PER_PIXEL = 9525
        img.anchor = OneCellAnchor(
            _from=AnchorMarker(
                col=col_index_zero,
                colOff=col_off_px * EMU_PER_PIXEL,
                row=row_number - 1,
                rowOff=row_off_px * EMU_PER_PIXEL,
            ),
            ext=XDRPositiveSize2D(
                img.width * EMU_PER_PIXEL,
                img.height * EMU_PER_PIXEL,
            ),
        )

        ws.add_image(img)

        value = [
            f"{metric.tdl:.6f}ms",
            f"{metric.Td_FOL:.6f}ms",
            f"{metric.ESS_FOL:.6f}ms",
            f"top:{metric.Over_Shoot_top:.6f}deg\nbottom:{metric.Over_Shoot_bottom:.6f}deg",
            f"top:{metric.ESS_Thr_top:.6f}ms\nbottom:{metric.ESS_Thr_bottom:.6f}ms",
            f"top:{metric.ESS_top:.6f}deg\nbottom:{metric.ESS_bottom:.6f}deg",
        ]
        value_font = Font(size=11)
        value_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        for column, val in enumerate(value, start=6):
            cell = ws.cell(row=case_instance.row_num, column=column, value=val)
            cell.font = value_font
            cell.alignment = value_alignment

