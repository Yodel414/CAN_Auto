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
import os
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, DefaultDict, Dict, Iterable, Iterator, Optional, Sequence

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
header = header_provider.GetLat()
	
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

def collect_signal_names(db) -> list[str]:
	"""从 cantools Database 中收集所有信号名，保持去重后的顺序。"""

	ordered = dict.fromkeys(
		signal.name
		for message in getattr(db, "messages", [])
		for signal in getattr(message, "signals", [])
	)
	return list(ordered)


def write_signals_to_txt(signals: Iterable[str], txt_path: Path) -> int:
	"""将信号名写入 txt，每行一个，返回写入数量。"""

	txt_path.parent.mkdir(parents=True, exist_ok=True)
	count = 0
	with txt_path.open("w", encoding="utf-8") as f:
		for name in signals:
			f.write(f"\"{name}\",\n")
			count += 1
	return count


def write_signal_series_to_json(series: Dict[int, Dict[str, list[Dict[str, float]]]], json_path: Path) -> int:
	"""将 SignalPlot 输出的时序数据写入 JSON 文件。"""

	json_path.parent.mkdir(parents=True, exist_ok=True)
	with json_path.open("w", encoding="utf-8") as f:
		json.dump(series, f, ensure_ascii=False, indent=2)
	return sum(len(signals) for signals in series.values())


def plot_signal_series(
	series: Dict[int, Dict[str, list[Dict[str, float]]]],
	title: Optional[str] = None,
	save_path: Optional[Path] = None,
	show: bool = True,
):

    if plt is None:
        raise RuntimeError("需要先 pip install matplotlib 才能绘制信号曲线")
    if not series:
        raise ValueError("series 为空，无法绘制")

    available_channels = sorted(series.keys())

    channel = available_channels[0]

    channel_data = series.get(channel)


    selected_signals = channel_data.keys()
    selected_signals = [name for name in selected_signals if name in channel_data]
    if not selected_signals:
        raise ValueError("没有有效的信号可供绘制")

    plt.figure(figsize=(10, 5))
    for signal_name in selected_signals:
        samples = sorted(channel_data[signal_name], key=lambda item: item["timestamp"])
        if not samples:
            continue
        times = [sample["timestamp"] for sample in samples]
        values = [sample["value"] for sample in samples]
        plt.plot(times, values, label=signal_name)

    plt.xlabel("timestamps (s)")
    plt.ylabel("signal values")
    plt.title(title or f"Channel {channel} Signals")
    plt.grid(True, linestyle="--", alpha=0.3)
    plt.legend()
    plt.tight_layout()

    if save_path:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(save_path, dpi=150)
    if show:
        plt.show()
    else:
        plt.close()




def build_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(description="读取 Vector BLF 文件并可选导出/绘图")
	parser.add_argument("-blf", help="输入的 .blf 文件路径 (若仅绘图可省略)")
	parser.add_argument("-dbc", help="可选 DBC，用于信号解码/提取信号名")
	parser.add_argument("-out", type=Path, help="输出 CSV 文件路径")
	parser.add_argument(
		"-signals",
		type=Path,
		help="(需提供 DBC) 输出所有信号名的 txt，每行一个",
	)
	parser.add_argument(
		"--series-json",
		type=Path,
		help="将 SignalPlot 生成的通道-信号时序数据写入 JSON，用于后续可视化",
	)
	parser.add_argument(
		"--plot-json",
		type=Path,
		help="从 JSON 文件加载 series 并绘制信号 (可与 --series-json 结合)",
	)
	parser.add_argument(
		"--plot",
		action="store_true",
		help="在当前运行中绘制 series 数据 (需提供 -blf 或 --plot-json)",
	)
	parser.add_argument(
		"--no-show-plot",
		action="store_true",
		help="绘图时不弹出窗口，仅用于保存",
	)
	return parser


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


def main():
	parser = build_parser()
	args = parser.parse_args()

	if not args.blf and not args.plot_json:
		raise ValueError("至少需要提供 -blf 或 --plot-json 之一")

	# db = load_dbc(args.dbc)
	db = load_dbc('/home/spicydel/repository/control_sdk/CAN_Auto/Assets/BQdbc.dbc')
	if args.signals:
		if db is None:
			raise ValueError("导出信号名需要提供可用的 DBC 文件")
		signal_names = collect_signal_names(db)
		count = write_signals_to_txt(signal_names, args.signals)
		print(f"已将 {count} 个信号名写入 {args.signals}")

	series: Optional[Dict[int, Dict[str, list[Dict[str, float]]]]] = None
	if args.blf:
		blf_path = Path(args.blf)
		if not blf_path.exists():
			raise FileNotFoundError(f"未找到 BLF 文件: {blf_path}")

		frame_iter = read_blf(blf_path)
		series = Convert2Json(frame_iter, db)
		print(f"已收集 {len(series)} 个通道的信号时序数据")
		if args.series_json:
			count = write_signal_series_to_json(series, args.series_json)
			print(f"已将 {count} 个信号的时序样本写入 {args.series_json}")

	series_for_plot: Optional[Dict[int, Dict[str, list[Dict[str, float]]]]] = None
	if args.plot_json:
		series_for_plot = load_series_from_json(args.plot_json)
	elif series is not None:
		series_for_plot = series

	should_plot = True
    
	if should_plot:
		if not series_for_plot:
			raise ValueError("没有可用于绘图的 series 数据，请确认 --plot-json 或 -blf 已提供")
		plot_signal_series(
			series_for_plot,
			title="signal",
			save_path= Path("/home/spicydel/Scripts/CAN_Auto/"),
			show=True,
		)


if __name__ == "__main__":
	main()
 
    # parser = argparse.ArgumentParser()
    # parser.add_argument('-p', required=True)
    # parser.add_argument('-t', required=True)
    # args = parser.parse_args()
    # blf = args.p
    # test_type = args.t
    # if os.path.isdir(blf):
    #     if blf[-1] != '/':
    #         blf = blf + '/'
    #     for entry in os.scandir(blf):
    #         if os.path.splitext(entry.name)[-1] == '.blf':
    #           print("folder")
    # elif os.path.isfile(blf):
    #     if os.path.splitext(blf)[-1] == '.blf':
    #           print("file")
    # else:
    #     print("path is not valid")