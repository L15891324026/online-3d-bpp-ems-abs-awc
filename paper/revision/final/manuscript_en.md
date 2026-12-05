%% Title Active Bins and Adaptive Weights: A Two-Layer EMS Approach for Online 3D Bin Packing

%% Author Weizuo Liu, Jingshuai Yang*

%% Normal School of Automobile, Chang’an University, Xi’an 710064, China

%% Normal *Corresponding author. E-mail: 2025122069@chd.edu.cn

%% Abstract Title Abstract

%% Abstract In online three-dimensional (3D) bin packing, items arrive one by one and future information is unavailable; decisions must be made within milliseconds and cannot be revised. Reducing the number of containers directly lowers warehousing and transportation costs. A typical heuristic based on empty maximal spaces (EMS) keeps only one active bin and uses fixed scoring weights; a bin is closed prematurely when the current item does not fit, and the weights cannot adapt to different item distributions. This paper proposes an active bin strategy (ABS) and an adaptive weight controller (AWC) on top of EMS under a strict online setting. ABS allows multiple bins to remain active, opens new bins on demand, and retires a bin when the active set is full; AWC adjusts the weights of multiple scoring criteria based on recent placement feedback. On datasets with seven heterogeneity levels and ten arrival sequences per level, ABS reduces the used bin count by about 23% and improves the effective bin utilization by 0.138 relative to a single bin; the benefit diminishes after the maximum number of active bins exceeds three. AWC shows no significant difference from fixed weights on spatial metrics, but increases the dynamic stacking pass rate from 56/70 to 69/70. These results indicate that multiple active bins are a robust lever for reducing bin count, and that adaptive weights can improve physical feasibility; they provide guidance for container management and weight design in online packing systems.

%% Keywords online three-dimensional bin packing; empty maximal spaces; adaptive weight control; active bin strategy

# 1 Introduction

Packing is a key link between warehousing and transportation. The packing plan directly determines how much transport space is used, which in turn affects the number of vehicles, the number of trips, and logistics costs. The three-dimensional (3D) bin packing problem requires packing all items into as few containers as possible while satisfying container boundaries, non-overlap, and placement stability. The problem is NP-hard (Martello et al., 2000). Practical systems need decisions within milliseconds, so online scenarios usually adopt heuristics rather than exact methods.

The core constraint of online 3D bin packing is incomplete information: items arrive one by one, and when deciding on the current item the algorithm knows only that item and the already placed structure, not the sizes, quantities, or order of future items; once a placement is made, it cannot be revised. This setting excludes global reordering, block construction, and backtracking. The algorithm can maintain only a local state on the placed structure. Online heuristics therefore focus on how to represent residual space and how to select a placement.

Extreme point methods (EPs; Crainic et al., 2008) and empty maximal spaces (EMS; Ha et al., 2017) are representative online 3D bin packing approaches. They are computationally efficient and interpretable, and they meet real-time requirements. A typical EMS implementation keeps only one active bin: when the current item does not fit, the bin is closed even if it still has room for smaller items; after a new bin is opened, the residual space of the old bin is wasted. Placement scoring usually combines multiple objectives with fixed weights, whereas the relative importance of these objectives varies with the item distribution. The former is a container-layer problem, and the latter is a scoring-layer problem.

Existing research addresses these limitations from different directions. Look-ahead, buffering, and unpacking strategies improve packing quality by acquiring future information, temporarily storing items, or allowing backtracking (Ali et al., 2024; Zhao et al., 2021); deep reinforcement learning (DRL) learns placement policies through training and achieves high-quality solutions in some settings. These methods rely on additional information, storage, backtracking, or training resources, which goes beyond the strict online setting. Multiple containers have appeared in online 3D packing heuristics, but they usually assume unbounded container availability; bounded-space theory limits the number of open bins but targets one-dimensional or d-dimensional structured packing and does not address 3D EMS fragmentation (Csirik & Johnson, 2001). Adaptive weights and hyper-heuristics have been studied extensively, but there is a lack of evaluation under the same container policy and initial weights for both spatial efficiency and physical feasibility.

This paper uses EMS to model container space, introduces an active bin strategy and an adaptive weight controller, and addresses the following three research questions (RQs).

RQ1: Under the same placement rule, does allowing multiple active bins improve packing quality over a single bin?

RQ2: How does the bin-count benefit vary with the maximum number of active bins, and where does it saturate?

RQ3: Compared with fixed weights, does the adaptive weight controller improve spatial efficiency or physical feasibility?

The main contributions are twofold. First, an active bin strategy is proposed, and the bin-count benefit of multiple active bins and the saturation behavior of the maximum number of active bins are characterized, providing a basis for choosing the active-bin limit in online systems. Second, an adaptive weight controller is designed; it is neutral on spatial metrics but improves the physical feasibility of packing plans.

# 2 Related Work

Decisions in online 3D bin packing have two layers: selecting a placement inside a bin, and selecting which bin receives the current item. Existing research focuses on the first layer and designs placement rules around container space modeling; research on the container layer and the scoring-weight layer is relatively fragmented.

## 2.1 Three-Dimensional Bin Packing and Container Loading

Three-dimensional bin packing is an NP-hard combinatorial optimization problem (Martello et al., 2000). Offline studies usually assume that the complete item set is known and adopt exact methods, tree search, block loading, or metaheuristics; Bortfeldt and Wäscher (2013), Wäscher et al. (2007), and Zhao et al. (2016) provide systematic reviews. Martello et al. (2000) present lower bounds and branch-and-bound, while Lodi et al. (2002) and Martello et al. (2007) study heuristics and robot-packable variants. Metaheuristics include tabu search (Liu et al., 2011), genetic and biased random-key methods (Gonçalves & Resende, 2013), GRASP/VND (greedy randomized adaptive search procedure/variable neighborhood descent; Lim et al., 2012; Zhang et al., 2012), differential evolution (Li & Zhang, 2015), and block loading (Liu et al., 2015). These methods obtain high-quality solutions offline, but their item ordering, reordering, and local search all depend on complete information.

Online 3D bin packing sees only the currently arriving item, and decisions must be made immediately and cannot be revised. This information constraint changes algorithm design: global reordering, block construction, and backtracking are no longer available, and the algorithm can maintain only a local state on the placed structure.

## 2.2 Online Three-Dimensional Bin Packing Heuristics

