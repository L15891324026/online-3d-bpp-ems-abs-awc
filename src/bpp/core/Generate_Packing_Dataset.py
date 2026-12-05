import numpy as np
import random
from copy import deepcopy
from src.bpp.core.Class_3D_BPP import Item
import pandas as pd

"""装箱数据集生成工具。

核心思路是先对容器做递归切割，再按数量复制并随机打乱为装箱序列。
"""

# ===============================
# 整数随机递归切割
# ===============================
def random_recursive_cut(L, W, H, n, min_size, max_dim_prob, seed=None,
                         ratio_std=0.3, ratio_min=0.2, ratio_max=0.8):
    """
    在(L, W, H)容器内递归随机切割，生成 n 个小块。
    切割方式：整数比例切割 cut=int(dim*ratio)
    约束：每维 >= min_size
    """
    if seed is not None:
        # 固定随机种子，保证可复现。
        np.random.seed(seed)
        random.seed(seed)

    split_items = [(int(L),int(W),int(H))]

    halfL, halfW, halfH = L / 2, W / 2, H / 2

    while len(split_items) < n:
        oversized_items = []
        for (l, w, h) in split_items:
            if l > halfL or w > halfW or h > halfH:
                oversized_items.append((l, w, h))

        if not oversized_items:
            break

        l, w, h = max(oversized_items, key=lambda v: v[0] * v[1] * v[2])
        split_items.remove((l, w, h))

        dims = [('x', l), ('y', w), ('z', h)]
        axis = max(dims, key=lambda x: x[1])[0]

        ratio = np.random.normal(0.5, ratio_std)
        ratio = max(ratio_min, min(ratio_max, ratio))  # 限制比例区间

        # 整数切割 + 尺寸约束
        if axis == 'x':
            cut = max(min_size, int(l * ratio))
            cut = min(cut, l - min_size)
            split_item1, split_item2 = (cut, w, h), (l - cut, w, h)
        elif axis == 'y':
            cut = max(min_size, int(w * ratio))
            cut = min(cut, w - min_size)
            split_item1, split_item2 = (l, cut, h), (l, w - cut, h)
        else:  # 'z'
            cut = max(min_size, int(h * ratio))
            cut = min(cut, h - min_size)
            split_item1, split_item2 = (l, w, cut), (l, w, h - cut)

        split_items.extend([split_item1, split_item2])

    max_attempts = 10000 * max(1, n)
    attempts = 0
    while len(split_items) < n:
        attempts += 1
        if attempts > max_attempts:
            raise RuntimeError(
                f"fine cutting cannot reach n={n}: no cuttable block left "
                f"(blocks={len(split_items)})"
            )
        if random.random() < max_dim_prob:
            l, w, h = max(split_items, key=lambda v: v[0] * v[1] * v[2])
        else:
            l, w, h = random.choice(split_items)
        split_items.remove((l, w, h))

        # 可切维度
        dims = [('x', l), ('y', w), ('z', h)]
        cuttable = [d for d in dims if d[1] >= 2 * min_size]

        if not cuttable:
            split_items.append((l, w, h))
            if len(split_items) >= n:
                break
            continue

        # 决定切割策略
        if random.random() < max_dim_prob:
            # 优先切最大维度
            axis = max(cuttable, key=lambda x: x[1])[0]
        else:
            # 随机切一个可切维度
            axis = random.choice(cuttable)[0]

        ratio = np.random.normal(0.5, ratio_std)
        ratio = np.clip(ratio, ratio_min, ratio_max)

        # 整数切割 + 尺寸约束
        if axis == 'x':
            cut = max(min_size, int(l * ratio))
            cut = min(cut, l - min_size)
            split_item1, split_item2 = (cut, w, h), (l - cut, w, h)
        elif axis == 'y':
            cut = max(min_size, int(w * ratio))
            cut = min(cut, w - min_size)
            split_item1, split_item2 = (l, cut, h), (l, w - cut, h)
        else:  # 'z'
            cut = max(min_size, int(h * ratio))
            cut = min(cut, h - min_size)
            split_item1, split_item2 = (l, w, cut), (l, w, h - cut)

        split_items.extend([split_item1, split_item2])

    # 不要用 split_items[:n] 截断：当 n 小于粗切割块数时，截断会
    # 丢失体积，使物品总体积小于容器体积，进而让下界/利用率失真。
    # 此时返回全部粗切割块，实际种类数由调用方记录。
    return split_items

