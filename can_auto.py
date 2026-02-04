"""简易 BLF 读取与导出工具。

依赖: python-can>=4.0, cantools(可选)
用法:
    python blf_reader.py -blf input.blf [--dbc path/to.dbc]
                    [-signals signals.txt]
                    [--series-json series.json]
"""

from __future__ import annotations
import argparse
import json
from natsort import natsorted
import os
import sys
import time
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
header = header_provider.GetApaLon()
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



def Convert2Json(frames: Iterator[CANFrame], db=None) -> Dict[int, Dict[str, list[Dict[str, float]]]]:

    channel_signal_series: DefaultDict[int, DefaultDict[str, list[Dict[str, float]]]] = defaultdict(
        lambda: defaultdict(list)
    )

    for frame in frames:
        decoded = None



def load_dbc(dbc_path: Optional[str]):
	if dbc_path is None:
		return None
	if cantools is None:
		raise RuntimeError("需要先 pip install cantools 才能解析 DBC 文件")
	return cantools.database.load_file(dbc_path)  


def load_series_from_json(json_path: Path) -> Dict[int, Dict[str, list[Dict[str, float]]]]:
	"""从 JSON 文件中载入 Convert2Json 序列化的时序结果。"""

	with json_path.open("r", encoding="utf-8") as f:
		data = json.load(f)

	series: Dict[int, Dict[str, list[Dict[str, float]]]] = {}
	for channel_key, signals in data.items():
		channel = int(channel_key)
		series[channel] = {}
		for signal_name, samples in signals.items():
			cleaned: list[Dict[str, float]] = []
			for sample in samples:
				try:
					ts = float(sample["timestamp"])
					value = float(sample["value"])
				except (KeyError, TypeError, ValueError):
					continue
				cleaned.append({"timestamp": ts, "value": value})
			series[channel][signal_name] = cleaned
	return series
def write_signal_series_to_json(series: Dict[int, Dict[str, list[Dict[str, float]]]], json_path: Path) -> int:
	"""将 SignalPlot 输出的时序数据写入 JSON 文件。"""

	json_path.parent.mkdir(parents=True, exist_ok=True)
	with json_path.open("w", encoding="utf-8") as f:
		json.dump(series, f, ensure_ascii=False, indent=2)
	return sum(len(signals) for signals in series.values())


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

def sort_with_natsort(entries):
    """使用natsort库进行自然排序"""
    return natsorted(entries, key=lambda x: x.name)
    
def Process(dbc,blf):
    global header
    case_instance = CaseClassify(blf)
    if case_instance.sheet_index == 3:
        header = header_provider.GetAdasLat()
    if case_instance.sheet_index == 5:
        header = header_provider.GetAdasBrk()
    elif case_instance.sheet_index == 6:
        header = header_provider.GetAdasLon()
    elif case_instance.sheet_index == 9:
        header = header_provider.GetApaLon()
    db = load_dbc(dbc)
    series: Optional[Dict[int, Dict[str, list[Dict[str, float]]]]] = None
    if blf:
        blf_path = Path(blf)
        if not blf_path.exists():
            raise FileNotFoundError(f"未找到 BLF 文件: {blf_path}")
        frame_iter = read_blf(blf_path)
        series = Convert2Json(frame_iter, db)

        return series,case_instance,header

if __name__ == "__main__":
	# main()
    parser = argparse.ArgumentParser()
    parser.add_argument('-p', required=False)
    parser.add_argument('-d', required=False)
    args = parser.parse_args()

    start_time = time.perf_counter()
    processed_any = False
    
    dbc_path = None
    if args.p is None:
        blf = './blf'
    else:
        blf = args.p
    
    if args.d is None:
        files = os.listdir(os.path.join(ASSET_PATH))
        dbc_files = [f for f in files if f.endswith('.dbc')]
        if len(dbc_files) != 1:
            print("no dbc file found")
            sys.exit()
        else:
            dbc_path = os.path.join(ASSET_PATH, dbc_files[0])
    else:
        dbc_path = args.d
    report_generator = ReportGenerator(existing_file)
    index = 0
    if os.path.isdir(blf):
        if blf[-1] != '/':
            blf = blf + '/'
        entries = [entry for entry in os.scandir(blf) if entry.is_file() and entry.name.endswith('.blf')]
        entries = sort_with_natsort(entries)
        total = len(entries)
        if total == 0:
            print("指定目录下未找到 .blf 文件")
            sys.exit()
        print(f"共检测到 {total} 个 BLF 文件，开始处理...")
        bar_len = 36
        avg_sec_per_file = 0.7
        for idx, entry in enumerate(entries, start=1):
            raw_signal,case_instance,chanel =  Process(dbc_path,entry.path)
            report_generator.CriticalAreaDetection(raw_signal,case_instance,chanel)
            index = index + 1
            progress = idx / total
            filled = int(bar_len * progress)
            bar = '█' * filled + '·' * (bar_len - filled)
            percent = f"{progress*100:5.1f}%"
            name = entry.name
            if len(name) > 28:
                name = name[:25] + "..."
            elapsed = time.perf_counter() - start_time
            est_total = total * avg_sec_per_file
            eta = max(est_total - elapsed, 0)
            def fmt(sec: float) -> str:
                return f"{sec:5.1f}s"
            print(
                f"\r[{bar}] {idx:>3}/{total:<3} | {percent} | 已用 {fmt(elapsed)} | 预估剩余 {fmt(eta)} | {name}",
                end='',
                flush=True,
            )
        print()  # 换行
        report_generator.delete_invalid_sheet()
        report_generator.wb.save(report_generator.output_file)
        print(f"已生成报告。共 {len(report_generator.valid_sheet_and_row)} 个有效工作表。\n共 {index} 个 BLF 文件被处理。")
        processed_any = True
    elif os.path.isfile(blf):
        if os.path.splitext(blf)[-1] == '.blf':
            raw_signal,case_instance=Process(dbc_path,blf)
            processed_any = True
    else:
        print("path is not valid")

    if processed_any:
        elapsed = time.perf_counter() - start_time
        print(f"总耗时：{elapsed:.2f} 秒")