Online placement heuristics maintain a local spatial structure of the container to support immediate decisions. Extreme point methods (EPs; Crainic et al., 2008), building on the corner-point concept (Lodi et al., 2002; Martello et al., 2000, 2007), maintain the extreme points of the current packing structure and select a placement among these candidates according to an evaluation function. EPs are simple and fast, and are suitable for online scenarios. Empty maximal spaces (EMS; Ha et al., 2017) maintain the set of maximal empty boxes that are not contained in any other empty box, treat each EMS as a potential placement region, and select a placement according to an evaluation function. Compared with EPs, EMS characterizes the residual space more accurately and usually achieves better space utilization. The maximal-space algorithm of Parreño et al. (2008) provides an offline prototype for EMS; Ha et al. (2017) extend it to online 3D container loading with dynamically arriving items. Height-map minimization (HM; Wang & Hauser, 2022) describes the packing state with a height map of the container floor and selects the lowest feasible placement in a two-dimensional projection, obtaining compact layouts at low computational cost. These heuristics share three properties: they maintain a local spatial state, do not rely on future items, and support sequential arrival.

## 2.3 Methods That Relax the Online Constraints

One line of research improves packing quality by relaxing the strict online constraints. Look-ahead strategies acquire information about several future items and perform local offline optimization for the current decision; buffer strategies temporarily store arrived but unpacked items and reorder or combine them; unpacking strategies allow placed items to be removed and repositioned, introducing limited backtracking (Ali et al., 2024; Yang et al., 2024; Zhao et al., 2021). These methods reduce the cumulative effect of early mistakes, but they rely on additional sensing, storage, or operational capabilities.

Ali et al. (2024) study semi-online 3D packing with full look-ahead: all item information is known, but items must be packed immediately in their arrival order and cannot be reordered. They develop a set of complementary online 3D packing heuristics and use supervised learning to build an algorithm selection framework that predicts the most suitable heuristic from instance features. This work treats algorithm selection as the decision problem and represents the algorithm-selection direction in online 3D packing.

## 2.4 Learning-Based Policies

DRL formulates online packing as a sequential decision problem: the state encodes the current container and item, the action corresponds to a placement position and orientation, and a policy network learns placement rules through rewards. Duan et al. (2019) formulate 3D packing as a Markov decision process, combine Q-learning and actor-critic learning, and introduce collision-free and stability constraints. Hu et al. (2020) propose TAP-Net, which uses a priority graph to encode occlusion and reachability constraints between items and combines an attention mechanism to coordinate transportation and packing. Zhao et al. (2021) introduce a feasibility mask in an actor-critic framework to filter invalid placements and use action decomposition to reduce the high-resolution action space. Xiong et al. (2024) propose the Transformer-based GOPT to improve the generalization of online 3D bin packing; Yang et al. (2024) integrate heuristics with DRL, and Zhou et al. (2024) incorporate object rearrangement into a DRL framework. Learning-based methods obtain high-quality policies within the training distribution, but their performance depends on training data, reward design, and distribution coverage; deployment is costly in strict online settings with distribution shift and high interpretability requirements.

## 2.5 Bounded-Space and Multi-Container Strategies

The work closest to ABS is bounded-space online bin packing. Classical bounded-space algorithms limit the number of simultaneously open bins to a constant K, and a closed bin is never reopened (Csirik & Johnson, 2001). Harmonic-type algorithms classify items by size, use dedicated bins, keep O(1) open bins, and achieve a competitive ratio close to 1.69 (Lee & Lee, 1985); multidimensional extensions use harmonic or structured packings and derive asymptotic competitive ratios (Epstein & van Stee, 2005). These results establish the worst-case theory of bounded space, but their models are one-dimensional or d-dimensional capacity models with structured packings; they do not address EMS fragmentation or 3D geometric feasibility. Applied online 3D heuristics also maintain multiple containers, but they usually do not limit the number of simultaneously active containers. Ha et al. (2017) assume that enough containers are available for the whole item sequence and minimize the number or cost of containers used; Ali et al. (2024) explicitly adopt an unbounded-space setting and open a new container when the current containers lack space.

## 2.6 Adaptive Weights and Hyper-Heuristics

Placement scoring in EMS, EPs, and HM usually combines multiple optimization criteria, and the weights are often fixed. Fixed weights have two problems: the optimal weights differ across item distributions, and the relative emphasis on multiple objectives changes between the early and late stages of packing. Hyper-heuristics and adaptive operator selection address this uncertainty by selecting low-level heuristics or parameters online (Burke et al., 2013; Fialho et al., 2010). These methods usually maintain multiple low-level operators, allocate selection probabilities according to historical performance, and provide regret bounds or convergence analysis.

This paper studies two strategy components within a strict online EMS framework. The container layer changes the number of simultaneously active bins to measure the bin-count benefit of multiple active bins and its variation with K_max. The scoring-weight layer adjusts scoring weights under the same container policy to compare adaptive and fixed weights in terms of spatial efficiency and physical feasibility.

# 3 Problem and Method

## 3.1 Problem Description

Consider a rectangular container of size L × W × H. The origin O=(0,0,0) is the bottom vertex farthest from the robot base; the X, Y, and Z axes follow the length, width, and height directions, respectively. Container coordinates and item placement are shown in Figure 1. Items arrive as a sequence I={i_1,i_2,…,i_N}, and item i_t has size (l_t,w_t,h_t). When deciding on i_t, the algorithm can use only the information set

$$
\mathcal{I}_t=\{i_t\}\cup\{p_1,\dots,p_{t-1}\}\cup\Theta,
$$

where p_j is the placement of an already placed item, and Θ={L,W,H,d_min,v_min} contains problem-class parameters. Information about future items is unavailable; d_min and v_min are fixed before the sequence is observed and do not come from future items. An arriving item must be placed immediately, and the placement cannot be revised.

A placement must satisfy the following constraints:

a) Boundary constraint: the item lies completely inside the container.
b) Non-overlap constraint: no two items overlap.
c) Orthogonality constraint: item edges are parallel or perpendicular to container edges.
d) Orientation constraint: items remain upright and may rotate only around the vertical axis.
e) Stability constraint: the item is effectively supported.

The primary objective is to minimize the number of used containers, and the effective bin utilization is a secondary indicator. Both indicators are defined in Section 4.3.

![](figures/fig_packing.png){width=8.3cm}

%% Image Caption **Figure 1** Packing diagram: container coordinates and item placement.