# ===============================
# 数据集生成（支持目标体积变异系数）
# ===============================
def generate_packing_dataset(container_size=(100,100,100), min_size=10,
                             n=64, M=1,
                             max_dim_prob=0.7, seed_cut=42, seed_shuffle=123,
                             export_excel=True, export_prefix="packing_dataset",
                             verbose=True):
    """生成装箱序列，并可导出切割统计到 Excel。"""
    """

       参数：
           container_size : 容器尺寸 (L, W, H)
           n              : 不同物体种类数（切割后小块数量）
           M              : 每种物体数量（用于构成装箱序列）
           seed_cut       : 切割随机种子
           seed_shuffle   : 打乱随机种子
       返回：
           item_sequence  : 随机装箱序列（长度 n*M）
           best_blocks    : 最优切割后的小块尺寸列表
       """
    L, W, H = container_size
    ratio_std = 0.02 + 0.45 * (1.0 - max_dim_prob)
    split_items = random_recursive_cut(
        L, W, H, n, min_size, max_dim_prob, seed=seed_cut,
        ratio_std=ratio_std, ratio_min=0.1, ratio_max=0.9,
    )
    volumes = np.array([l * w * h for l, w, h in split_items])
    CV = np.std(volumes) / np.mean(volumes)

    # 构建数据集
    Data = [[split_item, M] for split_item in split_items]

    # 随机打乱序列
    random.seed(seed_shuffle)
    Data_copy = deepcopy(Data)
    item_sequence = []
    total_items = sum(m for _, m in Data_copy)

    while total_items > 0:
        # 通过“按剩余数量抽签”的方式构造随机序列。
        idx = random.randint(1, total_items)
        current_sum = 0
        for data in Data_copy:
            current_sum += data[1]
            if idx <= current_sum:
                data[1] -= 1
                total_items -= 1
                item_sequence.append(Item(*data[0]))
                break

    # =========================================================
    # 构建DataFrame并导出Excel
    # =========================================================
    if export_excel:
        df_split_items = pd.DataFrame(
            [(i + 1, l, w, h, l * w * h) for i, (l, w, h) in enumerate(split_items)],
            columns=["Split_item_ID", "Length", "Width", "Height", "Volume"]
        )

        # 统计信息
        mean_v = df_split_items["Volume"].mean()
        std_v = df_split_items["Volume"].std()
        total_v = df_split_items["Volume"].sum()
        container_v = L * W * H
        stats = {
            "Mean Volume": [mean_v],
            "Std Volume": [std_v],
            "CV": [CV],
            "Total Volume": [total_v],
            "Container Volume": [container_v]
        }
        df_stats = pd.DataFrame(stats)

        # 写入Excel文件
        excel_path = f"{export_prefix}.xlsx"
        with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
            df_split_items.to_excel(writer, sheet_name="Split_items", index=False)
            start_row = len(df_split_items) + 3
            df_stats.to_excel(writer, sheet_name="Split_items", index=False, startrow=start_row)

        if verbose:
            print(f"\n 已导出 Excel 文件: {excel_path}")

    # 输出信息
    if verbose:
        print(
            f"\n max_dim_prob={max_dim_prob:.2f} | CV={CV:.3f} | "
            f"n={len(split_items)} (requested {n}) | M={M}"
        )
        print(
            f" 容器体积={L * W * H} | "
            f"总块体积={sum(l * w * h for l, w, h in split_items)}"
        )
    return item_sequence


def load_packing_dataset(file_path):
    """从 CSV/Excel 文件读取物品尺寸，并展开可选的数量列。"""
    extension = file_path.lower().rsplit(".", 1)[-1]
    if extension == "csv":
        frame = pd.read_csv(file_path, encoding="utf-8-sig")
    elif extension in ("xls", "xlsx"):
        frame = pd.read_excel(file_path)
    else:
        raise ValueError("数据集只支持 CSV、XLS 或 XLSX 文件")

    aliases = {
        "length": ("Length", "length", "L", "长度"),
        "width": ("Width", "width", "W", "宽度"),
        "height": ("Height", "height", "H", "高度"),
        "quantity": ("Quantity", "quantity", "M", "数量"),
    }

    def find_column(names):
        for name in names:
            if name in frame.columns:
                return name
        return None

    length_col = find_column(aliases["length"])
    width_col = find_column(aliases["width"])
    height_col = find_column(aliases["height"])
    quantity_col = find_column(aliases["quantity"])
    missing = [key for key, column in (("长度", length_col), ("宽度", width_col), ("高度", height_col)) if column is None]
    if missing:
        raise ValueError("数据集缺少必需列：" + "、".join(missing))

    items = []
    for row_number, row in frame.iterrows():
        try:
            dimensions = (int(row[length_col]), int(row[width_col]), int(row[height_col]))
            quantity = int(row[quantity_col]) if quantity_col else 1
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"数据集第 {row_number + 2} 行尺寸或数量不是有效整数") from exc
        if min(dimensions) <= 0 or quantity <= 0:
            raise ValueError(f"数据集第 {row_number + 2} 行尺寸和数量必须大于 0")
        items.extend(Item(*dimensions) for _ in range(quantity))

    if not items:
        raise ValueError("数据集不包含有效物品")
    return items