# CAN Auto Release

基于 `can_auto.py` 的自动化批处理脚本，可批量读取 BLF 行驶数据、按 DBC 解析核心信号、提取关键控制指标，并将结果写入预置 Excel 模板与配套曲线图，帮助快速生成测试报告。

## 核心能力
- **批量处理**：支持传入单个 BLF 文件或目录，自动遍历目录下的全部 `.blf`。
- **自动解析**：默认使用 `Assets` 下唯一的 `.dbc` 文件，或通过参数自定义 DBC 路径；未安装 `cantools` 时跳过解析。
- **用例识别**：根据文件名识别 `Driving_EPS_Twave / Driving_EPS_Sine / DrivingACC` 等用例，并从 `output/driving_*_case_info_list.json` 读取用例元数据（行号、表头等）。
- **指标计算与绘图**：对目标/实际转角或扭矩计算 TDL、TD_FOL、OverShoot、ESS 等指标，并输出可视化曲线。
- **报告生成**：以 `Assets/auto_ctrl_script.xlsx` 为模板，将结果写入 `ADAS_EPS` 与 `ADAS_ACC` 工作表，并保存到 `output/report/analysis_report_YYYYMMDD.xlsx`。

## 目录概览
- `can_auto.py`：入口脚本，处理参数、加载 DBC、遍历 BLF、调用报告生成。
- `case_construction.py`：按文件名分类用例，确定写入的工作表/行号及表头。
- `case_identification.py`：计算指标、绘图并写入 Excel。
- `figure_plot.py` / `key_metrics.py`：指标计算与绘图实现。
- `header_provider.py`：关键信号列表（横向/纵向）与完整信号清单。
- `Assets/auto_ctrl_script.xlsx`：报告模板；`Assets/*.dbc`：默认 DBC；`Assets/case_list.xlsx`：案例列表。
- `output/critical_cases/`：生成的 PNG 曲线；`output/report/`：生成的 Excel 报告；`output/driving_*_case_info_list.json`：用例元数据。

## 环境与依赖
- Python 3.8+（建议）
- 主要依赖：`python-can`、`cantools`（可选，解析 DBC）、`matplotlib`、`numpy`、`openpyxl`、`scipy`

### 一键安装
在仓库根目录执行：
```bash
bash scripts/install_env.sh
```
脚本会：
- 创建/复用 `.venv` 虚拟环境（可通过环境变量 `VENV_DIR`、`PYTHON_BIN` 覆盖）。
- 使用 `requirements.txt` 安装依赖。
- 安装完成后提示激活命令：`source .venv/bin/activate`。

### 手动安装（可选）
```bash
pip install python-can cantools matplotlib numpy openpyxl scipy
```

> 如需解析 DBC，请确保已安装 `cantools`；缺失时脚本会提示并终止解析。

## 快速开始
1) **准备数据与模板**
	- 将待处理的 `.blf` 放入任意目录（示例：`blf/DrivingACC/`）。
	- 确认 `Assets/auto_ctrl_script.xlsx` 存在；如未显式指定 `-d`，`can_auto.py` 会在 `Assets` 下寻找唯一的 `.dbc`。

2) **运行脚本**
```bash
# 批量处理目录下所有 BLF（自动使用 Assets 下唯一的 .dbc）
python can_auto.py -p blf/DrivingACC/

# 处理单个 BLF，指定自定义 DBC
python can_auto.py -p blf/DrivingACC/DrivingACC-100_2026_0105_1047_03.blf -d Assets/BQdbc.dbc
```

参数说明：
- `-p`（必填）：BLF 文件路径或目录路径。
- `-d`（可选）：DBC 文件路径；未提供时默认取 `Assets` 目录下唯一的 `.dbc`，若不存在或多于一个将报错。

3) **查看输出**
- 报告：`output/report/analysis_report_YYYYMMDD.xlsx`
- 曲线：`output/critical_cases/*start*_end*.png`

## 处理流程（简要）
1. **用例分类**：根据文件名识别测试类型：
	- 横向转向类：`Driving_EPS_Twave_xx` / `Driving_EPS_Sine_xx` → 写入 `ADAS_EPS` 工作表。
	- 纵向扭矩类：`DrivingACC-xx` → 写入 `ADAS_ACC` 工作表。
2. **信号提取**：
	- 横向：`ADAS_PinionAgReq`（目标转角）、`SteerWhlAg`（实际转角）。
	- 纵向：`ADAS_TarTqReq`（目标扭矩）、`McuMotWheelTor`（实际扭矩）。
3. **指标计算**：
	- TDL、TD_FOL（跟随时延）
	- OverShoot（上下超调）
	- ESS / ESS_Thr（稳态误差/阈值到达时间，不同测试类型呈现略有差异）
4. **绘图与写表**：在 `output/critical_cases/` 保存 PNG，并将图片与指标写入模板对应行列；自动删除未填充的空表。

## 常见问题
- **找不到 DBC**：未提供 `-d` 且 `Assets` 下无唯一 `.dbc` 时会退出，请显式指定 `-d`。
- **缺少依赖**：若提示 `ModuleNotFoundError`，按“环境与依赖”安装缺失包。`cantools` 仅在需要解析 DBC 时必须。
- **输出位置**：可通过环境变量 `CASE_PLOT_DIR` 自定义图片与报告输出目录，默认 `output/critical_cases` 与 `output/report`。

## 典型文件命名要求
- `Driving_EPS_Twave_<编号>.blf`
- `Driving_EPS_Sine_<编号>.blf`
- `DrivingACC-<编号>.blf`

命名决定写入的工作表及表头，请保持一致以便脚本正确分类。