## 3.2 Method Framework

The algorithm has three layers: EMS candidate generation, adaptive weight control (AWC), and active bin strategy (ABS). EMS maintains the residual space of a container and generates candidate placements; AWC adjusts the weights of multiple scoring criteria; ABS decides how many active containers to keep and when to retire one. The three layers are connected as follows: ABS determines the currently available container set, EMS generates candidates inside the selected container, and AWC adjusts the candidate scoring weights. The overall procedure is given in Algorithm 1.

```text
Algorithm 1: Online packing with ABS and AWC
Input: container size (L, W, H), item sequence I, K_max, AWC parameters
Output: packed bins

1:  active <- [new_bin(L, W, H)]
2:  packed_bins <- []
3:  for each item x_t in I do
4:      placed <- false
5:      while not placed do
6:          for each bin b in active, in creation order do
7:              C <- generate_candidates(b, x_t)
8:              if C is not empty then
9:                  score each candidate in C with current weights
10:                 place x_t at the best candidate
11:                 update EMS list of b
12:                 update AWC with the selected signal
13:                 if EMS list of b is empty then
14:                     packed_bins <- packed_bins + [b]
15:                     active <- active \ {b}
16:                     active <- active + [new_bin(L, W, H)]
17:                 end if
18:                 placed <- true
19:                 break
20:             end if
21:         end for
22:         if not placed then
23:             if |active| < K_max then
24:                 active <- active + [new_bin(L, W, H)]
25:             else
26:                 b_retire <- argmax_{b in active} utilizationb
27:                 packed_bins <- packed_bins + [b_retire]
28:                 active <- active \ {b_retire}
29:                 active <- active + [new_bin(L, W, H)]
30:             end if
31:         end if
32:     end while
33: end for
34: packed_bins <- packed_bins + active
35: return non-empty bins in packed_bins
```

## 3.3 Candidate Generation and Evaluation

**EMS generation and update.** EMS is generated and updated by the difference process (Lai & Chan, 1997) and an elimination rule (Gonçalves & Resende, 2013). An EMS whose minimum side is below d_min or whose volume is below v_min is removed during this process.

**Candidate generation.** For each EMS in the selected container, the two horizontal orientations of the item are enumerated. A candidate must satisfy the boundary and non-overlap constraints and is then filtered for stability. Stability is checked by a support-centroid method (Ramos et al., 2016). Let (B_t) be the bottom face of the candidate item at height (z_t). For each placed item q whose top face is at (z_t), let (R_q) be the intersection rectangle between (B_t) and the top face of q in the (XY) plane. The support point set is (S_t=∪_q{text{corners of }R_q}), and the support area is (A_t=sum_q mathrm{area}(R_q)), clipped to the bottom area. If (|S_t|ge 4) and the projection of the item’s center of gravity lies inside the convex hull of (S_t), the candidate passes the stability filter; otherwise, it is removed.

**Evaluation function.** A candidate that passes the filter is scored by three criteria, all of which are “smaller is better.”

Space utilization:

$$
f_u=\frac{l_e-d_l}{l_e}+\frac{w_e-d_w}{w_e}+\frac{h_e-d_h}{h_e},
$$

where (l_e,w_e,h_e) is the EMS size and (d_l,d_w,d_h) is the item size in the chosen orientation.

Stability:

$$
f_s=\frac{S_{\text{bottom}}-A_t}{S_{\text{bottom}}},
$$

where S_bottom is the bottom area of the item. A smaller (f_s) indicates a larger support ratio.

Origin-distance (collision-avoidance) heuristic:

$$
f_d=x_t+y_t+z_t,
$$

where (x_t,y_t,z_t) is the lower-left-back vertex of the item. The origin O is the bottom vertex farthest from the robot base; therefore, a smaller (f_d) places the item closer to the origin and farther from the robot, leaving more free space on the robot side.

The three criteria have different scales, so min-max normalization is performed within the current candidate set:

$$
\f̃=\frac{f-f_{\min}}{f_{\max}-f_{\min}}.
$$

If f_max = f_min, f̃ = 0.5. The composite score is

$$
s=\α \f̃_u+\β \f̃_s+\γ \f̃_d,
$$

where α, β, γ ≥ 0 and α + β + γ = 1. The candidate with the smallest s is selected.

## 3.4 Adaptive Weight Control

Fixed weights cannot adapt to different item distributions and packing stages. AWC is a compensation mechanism: a criterion that persistently performs poorly receives a higher weight so that subsequent decisions prioritize improving it. AWC acts on the scoring layer; candidate generation, stability filtering, and container selection remain unchanged.

After each successful placement, the percentile rank of the selected candidate within the current candidate set is recorded:

$$
r_t=(r_u,r_s,r_d)\in[0,1]^3,
$$

where 0 means the criterion is the best among the candidates and 1 means the worst. The rank is computed within a step but is comparable across decision steps. AWC maintains a history window (H_t) of at most m recent signals and computes the window mean

$$
\bar r_t=\frac{1}{|H_t|}\sum_{r\in H_t}r.
$$

A larger mean indicates that the criterion has persistently performed poorly in recent packing and should receive a higher weight. The target weights are

$$
q_t=\frac{\bar r_t}{\sum_{j}\bar r_{t,j}}.
$$

If Σ_j r̄_{t,j} = 0, the current weights are kept to avoid division by zero. The weights are updated toward the target with learning rate η:

$$
w_{t+1}=w_t+\eta(q_t-w_t).
$$

After the update, the weights are normalized so that Σ_j w_{t+1,j} = 1. If lower and upper bounds are enabled, the weights are further projected onto ([w_{min},w_{max}]^3). Before the warm-up period is complete, only the history is accumulated and the weights are not updated.

```text
Algorithm 2: AWC weight update
Input: selected rank vector r_t, weights w, window m, learning rate η,
       warmup, epsilon, bounds w_min and w_max
Output: updated weights w

1: append r_t to history
2: if |history| < warmup then return w
3: if |history| > m then drop the oldest entry
4: d <- mean(history)
5: if sumd <= epsilon then return w
6: target <- d / sumd
7: w <- w + η * (target - w)
8: project w to [w_min, w_max] and normalize to sum 1
9: return w
```

**Proposition 1 (Boundedness of weights).** If the target (q_t) lies on the simplex (Δ²={w ∈ R^3_{ge0}:Σ_j w_j=1}), then the update

