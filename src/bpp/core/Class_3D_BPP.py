import numpy as np
from collections import deque

"""3D 装箱核心数据结构。

集中定义 Bin / Item / EMS / EP / HM 以及自适应权重控制器，
供 EMS、EP、HM 三类算法共享。
"""

# Bin类 & Item类 & EMS类 & HM类 & EP类
class Bin:
    """容器对象，维护该容器下的所有状态。"""
    bin_id = 1

    def __init__(self, Length, Width, Height):
        self.id = Bin.bin_id
        Bin.bin_id += 1

        self.L, self.W, self.H = Length, Width, Height

        # EMS 列表
        self.EMSL = [EMS(0, 0, 0, self.L, self.W, self.H)]

        # EP 列表（原点 EP）
        ep0 = EP(0, 0, 0)
        ep0.initialize_RS(self)
        self.EPL = [ep0]

        # 高度图 Hc
        self.Hc = np.zeros((self.L, self.W), dtype=int)

        # 自适应权重控制器
        self.weight_ctrl = AdaptiveWeightController()

        self.placed_items = []
        self.utilization = 0
        # 关闭原因：active（序列结束时仍活跃）、ems_exhausted（Rule 1）、
        # rule2（活跃集满被回收）、single_bin（单箱基线换箱）。
        self.close_reason = "active"

    def get_size(self):
        return self.L, self.W, self.H

    def get_item_count(self):
        return len(self.placed_items)

    def get_utilization(self):
        return sum(item.get_volume() for item in self.placed_items) / (self.L * self.W * self.H)

class Item:
    """待放置物体，包含尺寸、最终姿态与统计信息。"""
    item_id = 1

    def __init__(self, length, width, height):
        self.id = Item.item_id
        Item.item_id += 1
        self.l, self.w, self.h = length, width, height

        # position, orientation
        self.x, self.y, self.z = None, None, None
        self.dl, self.dw, self.dh = None, None, None

        self.orientations = [(self.l, self.w, self.h),(self.w, self.l, self.h)]

        # lrb and rft (x,y,z)
        self.x_min, self.y_min, self.z_min = None, None, None
        self.x_max, self.y_max, self.z_max = None, None, None

        # 决策物品放置所用的时间
        self.place_time = None
        # 决策时的候选数与 EMS 数（用于 ABS 机理分析，可为 None）
        self.n_candidates = None
        self.n_ems = None
        # 本次决策实际扫描过的活跃容器、EMS 与候选位置计数。
        # 计数器在同一物品的多次尝试间累加，直到物品被放入。
        self.n_bins_scanned = None
        self.n_ems_scanned = None
        self.n_positions_scanned = None
        self.n_feasible_scanned = None
        self.n_stable_scanned = None
        self.n_feasible_selected = None
        self.n_stable_selected = None
        # 稳定性分量（1 - 支撑率，越小越稳）与距离分量（x+y+z）
        self.stability_score = None
        self.distance_score = None

    def set_placement(self, placement):
        """设置物品的放置位置和方向，lrb和rft顶点坐标,placement——((ep,orientation),stability_score)"""
        position = placement[0].x, placement[0].y, placement[0].z #placement[0]#
        orientation = placement[1]

        self.x, self.y, self.z = position
        self.dl, self.dw, self.dh = orientation

        self.x_min, self.y_min, self.z_min = position
        self.x_max, self.y_max, self.z_max = (position[i] + orientation[i] for i in range(3))

        # 记录决策时使用的稳定性分数与距离分量，供多目标评估使用。
        self.stability_score = (
            float(placement[2]) if len(placement) > 2 else None
        )
        self.distance_score = float(sum(position))

    def set_place_time(self, time):
        """设置决策出物品放置所用时间"""
        self.place_time = time

    def get_size(self):
        """获取物品尺寸"""
        return self.l, self.w, self.h

    def get_position(self):
        """获取物品的放置位置"""
        return self.x, self.y, self.z

    def get_orientation(self):
        """获取物品的放置方向"""
        return self.dl, self.dw, self.dh

    def get_lrb_coord(self):
        """获取物品的lrb坐标"""
        return self.x_min, self.y_min, self.z_min

    def get_rft_coord(self):
        """获取物品的rft坐标"""
        return self.x_max, self.y_max, self.z_max

    def get_volume(self):
        """获取物品的体积"""
        return self.l * self.w * self.h

    def get_place_time(self):
        """获取决策出物品放置所用时间"""
        return self.place_time

class EMS:
    """空最大空间（Empty Maximal Space）。"""
    def __init__(self, x, y, z ,x_max, y_max, z_max):
        # lrb and rft (x,y,z)
        self.x, self.y, self.z = x, y, z
        self.x_max, self.y_max, self.z_max = x_max, y_max, z_max

        # l, w, h
        self.l = self.x_max - self.x
        self.w = self.y_max - self.y
        self.h = self.z_max - self.z

        # volume and min_dimension
        self.volume = self.l * self.w * self.h
        self.min_dimension = min(self.l, self.w, self.h)

class EP:
    """极端点（Extreme Point），并记录该点的剩余空间。"""
    def __init__(self, x, y, z):

        # EP 的坐标位置
        self.x = x
        self.y = y
        self.z = z

        # 剩余空间(RS)
        self.RS_x = None
        self.RS_y = None
        self.RS_z = None
        self.RS_volume = None
        self.RS_min_dimension = None

    def set_RS(self, RS_x = None, RS_y = None, RS_z = None):
        """设置极端点的剩余空间"""
        if RS_x is not None:
            self.RS_x = RS_x
        if RS_y is not None:
            self.RS_y = RS_y
        if RS_z is not None:
            self.RS_z = RS_z

    def set_RS_volume_min_dimension(self):
        """计算极端点剩余空间的体积和最小维度"""
        if None not in (self.RS_x, self.RS_y, self.RS_z):
            self.RS_volume = self.RS_x * self.RS_y * self.RS_z
            self.RS_min_dimension = min(self.RS_x, self.RS_y, self.RS_z)
        else:
            self.RS_volume = None
            self.RS_min_dimension = None

    def initialize_RS(self, bin):
        """根据容器尺寸初始化极端点剩余空间"""
        self.RS_x = bin.L - self.x
        self.RS_y = bin.W - self.y
        self.RS_z = bin.H - self.z
        self.set_RS_volume_min_dimension()

