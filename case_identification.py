import os
import sys
import figure_plot
from datetime import datetime
from io import BytesIO
from pathlib import Path
from tool import AlignSignal
sys.path.insert(0, './protobuf_3_19')

# import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
# import tensorflow as tf
from matplotlib.ticker import MaxNLocator
from openpyxl import load_workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Font
from openpyxl.utils.cell import coordinate_from_string, column_index_from_string
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
# from scipy import interpolate
# from scipy.signal import savgol_filter

from key_metrics import MetricItem
from case_construction import Case
ADAS_EPS_SHEET = 3
class ReportGenerator:
    MODEL_DIR = "Model"
    ASSET_PATH = "Assets"
    # existing_file = os.path.join(ASSET_PATH, "auto_ctrl_script.xlsx")
    REPORT_OUTPUT_DIR = os.environ.get("CASE_PLOT_DIR", os.path.join("output", "report"))
    # BEST_MODEL_PATH = os.path.join(MODEL_DIR, "best_lstm_signal_model.h5")
    # SCALER_PATH = os.path.join(MODEL_DIR, "scaler.pkl")
    # best_model = tf.keras.models.load_model(BEST_MODEL_PATH)
    # saved_scaler = joblib.load(SCALER_PATH)
    # BATCH_SIZE = 500
    PLOT_OUTPUT_DIR = os.environ.get("CASE_PLOT_DIR", os.path.join("output", "critical_cases"))
    adas_eps_sheet_initial = False
    font_color = ['FF0000','000000']
    def manual_init(self, path):
        self.wb = load_workbook(path)
    def __init__(self, path):
        self.valid_sheet_and_row = ['Cover','version','Performance']
        self.manual_init(path)
        self._ensure_directories()
        self.date_str = datetime.now().strftime("%Y%m%d")
        self.output_file = os.path.join(
            self.REPORT_OUTPUT_DIR, f"analysis_report_{self.date_str}.xlsx"
        )

    def _ensure_directories(self):
        os.makedirs(self.PLOT_OUTPUT_DIR, exist_ok=True)
        os.makedirs(self.REPORT_OUTPUT_DIR, exist_ok=True)
    def data_cleaning(self, seq):
        arr = np.array(seq, dtype=float)
        diff_threshold = 100
        # 在清洗后的序列上捕捉上升沿/下降沿（使用相同 diff 阈值）
        if arr.size > 1:
            diff = np.diff(arr)
            rising = np.nonzero(diff > diff_threshold)
            falling = np.nonzero(diff < -diff_threshold)  
        return rising, falling

    def generate_output(self,case_instance:Case,png_name,metric):
        if case_instance.lonlat_type == 1:
            img_stream = figure_plot.eps_plot(metric, png_name)
        if case_instance.lonlat_type == 2:
            img_stream = figure_plot.acc_plot(metric, png_name)
        self.InsertIntoExcel(img_stream,case_instance,metric)

    def InsertIntoExcel(self,img_stream,case_instance:Case,metric):
        img_stream.seek(0)
        img = Image(img_stream)
        img.width, img.height = 550, 200
        if case_instance.sheet_index == 3:
            if 'ADAS_EPS' not in self.valid_sheet_and_row:
                self.valid_sheet_and_row.append('ADAS_EPS')
            self.create_adas_eps_sheet(img,metric,case_instance)
        elif case_instance.sheet_index == 5:
            if 'ADAS_BRK' not in self.valid_sheet_and_row:
                self.valid_sheet_and_row.append('ADAS_BRK')
            self.create_adas_brk_sheet(img,metric,case_instance)
        elif case_instance.sheet_index == 6:
            if 'ADAS_ACC' not in self.valid_sheet_and_row:
                self.valid_sheet_and_row.append('ADAS_ACC')
            self.create_adas_acc_sheet(img,metric,case_instance)
        elif case_instance.sheet_index == 9:
            if 'AVP_ACC' not in self.valid_sheet_and_row:
                self.valid_sheet_and_row.append('AVP_ACC')
            self.create_apa_acc_sheet(img,metric,case_instance)
        
    def CriticalAreaDetection(self, series, case_instance: Case,header):
        blf_path = Path(case_instance.name)
        png_name = os.path.splitext(blf_path.name)[-2]
        test_type_int = int(case_instance.lonlat_type)
        if test_type_int == 1:
            target_angle = series[0][header[0]]
            real_angle = series[0][header[1]]
            target_angle_list = [item['value'] for item in target_angle]
            real_angle_list = [item['value'] for item in real_angle]
            target_time_list = [item['timestamp'] for item in target_angle]
            real_time_list = [item['timestamp'] for item in real_angle]
            metric = MetricItem(
                target_angle_list,
                real_angle_list,
                target_time_list,
                real_time_list,
            )
            metric.update(0, len(target_angle_list), case_instance)
            self.generate_output(case_instance,png_name,metric)
        elif test_type_int == 2:
            target_Tg = series[0][header[0]]
            real_Mot = series[0][header[1]]       
            target_Tg_list,real_Mot_list,target_time_list,real_time_list = AlignSignal(target_Tg,real_Mot)
            # target_Tg_list = [item['value'] for item in target_Tg]
            # real_Mot_list = [item['value'] for item in real_Mot]
            # target_time_list = [item['timestamp'] for item in target_Tg]
            # real_time_list = [item['timestamp'] for item in real_Mot]
            rising, falling = self.data_cleaning(target_Tg_list)
            if rising[0].size > 0:
                start_idx = rising[0][0] + 1
            else:
                start_idx = 0
            if falling[0].size > 0:
                end_idx = falling[0][0] + 1
            else:
                end_idx = min(len(target_Tg_list), len(real_Mot_list))
            # start_idx = 0
            # end_idx = -1
            metric = MetricItem(
                target_Tg_list,
                real_Mot_list,
                target_time_list,
                real_time_list,
            )
            # plt.plot(target_time_list[start_idx:end_idx], target_Tg_list[start_idx:end_idx], label='Target Tg')
            # plt.plot(real_time_list[start_idx:end_idx], real_Mot_list[start_idx:end_idx], label='Real Mot')
            # plt.legend()
            # plt.title('Target vs Real Mot')
            # plt.xlabel('Time')
            # plt.ylabel('Mot')
            # plt.grid()
            # plt.show()
            terminate_length = min(len(target_Tg_list), len(real_Mot_list), end_idx)
            metric.update(start_idx, terminate_length, case_instance)
            self.generate_output(case_instance,png_name,metric)


    def create_adas_eps_sheet(self,img,metric,case_instance:Case):
        ws = self.wb["ADAS_EPS"]
        image_place = 'L' + str(case_instance.row_num)
        # img.width, img.height = 550, 200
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
        header = case_instance.header
        for col_idx, test_case in enumerate(header, start=1):
                ws.cell(row=case_instance.row_num, column=col_idx, value=test_case)

        value = [
            f"{metric.tdl:.6f}ms",
            f"{metric.Td_FOL:.6f}ms",
            f"{metric.ESS_FOL:.6f}ms",
            f"top:{metric.Over_Shoot_top:.6f}deg\nbottom:{metric.Over_Shoot_bottom:.6f}deg",
            f"top:{metric.ESS_Thr_top:.6f}ms\nbottom:{metric.ESS_Thr_bottom:.6f}ms",
            f"top:{metric.ESS_top:.6f}deg\nbottom:{metric.ESS_bottom:.6f}deg",
        ]
        indicator_list = metric.indicator_list
        value_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        for column, val in enumerate(value, start=6):
            cell = ws.cell(row=case_instance.row_num, column=column, value=val)
            cell.font = Font(size=11,color = self.font_color[int(indicator_list[column - 6])])
            cell.alignment = value_alignment
    def create_adas_brk_sheet(self,img,metric,case_instance:Case):
        ws = self.wb["ADAS_BRK"]
        image_place = 'J' + str(case_instance.row_num)
        # img.width, img.height = 550, 200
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
        header = case_instance.header
        for col_idx, test_case in enumerate(header, start=1):
                ws.cell(row=case_instance.row_num, column=col_idx, value=test_case)

        value = [
            f"{metric.tdl:.6f}ms",
            f"{metric.Td_FOL:.6f}ms",
            f"top:{metric.Over_Shoot_top:.6f}N·M\nbottom:{metric.Over_Shoot_bottom:.6f}N·M",
            f"{metric.ESS_Thr:.6f}N·M"
        ]
        indicator_list = [metric.indicator_list[i] for i in [0, 1, 3, 4]]
        value_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        for column, val in enumerate(value, start=6):
            cell = ws.cell(row=case_instance.row_num, column=column, value=val)
            cell.font = Font(size=11,color = self.font_color[int(indicator_list[column - 6])])
            cell.alignment = value_alignment
            
    def create_adas_acc_sheet(self,img,metric,case_instance:Case):
        ws = self.wb["ADAS_ACC"]
        image_place = 'J' + str(case_instance.row_num)
        # img.width, img.height = 550, 200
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
        header = case_instance.header
        for col_idx, test_case in enumerate(header, start=1):
                ws.cell(row=case_instance.row_num, column=col_idx, value=test_case)
        indicator_list = [metric.indicator_list[i] for i in [0, 1, 3, 4]]
        value = [
            f"{metric.tdl:.6f}ms",
            f"{metric.Td_FOL:.6f}ms",
            f"top:{metric.Over_Shoot_top:.6f}N·M\nbottom:{metric.Over_Shoot_bottom:.6f}N·M",
            f"{metric.ESS_Thr:.6f}N·M"
        ]
        value_font = Font(size=11)
        value_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        for column, val in enumerate(value, start=6):
            cell = ws.cell(row=case_instance.row_num, column=column, value=val)
            cell.font = Font(size=11,color = self.font_color[int(indicator_list[column - 6])])
            cell.alignment = value_alignment
            
    def create_apa_acc_sheet(self,img,metric,case_instance:Case):
        ws = self.wb["AVP_ACC"]
        image_place = 'K' + str(case_instance.row_num)
        # img.width, img.height = 550, 200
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
        header = case_instance.header
        for col_idx, test_case in enumerate(header, start=1):
                ws.cell(row=case_instance.row_num, column=col_idx, value=test_case)
        indicator_list = [metric.indicator_list[i] for i in [0, 1, 2, 3, 4]]
        value = [
            f"{metric.tdl:.6f}ms",
            f"{metric.Td_FOL:.6f}ms",
            f"0.0ms",
            f"top:{metric.Over_Shoot_top:.6f}N·m",
            f"{metric.ESS_Thr:.6f}N·M"
        ]
        value_font = Font(size=11)
        value_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        for column, val in enumerate(value, start=6):
            cell = ws.cell(row=case_instance.row_num, column=column, value=val)
            cell.font = Font(size=11,color = self.font_color[int(indicator_list[column - 6])])
            cell.alignment = value_alignment
            
    def delete_invalid_sheet(self):
        if not self.valid_sheet_and_row:
            return
        valid_sheet_names = set(self.valid_sheet_and_row)
        sheets_to_delete = [name for name in list(self.wb.sheetnames) if name not in valid_sheet_names]

        if len(sheets_to_delete) == len(self.wb.sheetnames):
            first_keep = next(iter(valid_sheet_names))
            sheets_to_delete = [name for name in sheets_to_delete if name != first_keep]

        for sheet_name in sheets_to_delete:
            ws = self.wb[sheet_name]
            self.wb.remove(ws)