$$
w_{t+1}=(1-\eta)w_t+\eta q_t
$$

also lies on (Δ²). If the weights are further projected onto ([w_{min},w_{max}]^3), then (w_{t+1}) remains in this compact set.

Proof: (w_{t+1}) is a convex combination of (w_t) and (q_t); a convex combination preserves nonnegativity and unit sum, so the result remains on the simplex. Projection restricts each component to the given interval and renormalizes the result, so the weights remain in ([w_{min},w_{max}]^3).

The target (q_t) comes from a moving average and changes during packing. The above property ensures that the weights remain in a valid range over long runs, and the learning rate η controls the size of each update.

## 3.5 Active Bin Strategy

At any time t, the active bin set is

$$
B(t)=\{B_1,B_2,\dots,B_K\},\quad K\le K_{\max},
$$

where K_max is the maximum number of active bins. An example of active bins is shown in Figure 2. Each active bin maintains its own EMS list and AWC. For each arriving item, the algorithm traverses the active bins in creation order:

a) Generate candidates in the current bin and keep those satisfying the boundary, non-overlap, and stability constraints;
b) If candidates are non-empty, place the item at the highest-scoring candidate and stop searching;
c) Only when no active bin has a candidate, trigger bin retirement or creation.

![](figures/fig_active_bins.png){width=8.3cm}

%% Image Caption **Figure 2** Example of active bins: conveyor, robotic arm, and multiple active containers.

A bin is retired according to the following rules:

**Rule 1: EMS exhaustion.** When the EMS list of a bin is empty, the bin is removed from the active set and added to the final solution, and a new bin is created.

**Rule 2: Active set full.** If (|Bt|=K_max) and the current item cannot be placed in any active bin, the bin with the highest space utilization is retired:

$$
b^\star=\arg\max_{b\in Bt} Ub,
$$

where (Ub) is the ratio of the total volume of items in bin b to the bin volume. After retirement, a new bin is created and its EMS list and AWC are initialized.

## 3.6 Complexity

Consider a container with E EMSs and P placed items, a stability-check cost of S, and two horizontal orientations per item. A candidate scan enumerates (OE) EMSs and two orientations; each candidate requires an overlap test (OP) and a stability check (OS). Thus, the candidate-generation cost for one container is (O(E(P+S))). With at most K_max active bins and N items, the worst case is (O(NK_maxE(P+S))). EMS updating includes residual-space generation and geometric deduplication, with cost (O(E^2)).

## 3.7 Parameter Settings

The algorithm parameters are listed in Table 1.

%% Table Caption **Table 1** Algorithm parameters

| Symbol | Value |
|---|---|
| η | 0.05 |
| m | 10 |
| w_up | 3 |
| α, β, γ | 0.4/0.4/0.2 |
| K_max | 3 |

%% Table Note Note: η, m, and α, β, γ are determined by preliminary experiments; the settings and results are given in Appendix A.

# 4 Experiments and Results

## 4.1 Experimental Setup

Experiments were run on a computer with an AMD Ryzen 7 5800H processor (3.2 GHz) and 16 GB of memory, running Windows 11. The algorithm was implemented in Python and mainly relies on NumPy and other basic scientific computing libraries.

## 4.2 Datasets

To ensure that all items can in principle be packed exactly into M containers without redundant space and to avoid oversimplified packing scenarios, item sets were generated by an improved random recursive cutting method. A large block of size L × W × H is used as the initial block and is first coarsely cut: the largest block is repeatedly selected and cut along its longest dimension until every block satisfies (l, w, z ≤ min(L,W,H)/2), or the number of blocks reaches a target T. Fine cutting follows: at each step, with probability p, the largest block and its longest cuttable dimension are selected; otherwise, a block and a cuttable dimension are selected at random. The cutting ratio follows (N(0.5, σ_p)), is clipped to ([0.1,0.9]), and is rounded to an integer ratio, where (σ_p = 0.02 + 0.45(1-p)). Both resulting blocks must have side lengths no smaller than d_min, and cutting stops when exactly T blocks are obtained. If no block can be cut, cutting stops and the block count is reported. The T generated blocks are replicated M times to form the corresponding dataset.

To better reflect practical online packing, a random item-selection strategy is used to shuffle the dataset and generate the packing sequence for each run. The strategy is based on roulette-wheel selection: the fitness of each item class is set to “the number of remaining items in that class divided by the current total number of remaining items,” and this fitness is used as the selection probability. The next item is selected from the dataset according to this probability. This mechanism gives classes with more remaining items a higher chance of being selected while still giving classes with fewer remaining items a chance, ensuring randomness and diversity in the packing order and matching the random arrival of items in practical scenarios.

Unless otherwise stated, the parameters in Table 2 are used to generate datasets and random arrival sequences.

%% Table Caption **Table 2** Dataset parameters

| Parameter | Value |
|---|---|
| Container L × W × H | 100 × 100 × 100 |
| T/M | 64/2 |
| p | 0.05–0.95 |
| Cutting seed | 46 |
| Shuffling seed | 1–10 |

The characteristics of the seven heterogeneity levels are listed in Table 3. The coefficient of variation (CV) is the ratio of the standard deviation to the mean of the corresponding indicator; a larger CV indicates a larger difference in that indicator. CV_v is the coefficient of variation of item volume and reflects the relative dispersion of item volume within the dataset. CV_s is the coefficient of variation of (L+W+H) and reflects the relative dispersion of the overall linear size. CV_AR is the coefficient of variation of the aspect ratio (AR), which measures the diversity of item shapes, where (AR=max(l_i,w_i,h_i)/min(l_i,w_i,h_i)). AR_mean reflects the average shape bias: as AR approaches 1, items become more cubic; as AR increases, items become more elongated or flat.

%% Table Caption **Table 3** Dataset characteristics

| p | CV_v | CV_s | CV_AR | AR_mean |
|---:|---:|---:|---:|---:|
| 0.05 | 0.996 | 0.347 | 0.437 | 2.806±1.226 |
| 0.20 | 0.802 | 0.288 | 0.444 | 2.730±1.213 |
| 0.35 | 0.659 | 0.223 | 0.385 | 2.709±1.043 |
| 0.50 | 0.645 | 0.215 | 0.375 | 2.413±0.906 |
| 0.65 | 0.508 | 0.189 | 0.352 | 2.274±0.801 |
| 0.80 | 0.289 | 0.096 | 0.279 | 1.919±0.534 |
| 0.95 | 0.199 | 0.068 | 0.148 | 1.229±0.182 |

