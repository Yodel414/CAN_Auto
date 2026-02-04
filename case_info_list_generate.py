import os
import json
from openpyxl import load_workbook

ASSET_PATH = "Assets"
existing_file = os.path.join(ASSET_PATH, "case_list.xlsx")


def load_adas_eps_first5cols(path: str):
	"""读取 ADAS_EPS sheet 前 5 列数据，首列为键返回字典。"""

	wb = load_workbook(path, data_only=True)
	ws = wb["ADAS_EPS"]

	data = {}
	for row in ws.iter_rows(min_row=2, values_only=True):  # 跳过表头
		if not row or row[0] is None:
			continue
		key = row[0]
		# 前 5 列，不足则用 None 占位
		first_five = list(row[:5]) + [None] * max(0, 5 - len(row))
		data[key] = first_five
	return data

def load_adas_ipb_first5cols(path: str):
	"""读取 ADAS_IPB sheet 前 5 列数据，首列为键返回字典。"""

	wb = load_workbook(path, data_only=True)
	ws = wb["ADAS_ACC"]

	data = {}
	for row in ws.iter_rows(min_row=2, values_only=True):  # 跳过表头
		if not row or row[0] is None:
			continue
		key = row[0]
		# 前 5 列，不足则用 None 占位
		first_five = list(row[:5]) + [None] * max(0, 5 - len(row))
		data[key] = first_five
	return data

def load_apa_ipb_first5cols(path: str):
	"""读取 AVP_ACC sheet 前 5 列数据，首列为键返回字典。"""

	wb = load_workbook(path, data_only=True)
	ws = wb["AVP_ACC"]

	data = {}
	for row in ws.iter_rows(min_row=2, values_only=True):  # 跳过表头
		if not row or row[0] is None:
			continue
		key = row[0]
		# 前 5 列，不足则用 None 占位
		first_five = list(row[:5]) + [None] * max(0, 5 - len(row))
		data[key] = first_five
	return data

def load_apa_brk_first5cols(path: str):
	wb = load_workbook(path, data_only=True)
	ws = wb["ADAS_BRK"]

	data = {}
	for row in ws.iter_rows(min_row=2, values_only=True):  # 跳过表头
		if not row or row[0] is None:
			continue
		key = row[0]
		# 前 5 列，不足则用 None 占位
		first_five = list(row[:5]) + [None] * max(0, 5 - len(row))
		data[key] = first_five
	return data

def save_result(result: dict, path: str):
	"""将结果保存为 JSON 文件，便于后续读取。"""
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w", encoding="utf-8") as f:
		json.dump(result, f, ensure_ascii=False, indent=2)
	
def load_saved_result(path: str) -> dict:
	"""读取之前保存的 JSON 结果。"""
	with open(path, "r", encoding="utf-8") as f:
		return json.load(f)


if __name__ == "__main__":
    # lat eps 
    result = load_adas_eps_first5cols(existing_file)
    output_path = os.path.join(ASSET_PATH, "driving_eps_case_info_list.json")
    save_result(result, output_path)
 	# lon eps 
    result = load_adas_ipb_first5cols(existing_file)
    output_path = os.path.join(ASSET_PATH, "driving_ipb_case_info_list.json")
    save_result(result, output_path)
    result = load_apa_ipb_first5cols(existing_file)
    output_path = os.path.join(ASSET_PATH, "parking_ipb_case_info_list.json")
    save_result(result, output_path)
    result = load_apa_brk_first5cols(existing_file)
    output_path = os.path.join(ASSET_PATH, "driving_brk_case_info_list.json")
    save_result(result, output_path)
