import argparse
import importlib
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
import importlib.util


def configure_output_encoding():
    """统一运行器输出编码，避免 Windows 默认代码页破坏中文日志。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True, write_through=True)


def find_coppeliasim_executable():
    """在环境变量、PATH 和常用安装目录中查找 CoppeliaSim。"""
    executable_names = {
        "coppeliasim_simulation.exe",
        "coppeliasim.exe",
        "coppeliasim_simulation",
        "coppeliasim",
    }
    candidates = []
    configured_path = os.environ.get("COPPELIASIM_PATH")
    if configured_path:
        candidates.append(configured_path)
    for name in executable_names:
        path = shutil.which(name)
        if path:
            candidates.append(path)

    for root in (
        os.environ.get("ProgramFiles"),
        os.environ.get("ProgramFiles(x86)"),
        os.environ.get("LOCALAPPDATA"),
    ):
        if not root or not os.path.isdir(root):
            continue
        for current_root, dirs, files in os.walk(root):
            dirs[:] = [directory for directory in dirs if directory.lower() not in {"venv", "node_modules", ".git"}]
            for filename in files:
                if filename.lower() in executable_names:
                    candidates.append(os.path.join(current_root, filename))

    for candidate in candidates:
        candidate = os.path.abspath(candidate)
        if os.path.isfile(candidate):
            return candidate
        if os.path.isdir(candidate):
            for name in executable_names:
                executable = os.path.join(candidate, name)
                if os.path.isfile(executable):
                    return executable
    return None


def start_coppeliasim():
    """查找并启动 CoppeliaSim，未找到时抛出明确错误。"""
    print("正在搜索 coppeliasim_simulation，请稍候...", flush=True)
    executable = find_coppeliasim_executable()
    if not executable:
        raise FileNotFoundError(
            "没有找到 coppeliasim_simulation，请先安装 CoppeliaSim，"
            "或设置环境变量 COPPELIASIM_PATH 指向其启动程序。"
        )
    subprocess.Popen([executable], cwd=os.path.dirname(executable))
    print(f"已启动 CoppeliaSim: {executable}", flush=True)
    time.sleep(2)


# 计算项目根目录，用于保证 "src" 包可被正常导入。
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.bpp.config import EMSConfig
from src.bpp.core.Class_3D_BPP import Bin, Item
from src.bpp.core.Generate_Packing_Dataset import generate_packing_dataset, load_packing_dataset
from src.bpp.core.Metrics import compute_metrics
from src.bpp.core.Print_bins import print_bins
from src.bpp.core.Visualize_Packing import visualize_packing


ALGORITHM_MAP = {
    "EMS": ("ems", "Empty_Maximal_Spaces", "empty_maximal_spaces"),
    "EP": ("ep", "Extreme_Points", "extreme_points"),
    "HM": ("hm", "Heightmap_Minimization", "heightmap_minimization"),
}


def load_algorithm(algorithm):
    """按算法名动态加载算法函数。"""
    if algorithm not in ALGORITHM_MAP:
        raise ValueError(f"不支持的算法: {algorithm}")

    folder, module_name, func_name = ALGORITHM_MAP[algorithm]
    module = importlib.import_module(f"src.bpp.algorithms.{folder}.{module_name}")
    return getattr(module, func_name)


def load_custom_algorithm(file_path):
    """加载符合 pack(bin_size, items) 接口的外部算法文件。"""
    module_spec = importlib.util.spec_from_file_location("bpp_custom_algorithm", file_path)
    if module_spec is None or module_spec.loader is None:
        raise ValueError("无法加载算法文件")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    algorithm_func = getattr(module, "pack", None)
    if not callable(algorithm_func):
        raise ValueError("算法文件必须提供 pack(bin_size, items) 函数")
    return algorithm_func


def summarize_bins(bins, bin_volume=None):
    """把装箱结果汇总为核心指标（含修订版指标集）。"""
    total_bins = len(bins)
    total_items = sum(b.get_item_count() for b in bins)
    utilizations = [
        b.get_utilization() for b in bins if b.placed_items
    ] if bins else []

    times = []
    for b in bins:
        for item in b.placed_items:
            place_time = item.get_place_time()
            if place_time is not None:
                times.append(place_time)

    if bin_volume is None:
        bin_volume = (
            bins[0].L * bins[0].W * bins[0].H if bins else 0
        )

    summary = {
        "bin_count": total_bins,
        "item_count": total_items,
        "avg_utilization": (sum(utilizations) / len(utilizations)) if utilizations else 0.0,
        "max_utilization": max(utilizations) if utilizations else 0.0,
        "avg_place_time_ms": (sum(times) / len(times)) if times else 0.0,
        "max_place_time_ms": max(times) if times else 0.0,
    }
    summary.update(compute_metrics(bins, bin_volume).to_dict())
    return summary


def serialize_bins(bins):
    """把 Bin/Item 对象转成 JSON 可序列化结构，供 GUI 内嵌绘图使用。"""
    data = []
    for b in bins:
        l, w, h = b.get_size()
        entry = {
            "id": b.id,
            "size": {"L": l, "W": w, "H": h},
            "utilization": b.get_utilization(),
            "items": [],
        }
        for item in b.placed_items:
            x_min, y_min, z_min = item.get_lrb_coord()
            x_max, y_max, z_max = item.get_rft_coord()
            item_entry = {
                "id": item.id,
                "lrb": [x_min, y_min, z_min],
                "rft": [x_max, y_max, z_max],
                "size": list(item.get_size()),
                "position": list(item.get_position()),
                "orientation": list(item.get_orientation()),
                "place_time_ms": item.get_place_time(),
            }
            entry["items"].append(item_entry)
        data.append(entry)
    return data


def run(config):
    """单次运行主流程：生成数据 -> 执行算法 -> 输出统计。"""
    algo_name = config["algorithm"].upper()

    bin_size = (
        int(config["bin_l"]),
        int(config["bin_w"]),
        int(config["bin_h"]),
    )

    min_size = int(config["min_size"])
    n = int(config["n"])
    m = int(config["m"])
    max_dim_prob = float(config["max_dim_prob"])
    seed_cut = int(config["seed_cut"])
    seed_shuffle = int(config["seed_shuffle"])

    export_dataset = bool(config.get("export_dataset", True))
    export_prefix = config.get("export_prefix", f"app_{algo_name}")
    export_result = bool(config.get("export_result", True))
    result_excel = config.get("result_excel", f"result_{algo_name}.xlsx") if export_result else None
    need_visualize = bool(config.get("visualize", False))
    need_embed_data = bool(config.get("embed_visualize_data", False))

    Bin.bin_id = 1
    Item.item_id = 1

    # 提前创建输出目录，避免导出时报路径不存在错误。
    if export_dataset:
        export_dir = os.path.dirname(export_prefix)
        if export_dir:
            os.makedirs(export_dir, exist_ok=True)
    if export_result and result_excel:
        result_dir = os.path.dirname(result_excel)
        if result_dir:
            os.makedirs(result_dir, exist_ok=True)

    dataset_path = config.get("dataset_path")
    if dataset_path:
        items = load_packing_dataset(dataset_path)
    else:
        items = generate_packing_dataset(
            container_size=bin_size,
            min_size=min_size,
            n=n,
            M=m,
            max_dim_prob=max_dim_prob,
            seed_cut=seed_cut,
            seed_shuffle=seed_shuffle,
            export_excel=export_dataset,
            export_prefix=export_prefix,
        )

    ems_config = EMSConfig(**config.get("ems_config", {}))
    print(f"开始执行装箱算法: {algo_name}", flush=True)
    if config.get("algorithm_path"):
        algorithm_func = load_custom_algorithm(config["algorithm_path"])
        bins = algorithm_func(bin_size, items)
    else:
        algorithm_func = load_algorithm(algo_name)
        bins = algorithm_func(bin_size, items, ems_config)
    print("装箱算法执行完成", flush=True)

    print_bins(bins, excel_filename=result_excel)
    print("装箱日志输出完成", flush=True)

    if need_visualize:
        print("开始输出可视化", flush=True)
        visualize_packing(bins)
        print("可视化输出完成", flush=True)

    bin_volume = bin_size[0] * bin_size[1] * bin_size[2]
    preview_summary = summarize_bins(bins, bin_volume)
    preview_summary["algorithm"] = algo_name
    preview_summary["result_excel"] = result_excel
    preview_summary["dataset_excel"] = f"{export_prefix}.xlsx" if export_dataset else None
    if need_embed_data:
        preview_summary["bins_data"] = serialize_bins(bins)
    print("RESULT_JSON_PREVIEW:" + json.dumps(preview_summary, ensure_ascii=False), flush=True)

    simulation_result = None
    simulation_error = None
    if config.get("coppeliasim_simulation", False):
        try:
            start_coppeliasim()
            from src.bpp.core.Bin_Packing_Sim import bin_packing_sim

            print("开始 CoppeliaSim 物理稳定性仿真", flush=True)
            simulation_result = bin_packing_sim(bins)
        except Exception as exc:
            simulation_error = str(exc)
            print(f"CoppeliaSim 仿真未完成，不影响装箱结果: {exc}", flush=True)

    summary = summarize_bins(bins, bin_volume)
    summary["algorithm"] = algo_name
    summary["result_excel"] = result_excel
    summary["dataset_excel"] = f"{export_prefix}.xlsx" if export_dataset else None
    summary["coppeliasim_simulation"] = simulation_result
    summary["coppeliasim_error"] = simulation_error
    if need_embed_data:
        summary["bins_data"] = serialize_bins(bins)
    return summary


def parse_args():
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(description="3D BPP 算法运行器")
    parser.add_argument("--config", help="JSON 格式运行参数")
    parser.add_argument("--config-file", help="JSON 配置文件路径")
    return parser.parse_args()


def load_config(args):
    """支持两种输入：直接 JSON 字符串 或 JSON 配置文件。"""
    if args.config:
        return json.loads(args.config)
    if args.config_file:
        with open(args.config_file, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    raise ValueError("必须提供 --config 或 --config-file")


def main():
    """命令行入口：运行后在标准输出中打印 RESULT_JSON。"""
    configure_output_encoding()
    args = parse_args()
    try:
        config = load_config(args)
        summary = run(config)
        print("RESULT_JSON:" + json.dumps(summary, ensure_ascii=False))
    except Exception as exc:
        print(f"运行失败: {exc}")
        print(traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()