## 4.3 Evaluation Metrics and Statistical Protocol

In multi-bin online packing, the last opened container may have a much lower space utilization than the other containers because the item sequence ends. This container is called the tail bin, and the remaining containers are effective bins. To describe packing performance accurately, three metrics are used: used bin count (UBC), effective bin utilization (EBU), and average decision time (AT).

The statistical unit is the heterogeneity level p. The ten arrival sequences of each level are averaged first, yielding seven paired level means. Paired comparisons report the Hodges–Lehmann (HL) shift estimate, the 95% distribution-free confidence interval (CI), the exact two-sided Wilcoxon signed-rank (P_W) value, and the matched-pairs rank-biserial correlation (ρ_rb). The significance level is 0.05. For the paired simulation, the McNemar exact test reports P_M.

## 4.4 Results and Analysis

### 4.4.1 Base Algorithm Comparison

Table 4 compares EPs, HM, and EMS on the seven heterogeneity levels. EMS has the highest average EBU, 0.582±0.028; its average UBC is 4.029±0.150, close to the HM value of 4.000±0.000; and its average AT is 1.293±0.286 ms. EPs have an average UBC of 4.600±0.327 and an EBU of 0.478±0.028, with the lowest AT of 0.244±0.046 ms. HM has an average UBC of 4.000±0.000, an EBU of 0.574±0.023, and an AT of 535.273±53.045 ms.

EMS has a lower UBC and a higher EBU than EPs on all seven levels. Relative to EPs, the HL estimate of UBC is −0.575 (95% CI [−0.850, −0.250], P_W = 0.0156, ρ_rb = -1.00), and the HL estimate of EBU is +0.103 (95% CI [0.082, 0.127], P_W = 0.0156, ρ_rb = +1.00). The average UBC of EMS differs from that of HM by 0.029 bins, and the average EBU differs by 0.008. The AT of EMS is about two orders of magnitude lower than that of HM. EMS offers the most balanced trade-off between quality and time and is therefore used as the base algorithm for evaluating AWC and ABS.

%% Table Caption **Table 4** Performance comparison of algorithms across heterogeneity levels

| p | UBC EPs | UBC HM | UBC EMS | EBU EPs | EBU HM | EBU EMS | AT EPs | AT HM | AT EMS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.05 | 4.700±0.483 | 4.000±0.000 | 4.100±0.316 | 0.451±0.043 | 0.557±0.027 | 0.550±0.026 | 0.162±0.020 | 645.291±27.276 | 0.903±0.164 |
| 0.20 | 5.000±0.667 | 4.000±0.000 | 4.000±0.000 | 0.444±0.051 | 0.549±0.041 | 0.549±0.041 | 0.214±0.060 | 550.975±25.503 | 1.063±0.156 |
| 0.35 | 4.900±0.316 | 4.000±0.000 | 4.200±0.422 | 0.467±0.027 | 0.569±0.033 | 0.569±0.057 | 0.230±0.062 | 518.307±37.646 | 1.387±0.165 |
| 0.50 | 4.500±0.527 | 4.000±0.000 | 3.800±0.422 | 0.480±0.024 | 0.558±0.030 | 0.604±0.049 | 0.278±0.052 | 529.826±18.038 | 1.445±0.281 |
| 0.65 | 4.600±0.516 | 4.000±0.000 | 4.200±0.422 | 0.488±0.031 | 0.573±0.014 | 0.575±0.059 | 0.254±0.044 | 521.288±27.799 | 1.489±0.154 |
| 0.80 | 4.500±0.527 | 4.000±0.000 | 4.000±0.000 | 0.491±0.039 | 0.606±0.015 | 0.621±0.024 | 0.273±0.032 | 486.746±15.225 | 1.697±0.366 |
| 0.95 | 4.000±0.000 | 4.000±0.000 | 3.900±0.316 | 0.527±0.019 | 0.604±0.023 | 0.603±0.037 | 0.295±0.021 | 494.478±47.796 | 1.068±0.120 |
| Mean | 4.600±0.327 | 4.000±0.000 | 4.029±0.150 | 0.478±0.028 | 0.574±0.023 | 0.582±0.028 | 0.244±0.046 | 535.273±53.045 | 1.293±0.286 |

### 4.4.2 Spatial Benefits of Multiple Active Bins

Table 5 reports the packing performance of EMS with AWC when using a single bin and when using ABS at different heterogeneity levels.

%% Table Caption **Table 5** Performance comparison between single-bin packing and multi-active-bin packing across heterogeneity levels

| p | UBC Single Bin | UBC ABS | EBU Single Bin | EBU ABS |
|---:|---:|---:|---:|---:|
| 0.05 | 4.000±0.000 | 3.000±0.000 | 0.576±0.028 | 0.762±0.017 |
| 0.20 | 4.200±0.422 | 3.100±0.316 | 0.567±0.063 | 0.742±0.041 |
| 0.35 | 3.900±0.316 | 3.000±0.000 | 0.611±0.039 | 0.757±0.015 |
| 0.50 | 4.000±0.000 | 3.000±0.000 | 0.623±0.021 | 0.770±0.020 |
| 0.65 | 3.900±0.316 | 3.000±0.000 | 0.611±0.039 | 0.743±0.013 |
| 0.80 | 3.800±0.422 | 3.000±0.000 | 0.637±0.022 | 0.727±0.014 |
| 0.95 | 3.700±0.483 | 3.100±0.316 | 0.644±0.045 | 0.736±0.042 |
| Mean | 3.929±0.160 | 3.029±0.049 | 0.610±0.029 | 0.748±0.015 |

Relative to K_max = 1, K_max = 3 reduces UBC from 3.929±0.160 to 3.029±0.049 (HL estimate −0.900, 95% CI [−1.050, −0.700], P_W = 0.0156, ρ_rb = -1.00) and increases EBU from 0.610±0.029 to 0.748±0.015 (HL estimate +0.139, 95% CI [0.091, 0.181], P_W = 0.0156, ρ_rb = +1.00). Both intervals exclude zero, and the directions of the UBC and EBU changes agree with the design goal of ABS.

### 4.4.3 Spatial and Dynamic Effects of the Adaptive Weight Controller

