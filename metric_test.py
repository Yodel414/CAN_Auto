from __future__ import annotations
import argparse
import json
import os
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, DefaultDict, Dict, Iterable, Iterator, Optional, Sequence
from case_identification import ReportGenerator
from case_construction import Case,CaseClassify
import header_provider
import can #pip install python-can pandas

try:  # matplotlib 为可选依赖，仅在绘图时需要
	import matplotlib.pyplot as plt
except ImportError:  # pragma: no cover
	plt = None  # type: ignore

try:  # cantools 是可选依赖
	import cantools
except ImportError:  # pragma: no cover - 在未安装 cantools 时触发
	cantools = None  # type: ignore
ASSET_PATH = "Assets"
JSON_PATH = "JSON"
existing_file =  os.path.join(ASSET_PATH,"auto_ctrl_script.xlsx")
header = header_provider.GetAdasBrk()
OUTPUT = "output"
existing_file =  os.path.join(ASSET_PATH,"auto_ctrl_script.xlsx")
case_info_list_path = os.path.join(OUTPUT, "case_info_list.json")
@dataclass
class CANFrame:
    timestamp: float
    arbitration_id: int
    channel: int
    dlc: int
    data: bytes
    is_extended_id: bool
    is_remote_frame: bool
    is_error_frame: bool

def read_blf(path: str | os.PathLike[str]) -> Iterator[CANFrame]:
	"""读取 BLF 文件并迭代返回 CANFrame。"""

	reader = can.BLFReader(str(path))
	with reader as blf:
		for msg in blf:
			yield CANFrame(
				timestamp=msg.timestamp,
				arbitration_id=msg.arbitration_id,
				channel=getattr(msg, "channel", 0),
				dlc=msg.dlc,
				data=bytes(msg.data),
				is_extended_id=msg.is_extended_id,
				is_remote_frame=msg.is_remote_frame,
				is_error_frame=msg.is_error_frame,
			)
   
def extract_nested_values_recursive(data: Optional[Dict[str, Any]]) -> Dict[str, float]:
    """提取嵌套解码结果中的数值型信号。"""

    result: Dict[str, float] = {}
    if not data:
        return result

    for key, value in data.items():
        if key not in header:
            continue
        else:
            if isinstance(value, (int, float)):
                result[key] = float(value)
            elif isinstance(value, dict):
                nested = extract_nested_values_recursive(value)
                for nested_key, nested_value in nested.items():
                    result[f"{key}.{nested_key}"] = nested_value
    return result

def load_dbc(dbc_path: Optional[str]):
	if dbc_path is None:
		return None
	if cantools is None:
		raise RuntimeError("需要先 pip install cantools 才能解析 DBC 文件")
	return cantools.database.load_file(dbc_path)  
# def Convert2Json(frames: Iterator[CANFrame], db=None) -> Dict[int, Dict[str, list[Dict[str, float]]]]:

#     channel_signal_series: DefaultDict[int, DefaultDict[str, list[Dict[str, float]]]] = defaultdict(
#         lambda: defaultdict(list)
#     )

#     for frame in frames:
#         decoded = None
def Convert2Json(frames: Iterator[CANFrame], db=None) -> Dict[int, Dict[str, list[Dict[str, float]]]]:

    channel_signal_series: DefaultDict[int, DefaultDict[str, list[Dict[str, float]]]] = defaultdict(
        lambda: defaultdict(list)
    )

    for frame in frames:
        decoded = None
        if db is not None:
            try:
                decoded = db.decode_message(frame.arbitration_id, frame.data)
            except KeyError:
                decoded = None
            except Exception as exc:  # pragma: no cover
                 print(f"解码 ID 0x{frame.arbitration_id:X} 失败: {exc}")
        numeric_values = extract_nested_values_recursive(decoded)
        if not numeric_values:
            continue
        for signal_name, value in numeric_values.items():
            if signal_name not in header:
                continue
            else:
                channel_signal_series[frame.channel][signal_name].append(
                    {"timestamp": frame.timestamp, "value": value}
                )
                
	# 将 defaultdict 转回普通 dict，方便 JSON 序列化/外部使用
    return {
		channel: {signal: samples for signal, samples in signals.items()}
		for channel, signals in channel_signal_series.items()
	}

if __name__ == "__main__":
    dbc = '/home/spicydel/repository/control_sdk/CAN_Auto/Assets/BQdbc.dbc'
    # 横向
    blf = '/home/spicydel/data/testcases/DrivingBrk-77_2026_0106_1107_01.blf'
# DrivingBrk-67_2026_0106_1019_41.blf  DrivingBrk-72_2026_0106_1046_22.blf
# DrivingBrk-67_2026_0106_1023_19.blf  DrivingBrk-73_2026_0106_1049_13.blf
# DrivingBrk-68_2026_0106_1028_05.blf  DrivingBrk-73_2026_0106_1051_18.blf
# DrivingBrk-69_2026_0106_1033_10.blf  DrivingBrk-74_2026_0106_1053_32.blf
# DrivingBrk-70_2026_0106_1038_58.blf  DrivingBrk-75_2026_0106_1058_09.blf
# DrivingBrk-71_2026_0106_1043_32.blf  DrivingBrk-76_2026_0106_1102_26.blf
# DrivingBrk-71_2026_0106_1043_50.blf  DrivingBrk-77_2026_0106_1107_01.blf
    db = load_dbc(dbc)
    raw_signal: Optional[Dict[int, Dict[str, list[Dict[str, float]]]]] = None
    report_generator = ReportGenerator(existing_file)
    blf_path = Path(blf)
    frame_iter = read_blf(blf_path)
    raw_signal = Convert2Json(frame_iter, db)
    case_instance = CaseClassify(blf)
    report_generator.CriticalAreaDetection(raw_signal,case_instance,header)
    report_generator.delete_invalid_sheet()
    report_generator.wb.save(report_generator.output_file)