class HM:
    """高度图候选位置。"""
    def __init__(self, x, y, z):
        self.x = x
        self.y = y
        self.z = z

class AdaptiveWeightController:
    """自适应更新三目标权重的轻量控制器。"""
    def __init__(self, a0=0.5, b0=0.25, c0=0.25, lr=0.05, memory_len=10,
                 enabled=True, warmup=3, eps=0.0, w_min=0.0, w_max=1.0,
                 momentum=0.0, blend=0.0, anchor=(0.1, 0.1, 0.8)):
        """
        自适应权重控制器，所有三个指标都可动态调整
        a, b, c 初始权重
        lr: 学习率
        memory_len: 用于计算平均值的历史长度
        enabled: 关闭时保持初始权重（用于固定权重基线）
        warmup: 历史不足该步数时不更新（默认 3，与旧行为一致）
        eps: total_delta <= eps 时跳过更新，避免除零
        w_min/w_max: 权重投影区间（默认 0/1，即不限制）
        momentum: 标准动量系数（0 表示关闭）
        """
        self.a = a0
        self.b = b0
        self.c = c0
        self.lr = lr
        self.enabled = enabled
        self.warmup = warmup
        self.eps = eps
        self.w_min = w_min
        self.w_max = w_max
        self.momentum = momentum
        self.blend = blend
        self.anchor = anchor
        self.velocity = (0.0, 0.0, 0.0)
        self.history = deque(maxlen=memory_len)  # 存储最近指标归一化值
        self.all_history = {
            'a': [],
            'b': [],
            'c': [],
        }

        self.record()

    def record(self):
        """把当前权重写入历史。"""
        self.all_history['a'].append(self.a)
        self.all_history['b'].append(self.b)
        self.all_history['c'].append(self.c)

    def _project(self):
        """把权重投影到 [w_min, w_max] 且和为 1（迭代裁剪）。

        对默认区间 [0, 1]，第一次裁剪后总和已为 1，行为与旧代码一致。
        对紧区间（如 [0.05, 0.9]），迭代把超出部分重新分配给未固定的
        维度，保证投影后的权重仍满足上下界。
        """
        weights = [self.a, self.b, self.c]
        total = sum(weights)
        if total <= 0:
            return
        weights = [value / total for value in weights]

        for _ in range(20):
            clipped = [
                min(max(value, self.w_min), self.w_max) for value in weights
            ]
            excess = sum(clipped) - 1.0
            if abs(excess) < 1e-12:
                weights = clipped
                break
            free = [
                index
                for index, value in enumerate(clipped)
                if self.w_min < value < self.w_max
            ]
            if not free:
                weights = clipped
                break
            share = excess / len(free)
            weights = clipped
            for index in free:
                weights[index] -= share

        self.a, self.b, self.c = weights

    def update(self, norms):
        """
        根据最近指标变化趋势更新权重
        norm_*: 归一化后的指标值 (0..1, 越小越好)
        越大说明指标变差，需要增加权重
        """
        if not self.enabled:
            return
        self.history.append(norms)
        if len(self.history) < self.warmup:
            return  # 不足以更新

        # 最近历史平均
        avg_u = np.mean([x[0] for x in self.history])
        avg_s = np.mean([x[1] for x in self.history])
        avg_d = np.mean([x[2] for x in self.history])

        # 越大说明指标变差，需要增大权重
        delta_u, delta_s, delta_d = avg_u, avg_s, avg_d
        total_delta = delta_u + delta_s + delta_d
        if total_delta <= self.eps:
            return  # 退化情形：保持当前权重，避免除零

        # 目标权重
        target_a = delta_u / total_delta
        target_b = delta_s / total_delta
        target_c = delta_d / total_delta

        if self.momentum > 0.0:
            # 标准动量：v_t = beta * v_{t-1} + (1-beta) * delta_t
            deltas = (target_a - self.a, target_b - self.b, target_c - self.c)
            self.velocity = tuple(
                self.momentum * v + (1.0 - self.momentum) * d
                for v, d in zip(self.velocity, deltas)
            )
            self.a += self.lr * self.velocity[0]
            self.b += self.lr * self.velocity[1]
            self.c += self.lr * self.velocity[2]
        else:
            # 动态更新，学习率控制更新速度（旧行为）
            self.a += self.lr * (target_a - self.a)
            self.b += self.lr * (target_b - self.b)
            self.c += self.lr * (target_c - self.c)

        # 投影 + 归一化
        self._project()

        self.record()

    def get_weights(self):
        """返回当前三项权重。

        当 ``blend > 0`` 时，输出是固定锚点与自适应权重的凸组合：
        ``(1 - blend) * anchor + blend * awc``。这限制了自适应控制器
        的偏离幅度，保留固定权重的稳健性。
        """
        if self.blend <= 0.0:
            return self.a, self.b, self.c
        weights = tuple(
            (1.0 - self.blend) * self.anchor[index] + self.blend * value
            for index, value in enumerate((self.a, self.b, self.c))
        )
        total = sum(weights)
        if total <= 0:
            return self.a, self.b, self.c
        return tuple(value / total for value in weights)