Table 6 reports the packing performance of EMS with ABS when using fixed weights and when using AWC at different heterogeneity levels. The UBC of AWC is 3.043±0.079 versus 3.100±0.115 for fixed weights (HL estimate −0.050, 95% CI [−0.100, 0.000], P_W = 0.125). The EBU of AWC is 0.747±0.015 versus 0.736±0.022 for fixed weights (HL estimate +0.010, 95% CI [−0.002, 0.029], P_W = 0.078, ρ_rb = 0.75). Both intervals include zero, and the difference between AWC and fixed weights in UBC and EBU is not significant.

%% Table Caption **Table 6** Performance comparison between fixed weights and AWC across heterogeneity levels

| p | UBC Fixed | UBC AWC | EBU Fixed | EBU AWC |
|---:|---:|---:|---:|---:|
| 0.05 | 3.200±0.422 | 3.100±0.316 | 0.741±0.052 | 0.745±0.040 |
| 0.20 | 3.100±0.316 | 3.000±0.000 | 0.745±0.042 | 0.759±0.018 |
| 0.35 | 3.100±0.316 | 3.000±0.000 | 0.728±0.031 | 0.759±0.020 |
| 0.50 | 3.000±0.000 | 3.000±0.000 | 0.767±0.014 | 0.760±0.019 |
| 0.65 | 3.000±0.000 | 3.000±0.000 | 0.750±0.020 | 0.754±0.010 |
| 0.80 | 3.000±0.000 | 3.000±0.000 | 0.717±0.027 | 0.724±0.011 |
| 0.95 | 3.300±0.483 | 3.200±0.422 | 0.702±0.048 | 0.729±0.049 |
| Mean | 3.100±0.115 | 3.043±0.079 | 0.736±0.022 | 0.747±0.015 |

![](figures/fig_simulation_scene.png){width=8.3cm}

%% Image Caption **Figure 3** Packing simulation scene.

The scene shown in Figure 3 was built in CoppeliaSim (Rohmer et al., 2013). All packing plans produced by the experiments were simulated dynamically. The physics engine was Bullet 2.78, gravity was 9.81 m/s², the simulation step was 0.01 s, and dynamics and collision detection were enabled. A box-shaped container was used to avoid lateral instability. Items were released one by one, and after each placement the simulation advanced 10 steps. A vertical sink exceeding 5 cm was used to determine whether a packing failure caused by collision or toppling occurred.

In static mode, items were placed directly at the corresponding positions without the pick-and-place motion of the robotic arm. After each placement, if no failure occurred, the item was set to static. This mode tests whether the packing plan fails due to local support failure. In dynamic mode, the robotic arm performed the complete pick-and-place motion, and all items remained dynamic. This mode tests whether the packing plan fails due to collision or overall vertical instability. The simulation results are shown in Table 7.

%% Table Caption **Table 7** Simulation results

| Stacking mode | AWC | Fixed | McNemar P_M |
|---|---:|---:|---:|
| Static | 70/70 | 70/70 | 1.0 |
| Dynamic | 69/70 | 56/70 | 0.00098 |

In static stacking, both AWC and fixed weights passed 70/70, and no packing plan failed due to local support failure. In dynamic stacking, AWC passed 69/70 and fixed weights passed 56/70. The McNemar exact test gives P_M = 0.00098, and the absolute success-rate difference is about 18.6 percentage points.

### 4.4.4 Sensitivity to K_max

To analyze the effect of K_max on packing performance, a 640-item instance with p = 0.50 and M = 10 was used for the sensitivity experiment. The results are shown in Table 8.

%% Table Caption **Table 8** Packing performance under different values of K_max

| K_max | UBC | EBU | AT/ms |
|---:|---:|---:|---:|
| 1 | 16.800±0.422 | 0.6136±0.0129 | 1.202±0.077 |
| 2 | 13.800±0.422 | 0.7650±0.0087 | 1.013±0.053 |
| 3 | 13.400±0.516 | 0.7767±0.0112 | 0.919±0.075 |
| 4 | 13.200±0.422 | 0.7821±0.0086 | 0.907±0.081 |
| 5 | 13.100±0.316 | 0.7853±0.0077 | 0.882±0.124 |

When K_max = 1, the algorithm reduces to packing decisions with a single container; UBC is the largest and EBU is the smallest. When K_max = 2, the second container eliminates most forced closures; UBC decreases from 16.800±0.422 to 13.800±0.422, and EBU increases from 0.6136±0.0129 to 0.7650±0.0087. Packing performance improves substantially. Figure 4 shows that K_max = 3 is the cost-effective knee point; the benefit of adding containers diminishes strongly thereafter. AT does not increase with K_max.

![](figures/fig_kmax_large.png){width=14.6cm}

%% Image Caption **Figure 4** Effect of K_max on packing performance.

### 4.4.5 Summary

a) Experiments on datasets with different heterogeneity levels show that EMS offers the most balanced trade-off between packing quality and computational efficiency among the base algorithms.

b) ABS significantly improves packing performance on datasets with different heterogeneity levels.

c) AWC is neutral in UBC and EBU but improves the dynamic stacking success rate.

d) K_max = 2 substantially improves packing performance, and K_max = 3 is the cost-effective knee point.

# 5 Conclusion

This paper studies whether multiple active bins and adaptive scoring weights can improve packing quality and physical feasibility in strict online 3D bin packing; to this end, an active bin strategy (ABS) and an adaptive weight controller (AWC) are proposed.

Under a fixed placement rule, ABS allows multiple containers to remain active and delays closing containers that still have space. On seven heterogeneity levels, increasing the maximum number of active bins from 1 to 3 reduces the used bin count by about 23% and improves the effective bin utilization by 0.138; the benefit diminishes after the maximum number of active bins exceeds 3. AWC is a physical-feasibility component: it shows no significant difference from fixed weights in UBC and EBU, but increases the dynamic stacking pass rate from 56/70 to 69/70.

The stability criterion is a local, vertical support check; lateral stability and global stability are not modeled, and the evaluation function only encourages candidates with larger support areas to indirectly improve global stability. The simulation uses a box-shaped container to avoid lateral instability, so lateral instability is not tested. The collision-avoidance heuristic only prefers candidates far from the robotic arm; it does not establish a strict robot-packability constraint. The simulation uses vertical sink to determine failure and does not distinguish whether the failure is caused by global stability loss or collision. The feasibility conclusion for AWC is also limited to the current simulation setting. Future work will validate the method on public benchmarks and industrial instances, extend the modeling of lateral stability, global stability, and collision constraints, introduce robotic-arm kinematics and complete motion planning, and test the feasibility benefit of AWC in more dynamic scenarios.

