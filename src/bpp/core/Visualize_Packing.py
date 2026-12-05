import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

"""离线 3D 可视化工具。

用于把每个 Bin 的装载结果绘制为立方体堆叠图，并附加权重变化曲线。
"""

def visualize_packing(bins):
    """逐个 Bin 渲染 3D 装箱结果。"""
    for bin in bins:
        fig = plt.figure(figsize=(10, 8))
        ax = fig.add_subplot(111, projection='3d')

        bin_id = bin.id
        # 设置箱体范围
        L, W, H = bin.get_size()
        ax.set_xlim([0, W])
        ax.set_ylim([L, 0])
        ax.set_zlim([0, H])
        # 设置坐标轴标签
        ax.set_xlabel("W", fontsize=12)
        ax.set_ylabel("L", fontsize=12)
        ax.set_zlabel("H", fontsize=12)
        ax.set_title(f"Bin {bin_id}", fontsize=14)

        # 显示网格
        ax.grid(False)

        ax.set_xticklabels([])
        ax.set_yticklabels([])
        ax.set_zticklabels([])

        # 画出箱体的边界线
        box_edges = [
            [(0, 0, 0), (0, L, 0)],  # 底四边
            [(0, L, 0), (W, L, 0)],
            [(W, L, 0), (W, 0, 0)],
            [(W, 0, 0), (0, 0, 0)],
            [(0, 0, H), (0, L, H)],  # 顶四边
            [(0, L, H), (W, L, H)],
            [(W, L, H), (W, 0, H)],
            [(W, 0, H), (0, 0, H)],
            [(0, 0, 0), (0, 0, H)],  # 侧四棱
            [(0, L, 0), (0, L, H)],
            [(W, L, 0), (W, L, H)],
            [(W, 0, 0), (W, 0, H)],
        ]
        for edge in box_edges:
            ax.plot3D(*zip(*edge), color="black", linewidth=1)

        # 绘制物品
        for item in bin.placed_items:
            x_min, y_min, z_min = item.get_lrb_coord()
            x_max, y_max, z_max = item.get_rft_coord()

            vertices = [
                [y_min, x_min, z_min], [y_min, x_max, z_min], [y_max, x_max, z_min], [y_max, x_min, z_min],
                [y_min, x_min, z_max], [y_min, x_max, z_max], [y_max, x_max, z_max], [y_max, x_min, z_max]
            ]

            faces = [
                [vertices[j] for j in [0, 1, 2, 3]], [vertices[j] for j in [4, 5, 6, 7]],
                [vertices[j] for j in [0, 1, 5, 4]], [vertices[j] for j in [2, 3, 7, 6]],
                [vertices[j] for j in [1, 2, 6, 5]], [vertices[j] for j in [4, 7, 3, 0]]
            ]

            color = np.random.rand(3, )  # 随机颜色
            ax.add_collection3d(Poly3DCollection(faces, alpha=0.6, linewidths=1, edgecolors='black', facecolors=color))

        plot_weight_curves(bin)

    plt.show()


def draw_bin_data(ax, data, elev=None, azim=None):
    """根据序列化的 Bin 数据绘制到指定的 3D 坐标轴。"""
    L = data["size"]["L"]
    W = data["size"]["W"]
    H = data["size"]["H"]

    ax.set_xlim([0, W])
    ax.set_ylim([0, L])
    ax.set_zlim([0, H])
    ax.set_box_aspect([max(W, 1), max(L, 1), max(H, 1)])
    if elev is not None or azim is not None:
        ax.view_init(elev=elev, azim=azim)
    ax.set_xlabel("宽度")
    ax.set_ylabel("长度")
    ax.set_zlabel("高度")
    ax.set_title(f"利用率={data['utilization']:.3f}")

    edges = [
        [(0, 0, 0), (W, 0, 0)], [(W, 0, 0), (W, L, 0)], [(W, L, 0), (0, L, 0)], [(0, L, 0), (0, 0, 0)],
        [(0, 0, H), (W, 0, H)], [(W, 0, H), (W, L, H)], [(W, L, H), (0, L, H)], [(0, L, H), (0, 0, H)],
        [(0, 0, 0), (0, 0, H)], [(W, 0, 0), (W, 0, H)], [(W, L, 0), (W, L, H)], [(0, L, 0), (0, L, H)],
    ]
    for edge in edges:
        ax.plot3D(*zip(*edge), color="black", linewidth=1)

    for item in data["items"]:
        x_min, y_min, z_min = item["lrb"]
        x_max, y_max, z_max = item["rft"]
        vertices = [
            [x_min, y_min, z_min], [x_min, y_max, z_min], [x_max, y_max, z_min], [x_max, y_min, z_min],
            [x_min, y_min, z_max], [x_min, y_max, z_max], [x_max, y_max, z_max], [x_max, y_min, z_max],
        ]
        faces = [
            [vertices[j] for j in [0, 1, 2, 3]], [vertices[j] for j in [4, 5, 6, 7]],
            [vertices[j] for j in [0, 1, 5, 4]], [vertices[j] for j in [2, 3, 7, 6]],
            [vertices[j] for j in [1, 2, 6, 5]], [vertices[j] for j in [0, 3, 7, 4]],
        ]
        rng = np.random.default_rng(int(item["id"]))
        ax.add_collection3d(
            Poly3DCollection(
                faces,
                alpha=0.78,
                linewidths=0.8,
                edgecolors="black",
                facecolors=rng.random(3),
            )
        )

def plot_weight_curves(bin):
    """绘制当前 Bin 的自适应权重演化曲线。"""
    hist = bin.weight_ctrl.all_history

    a = hist['a']
    b = hist['b']
    c = hist['c']

    x = range(len(a))  # 放置步数

    plt.figure(figsize=(8, 5))
    plt.plot(x, a, label='a (Fill)', linewidth=2)
    plt.plot(x, b, label='b (Stability)', linewidth=2)
    plt.plot(x, c, label='c (Distance)', linewidth=2)

    plt.xlabel("Placement index", fontsize=12)
    plt.ylabel("Weight value", fontsize=12)
    plt.title(f"Adaptive Weight Evolution (Bin {bin.id})", fontsize=14)

    plt.legend()
    plt.grid(True, linestyle='--', alpha=0.5)
    plt.tight_layout()