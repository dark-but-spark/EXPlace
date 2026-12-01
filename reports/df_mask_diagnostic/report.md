# df 掩码变体诊断 — superblue18

- 宏 57，簇 30，placement 样本 40
- 流量占比：同簇 20.2% / 跨簇 79.8%

## 变体 vs HPWL（越高越好，只是代理相关性）

| 变体 | Spearman | Pearson |
|---|---|---|
| single(current) | +0.732 | +0.771 |
| within(cluster) | +0.840 | +0.876 |
| across(cluster) | +0.601 | +0.581 |
| mix .6within+.4across | +0.845 | +0.875 |

## 与 hier 的共线性（>0.8 说明 df 与 hier 变成同一信号）

- spearman(df_single, hier_proxy): **+0.764**
- spearman(df_within, hier_proxy): **+1.000**

## 掩码形状（20 个已放置宏，224×224）

| run | IoU(single, mix) | Spearman(single, mix) | Spearman(within, single) |
|---|---|---|---|
| seed_11 | 0.914 | 0.984 | 0.965 |
| seed_3 | 0.682 | 0.828 | 0.740 |
| seed_7 | 0.790 | 0.918 | 0.869 |

## 结论

- 最好的变体是 **mix .6within+.4across**（Spearman +0.845）。
- ⇒ 「同簇」变体与 hier 高度共线，**df 与 hier 会退化成同一信号**，不能这么拆。