# Acknowledgements

This work was supported by the Fundamental and Interdisciplinary Disciplines Breakthrough Plan of the Ministry of Education of China (grant numbers JYB2025XDXM104), the Key Research and Development Program of Shaanxi Province (grant numbers 2024GX-YBXM-530), and the Fundamental Research Funds for the Central Universities, CHD (grant numbers 300102225502).

# Appendix A

## A.1 Preliminary Experiment Setup

Preliminary experiments determine the learning rate, history window, and initial (fixed) weights of AWC. The experiments were run on a 128-item dataset with p = 0.50, using the same cutting seed and ten arrival sequences as the main experiments, with K_max = 3 and ABS enabled.

The learning-rate/window grid used initial weights 0.5/0.25/0.25. The initial (fixed) weight experiment compared four weight configurations and determined the initial (fixed) weights used in the main comparison. In the main experiments, AWC and the fixed-weight baseline start from the same initial weights.

## A.2 Learning Rate and Window

The learning rate was chosen from (η ∈ {0.01,0.02,0.05,0.1,0.2}), and the window from m ∈ {5,10,20,30}, giving 20 configurations. Table A.1 reports the EBU of each configuration.

%% Table Caption **Table A.1** Effect of learning rate and window on EBU

| η | m = 5 | m = 10 | m = 20 | m = 30 |
|---:|---:|---:|---:|---:|
| 0.01 | 0.7577 | 0.7698 | 0.7686 | 0.7677 |
| 0.02 | 0.7700 | 0.7653 | 0.7581 | 0.7582 |
| 0.05 | 0.7640 | 0.7700 | 0.7642 | 0.7658 |
| 0.10 | 0.7616 | 0.7653 | 0.7570 | 0.7636 |
| 0.20 | 0.7650 | 0.7658 | 0.7671 | 0.7655 |

Except for η = 0.01, m = 5 and η = 0.1, m = 20, whose UBC is 3.1, all configurations have UBC 3.0. The highest EBU is 0.7700, obtained at η = 0.02, m = 5 and η = 0.05, m = 10. This paper selects η = 0.05 and m = 10: its EBU ties the highest value, its UBC is 3.0, and the parameters lie in the middle of the parameter grid; a window length of 10 balances responsiveness and smoothness.

## A.3 Initial (Fixed) Weights

Four initial (fixed) weight configurations with different emphases were compared. Table A.2 reports the packing performance of each configuration.

%% Table Caption **Table A.2** Comparison of initial (fixed) weight configurations

| Weight configuration | UBC | EBU | Support ratio |
|---|---:|---:|---:|
| 0.5/0.25/0.25 | 3.0 | 0.7600 | 0.8589 |
| 0.4/0.2/0.4 | 3.0 | 0.7612 | 0.8475 |
| 0.6/0.2/0.2 | 3.0 | 0.7632 | 0.8506 |
| 0.4/0.4/0.2 | 3.0 | 0.7671 | 0.8803 |

All four configurations have UBC 3.0. The configuration 0.4/0.4/0.2 has the highest EBU (0.7671) and the highest average support ratio (0.8803). It is therefore used as the initial (fixed) weights.

# References

%% Normal A. Galrão Ramos, José F. Oliveira, José F. Gonçalves, & Manuel P. Lopes. (2016). A container loading algorithm with static mechanical equilibrium stability constraints. Transportation Research Part B: Methodological, 91, 565–581. https://doi.org/10.1016/j.trb.2016.06.003

%% Normal Ali, S., Ramos, A. G., Carravilla, M. A., & Oliveira, J. F. (2024). Heuristics for online three-dimensional packing problems and algorithm selection framework for semi-online with full look-ahead. Applied Soft Computing, 151, 111168. https://doi.org/10.1016/j.asoc.2023.111168

%% Normal Bortfeldt, A., & Wäscher, G. (2013). Constraints in container loading – a state-of-the-art review. European Journal of Operational Research, 229(1), 1–20. https://doi.org/10.1016/j.ejor.2012.12.006

%% Normal Christensen, S. G., & Rousøe, D. M. (2009). Container loading with multi-drop constraints. International Transactions in Operational Research, 16(6), 727–743. https://doi.org/10.1111/j.1475-3995.2009.00714.x

%% Normal Crainic, T. G., Perboli, G., & Tadei, R. (2008). Extreme point-based heuristics for three-dimensional bin packing. INFORMS Journal on Computing, 20(3), 368–384. https://doi.org/10.1287/ijoc.1070.0250

%% Normal Csirik, J., & Johnson, D. S. (2001). Bounded space on-line bin packing: Best is better than first. Algorithmica, 31(2), 115–138. https://doi.org/10.1007/s00453-001-0041-7

%% Normal Duan, L., Hu, H., Qian, Y., Gong, Y., Zhang, X., Wei, J., & Xu, Y. (2019). A multi-task selected learning approach for solving 3D flexible bin packing problem. Proc. of the 18th International Conference on Autonomous Agents and Multiagent Systems (AAMAS 2019), 1386–1394. https://doi.org/10.5555/3306127.3331716

%% Normal Epstein, L., & van Stee, R. (2005). Optimal online bounded space multidimensional packing. SIAM Journal on Computing, 35(2), 431–448. [verify DOI].

%% Normal Gzara, F., Elhedhli, S., & Yildiz, B. C. (2020). The pallet loading problem: Three-dimensional bin packing with practical constraints. European Journal of Operational Research, 287(3), 1062–1074. https://doi.org/10.1016/j.ejor.2020.04.053

%% Normal Ha, C. T., Nguyen, T. T., Bui, L. T., & Wang, R. (2017). An online packing heuristic for the three-dimensional container loading problem in dynamic environments and the physical internet. Applications of Evolutionary Computation (EvoApplications 2017), Lecture Notes in Computer Science, 10200, 140–155. https://doi.org/10.1007/978-3-319-55792-2_10

%% Normal Harrath, Y. (2022). A three-stage layer-based heuristic to solve the 3D bin-packing problem under balancing constraint. Journal of King Saud University, Computer and Information Sciences, 34(8, Part B), 6425–6431. https://doi.org/10.1016/j.jksuci.2021.07.007

