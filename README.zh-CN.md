**[English](README.md) | 简体中文**

# Active Bins and Adaptive Weights for Online 3D Bin Packing

本仓库是论文的代码与实验材料：

> **Active Bins and Adaptive Weights: A Two-Layer EMS Approach for Online 3D Bin Packing**  
> Weizuo Liu, Jingshuai Yang  
> School of Automobile, Chang'an University

仓库包含基于 EMS 的在线三维装箱算法、活跃容器策略（ABS）、自适应权重控制器（AWC）、实验网格、部分实验日志与结果。

## 仓库范围

包含：

- `src/bpp/`：EMS、EP、HM 算法，可行性与稳定性检查、指标、数据集生成器、仿真工具。
- `scripts/`：实验运行、统计分析、论文绘图和仿真脚本。
- `experiments/`：固定种子数据集、实验网格、生成脚本。
- `outputs/exps/`：论文使用的部分 JSONL 日志和汇总表。
- `tests/`：单元测试和 golden 测试。

不包含：

- 本地虚拟环境、缓存和 IDE 配置；
- 私有参考文献 PDF 库；
- 论文草稿、审稿意见和 PSD、Origin、Visio 等图源文件；
- 大型或已废弃的实验归档。

## 环境安装

建议使用 Python 3.10 及以上版本。在仓库根目录执行：

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

只有动态堆叠仿真需要 CoppeliaSim 客户端；CoppeliaSim 本体需要单独安装。

## 复现主要实验

运行基础实验网格：

```bash
python scripts/run_experiments.py --grid experiments/grids/x0_base.json
```

运行 K_max 敏感性实验：

```bash
python scripts/run_experiments.py --grid experiments/grids/x3_kmax_large.json
```

分析配对结果：

```bash
python scripts/analyze_results.py --input outputs/exps/x3_kmax_large.jsonl
```

重绘 K_max 图和图形摘要：

```bash
python scripts/make_kmax_figure.py
python scripts/make_graphical_abstract.py
```

## 实验文件

| 文件 | 用途 |
|---|---|
| `experiments/grids/x0_base.json` | 基础 EMS 实验 |
| `experiments/grids/x1a_abs.json` | ABS 对比 |
| `experiments/grids/x1b_awc.json` | AWC 对比 |
| `experiments/grids/x2_eta_m.json` | AWC 学习率与窗口网格 |
| `experiments/grids/x3_kmax.json` | K_max 敏感性，128 物品 |
| `experiments/grids/x3_kmax_large.json` | K_max 敏感性，640 物品 |
| `experiments/grids/x4_fixed_tuning.json` | 固定权重配置 |
| `experiments/grids/timing_x3_kmax_large.json` | 表 4/7 使用的受控计时运行 |
| `outputs/exps/main_summary.md` | 主结果汇总 |
| `outputs/exps/paired_stats.md` | 配对统计 |
| `outputs/exps/sensitivity_summary.md` | 敏感度汇总 |
| `outputs/exps/simulation_summary.md` | 动态堆叠汇总 |

## 测试

```bash
pytest -q
```

## 引用

参见 `CITATION.cff`。如果使用本仓库代码，请引用上面的论文。

## 许可证

目前尚未添加开源许可证。除学术审阅外，使用代码前请联系作者。