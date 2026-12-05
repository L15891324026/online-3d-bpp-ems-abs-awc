import pandas as pd

"""把装箱结果打印到控制台，并可导出为 Excel 报告。"""

def print_bins(bins, excel_filename = None):
    """统计每个 Bin 与全局指标，支持结果导出。"""
    # 指标 1: 使用容器数量
    n_bins = len(bins)
    total_item_count = 0
    total_place_time = 0
    max_place_time = 0

    bin_data = []
    item_data = []

    # 统计全部 Bin，但尾部容器不再按阈值划分，而是仅最后一个容器
    # 其余容器视为有效容器
    for bin in bins:
        bin_id = bin.id
        bin_item_count = bin.get_item_count()
        bin_utilization = bin.get_utilization()
        total_item_count += bin_item_count

        bin_data.append({
            'Bin': bin_id,
            '装入 Item 数量': bin_item_count,
            '空间利用率': f"{bin_utilization:.3f}"
        })

        print(80 * '_')
        print(f"Bin {bin_id}:")

        for item in bin.placed_items:
            item_id = item.id
            item_size = item.get_size()
            item_position = item.get_position()
            item_orientation = item.get_orientation()
            item_place_time = item.get_place_time()
            if max_place_time < item_place_time:
                max_place_time = item_place_time
            total_place_time += item_place_time

            print(f"  Item {item_id} ({item_size[0]}*{item_size[1]}*{item_size[2]}):"
                  f" 位置 {item_position}, 方向 {item_orientation},"
                  f" 决策时间 {item_place_time:.2f} ms")

            item_data.append({
                'Bin': bin_id,
                'Item': item_id,
                '尺寸(cm)': f"{item_size[0]}×{item_size[1]}×{item_size[2]}",
                '位置': str(item_position),
                '方向': str(item_orientation),
                '决策时间(ms)': f"{item_place_time:.2f}",
            })

        print(f"  装入 Item 数量: {bin_item_count}, 空间利用率: {bin_utilization:.3f}")

    average_place_time = total_place_time / total_item_count
    # 指标 2: 有效空间利用率（EU）：前 n-1 个容器的平均值（最后一个容器为尾部容器）
    if n_bins > 1:
        effective_utilization = sum(bin.get_utilization() for bin in bins[:-1]) / (n_bins - 1)
    elif n_bins == 1:
        effective_utilization = 0.0
    else:
        effective_utilization = 0.0

    # 指标 3: 尾 bin 利用率（TU）：最后一个容器的利用率
    if n_bins > 0:
        tail_utilization = bins[-1].get_utilization()
    else:
        tail_utilization = 0.0

    print(80 * '_')
    print(f"使用 Bin 总数: {n_bins}, 装入 Item 总数: {total_item_count}")
    print(f"平均决策时间: {average_place_time:.2f} ms, 最大决策时间: {max_place_time:.2f} ms")
    print(f"有效空间利用率 (EU, 前 {n_bins-1} 个容器平均): {effective_utilization:.3f}")
    print(f"尾 bin 利用率 (TU, 最后一个容器): {tail_utilization:.3f}")

    summary_data = [
        ['使用 Bin 总数', n_bins],
        ['装入 Item 总数', total_item_count],
        ['平均决策时间(ms)', f"{average_place_time:.2f}"],
        ['最大决策时间(ms)', f"{max_place_time:.2f}"],
        ['有效空间利用率(EU)', f"{effective_utilization:.3f}"],
        ['尾 bin 利用率(TU)', f"{tail_utilization:.3f}"]
    ]

    # 导出到Excel
    if excel_filename:
        with pd.ExcelWriter(excel_filename, engine='openpyxl') as writer:
            pd.DataFrame(item_data).to_excel(
                writer, sheet_name='Item明细', index=False,
                columns=['Bin', 'Item', '尺寸(cm)', '位置', '方向', '决策时间(ms)']
            )

            pd.DataFrame(bin_data).to_excel(
                writer, sheet_name='Bin统计', index=False,
                columns=['Bin', '装入 Item 数量', '空间利用率']
            )

            pd.DataFrame(summary_data,
                columns=['统计项', '数值']
            ).to_excel(writer, sheet_name='全局统计', index=False)

        print(80 * '_')
        print(f"数据已保存到 {excel_filename}")