%% Normal Hu, R., Xu, J., Chen, B., Gong, M., Zhang, H., & Huang, H. (2020). TAP-net: Transport-and-pack using reinforcement learning. ACM Transactions on Graphics, 39(6), 1–15. https://doi.org/10.1145/3414685.3417796

%% Normal Karabulut, K., & İnceoğlu, M. M. (2004). A hybrid genetic algorithm for packing in 3D with deepest bottom left with fill method. Advances in Information Systems (ADVIS 2004), Lecture Notes in Computer Science, 3261, 441–450. https://doi.org/10.1007/978-3-540-30198-1_45

%% Normal Lai, K. K., & Chan, J. (1997). Developing a simulated annealing algorithm for the cutting stock problem. Computers & Industrial Engineering, 32, 115–127. https://doi.org/10.1016/S0360-8352(96)00205-7

%% Normal Lee, C. C., & Lee, D. T. (1985). A simple on-line bin-packing algorithm. Journal of the ACM, 32(3), 562–572. https://doi.org/10.1145/3828.3833

%% Normal Li, X., & Zhang, K. (2015). A hybrid differential evolution algorithm for multiple container loading problem with heterogeneous. Computers & Industrial Engineering, 90, 305–313. https://doi.org/10.1016/j.cie.2015.10.007

%% Normal Lim, A., Ma, H., Xu, J., & Zhang, X. (2012). An iterated construction approach with dynamic prioritization for solving the container loading problems. Expert Systems with Applications, 39(4), 4292–4305. https://doi.org/10.1016/j.eswa.2011.09.103

%% Normal Liu, J., Yue, Y., Dong, Z., Maple, C., & Keech, M. (2011). A novel hybrid tabu search approach to container loading. Computers & Operations Research, 38(4), 797–807. https://doi.org/10.1016/j.cor.2010.09.002

%% Normal Liu, X., Liu, J., Cao, A., & Yao, Z. (2015). HAPE3D—a new constructive algorithm for the 3D irregular packing problem. Frontiers of Information Technology & Electronic Engineering, 16(5), 380–390. https://doi.org/10.1631/FITEE.1400421

%% Normal Lodi, A., Martello, S., & Vigo, D. (2002). Heuristic algorithms for the three-dimensional bin packing problem. European Journal of Operational Research, 141(2), 410–420. https://doi.org/10.1016/S0377-2217(02)00134-0

%% Normal Martello, S., Pisinger, D., & Vigo, D. (2000). The three-dimensional bin packing problem. Operations Research, 48(2), 256–267. https://doi.org/10.1287/opre.48.2.256.12386

%% Normal Martello, S., Pisinger, D., Vigo, D., Boef, E., & Korst, J. (2007). Algorithm 864: General and robot-packable variants of the three-dimensional bin packing problem. ACM Transactions on Mathematical Software (TOMS), 33(1), 7. https://doi.org/10.1145/1206040.1206047

%% Normal Tiwari, S., Fadel, G., & Fenyes, P. (2009). A fast and efficient compact packing algorithm for free-form objects. Proceedings of the ASME 2008 International Design Engineering Technical Conferences and Computers and Information in Engineering Conference, 1, 543–552. https://doi.org/10.1115/DETC2008-50097

%% Normal Wang, F., & Hauser, K. (2019). Stable bin packing of non-convex 3D objects with a robot manipulator. 2019 International Conference on Robotics and Automation (ICRA), 8698–8704. https://doi.org/10.1109/ICRA.2019.8794049

%% Normal Wang, F., & Hauser, K. (2022). Dense robotic packing of irregular and novel 3D objects. IEEE Transactions on Robotics, 38(2), 1160–1173. https://doi.org/10.1109/TRO.2021.3097261

%% Normal Wäscher, G., Haußner, H., & Schumann, H. (2007). An improved typology of cutting and packing problems. European Journal of Operational Research, 183(3), 1109–1130. https://doi.org/10.1016/j.ejor.2005.12.047

%% Normal Xiong, H., Guo, C., Peng, J., Ding, K., Chen, W., Qiu, X., Bai, L., & Xu, J. (2024). GOPT: Generalizable online 3D bin packing via transformer-based deep reinforcement learning. IEEE Robotics and Automation Letters, 9(11), 10335–10342. https://doi.org/10.1109/LRA.2024.3468161

%% Normal Yang, S., Song, S., Chu, S., Song, R., Cheng, J., Li, Y., & Zhang, W. (2024). Heuristics integrated deep reinforcement learning for online 3D bin packing. IEEE Transactions on Automation Science and Engineering, 21(1), 939–950. https://doi.org/10.1109/TASE.2023.3235742

%% Normal Yang, Z., Yang, S., Song, S., Zhang, W., Song, R., Cheng, J., & Li, Y. (2021). PackerBot: Variable-sized product packing with heuristic deep reinforcement learning. 2021 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS), 5002–5008. https://doi.org/10.1109/IROS51168.2021.9635914

%% Normal Zhang, D., Peng, Y., & Leung, S. C. H. (2012). A heuristic block-loading algorithm based on multi-layer search for the container loading problem. Computers & Operations Research, 39(10), 2267–2276. https://doi.org/10.1016/j.cor.2011.10.019

%% Normal Zhao, H., Yu, Y., & Xu, K. (2021). Learning efficient online 3D bin packing on packing configuration trees. Proceedings of the AAAI Conference on Artificial Intelligence, 35(1), 741–749. https://doi.org/10.1609/aaai.v35i1.16155

%% Normal Zhao, H., Zhu, C., Xu, X., Huang, H., & Xu, K. (2021). Learning practically feasible policies for online 3D bin packing. Science China Information Sciences, 65(1), 112105. https://doi.org/10.1007/s11432-021-3348-6

%% Normal Zhao, X., Bennell, J. A., Bektaş, T., & Dowsland, K. (2016). A comparative review of 3D container loading algorithms. International Transactions in Operational Research, 23(1–2), 287–320. https://doi.org/10.1111/itor.12094

%% Normal Zhou, P., Gao, Z., Li, C., & Chong, N. Y. (2024). An efficient deep reinforcement learning model for online 3D bin packing combining object rearrangement and stable placement. 2024 24th International Conference on Control, Automation and Systems (ICCAS), 964–969. https://doi.org/10.23919/ICCAS63016.2024.10773090
