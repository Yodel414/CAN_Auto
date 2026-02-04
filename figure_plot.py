import matplotlib.pyplot as plt
from key_metrics import MetricItem
import numpy as np
import os
from matplotlib.ticker import MaxNLocator
from io import BytesIO
def annotate_tdl(ax, segment_time, segment_target, segment_real, metric):
    tdl_value = metric.tdl
    tdl_idx1 = max(0, min(metric.TDL_index1, len(segment_time) - 1))
    tdl_idx2 = max(0, min(metric.TDL_index2, len(segment_time) - 1))
    total_length  = 0.01 * (len(segment_time) - 1)
    left_idx, right_idx = min(tdl_idx1, tdl_idx2), max(tdl_idx1, tdl_idx2)
    combined = np.concatenate([segment_target, segment_real])
    span = combined.max() - combined.min()
    padding = span * 0.15 if span > 0 else 0.1
    arrow_y = combined.min() - padding * 1.5
    # TDL
    arrow_x1 = segment_time[left_idx]
    arrow_x2 = segment_time[right_idx]
    ax.annotate(
        "",
        xy=(arrow_x2, arrow_y),
        xytext=(arrow_x1, arrow_y),
        arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
    )
    ax.text(
        (arrow_x1 + arrow_x2) / 2,
        arrow_y - padding * 0.2,
        f"TDL={tdl_value:.6f}ms",
        ha='center',
        va='top',
        fontweight='bold',
    )
    top_y = combined.max() + padding
    ax.vlines(
        [arrow_x1, arrow_x2],
        ymin=arrow_y,
        ymax=top_y,
        linestyles='--',
        colors='cyan',
        linewidth=1,
    )
    # Td_Fol
    arrow_x1 = segment_time[metric.tdl_fol_index1] + metric.td_fol_relative_t
    arrow_x2 = segment_time[metric.tdl_fol_index2]
    arrow_y2 = metric.tdl_fol_y_ref
    ax.annotate(
        "",
        xy=(arrow_x2, arrow_y2),
        xytext=(arrow_x1, arrow_y2),
        arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
    )
    ax.text(
        (arrow_x1 + arrow_x2) / 2,
        arrow_y2 - padding * 0.2,
        f"TD_FOL={metric.Td_FOL:.6f}ms",
        ha='center',
        va='top',
        fontweight='bold',
    )
    top_y = combined.max() + padding
    ax.vlines(
        [arrow_x1, arrow_x2],
        ymin=arrow_y2,
        ymax=top_y,
        linestyles='--',
        colors='gray',
        linewidth=1,
    )
    # OverShoot
    if metric.Over_Shoot_top_enable:
        arrow_x1 = 0.2 * total_length
        vertical_1 = metric.target_max_top
        vertical_2 = metric.response_max_top
        lower, upper = min(vertical_1, vertical_2), max(vertical_1, vertical_2)
        
        ax.annotate(
            "",
            xy=(arrow_x1, lower),
            xytext=(arrow_x1, upper),
            arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
        )
        ax.text(
            arrow_x1,
            (vertical_1 + vertical_2) / 2,
            f"OverShoot_top={metric.Over_Shoot_top:.4f}N·M",
            ha='center',
            va='top',
            fontweight='bold',
        )
        # 终点水平线
        ax.plot([0, segment_time[-1]], 
                [lower, lower], 
                '--', color='gray', lw=1)

        ax.plot([0, segment_time[-1]],
                [upper, upper], 
                '--', color='gray', lw=1)
    # OverShoot_bottom
    if metric.Over_Shoot_bottom_enable:
        arrow_x1 = 0.5 * total_length
        vertical_1 = metric.target_max_bottom
        vertical_2 = metric.response_max_bottom
        lower, upper = min(vertical_1, vertical_2), max(vertical_1, vertical_2)
        
        ax.annotate(
            "",
            xy=(arrow_x1, lower),
            xytext=(arrow_x1, upper),
            arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
        )
        ax.text(
            arrow_x1,
            (vertical_1 + vertical_2) / 2,
            f"OverShoot_bottom={metric.Over_Shoot_bottom:.4f}N·M",
            ha='center',
            va='top',
            fontweight='bold',
        )
        ax.plot([0, segment_time[-1]], 
                [lower, lower], 
                '--', color='gray', lw=0.5)
        
        # 终点水平线
        ax.plot([0, segment_time[-1]],
                [upper, upper], 
                '--', color='gray', lw=0.5)
    # ESS_Thr   
    if metric.test_type == 1:
        if metric.ESS_Thr_top >=100.0:
            arrow_x1 = segment_time[metric.ess_thr_index_top]
            arrow_x2 = segment_time[metric.ess_thr_settle_index_top]
            arrow_y2 = 0.3*metric.target_max_top
            ax.annotate(
                "",
                xy=(arrow_x2, arrow_y2),
                xytext=(arrow_x1, arrow_y2),
                arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
            )
            ax.text(
                (arrow_x1 + arrow_x2) / 2,
                arrow_y2 - padding * 0.4,
                f"ESS_Thr={metric.ESS_Thr_top:.6f}ms",
                ha='center',
                va='top',
                fontweight='bold',
            )
            top_y = metric.target_max_top + abs(10 * metric.Over_Shoot_top)
            ax.vlines(
                [arrow_x1, arrow_x2],
                ymin=arrow_y2,
                ymax=top_y,
                linestyles='--',
                colors='gray',
                linewidth=1,
            )
        if metric.ESS_Thr_bottom >=100.0:
            arrow_x1 = segment_time[metric.ess_thr_index_bottom]
            arrow_x2 = segment_time[metric.ess_thr_settle_index_bottom]
            arrow_y2 = 1.2*metric.target_max_bottom
            ax.annotate(
                "",
                xy=(arrow_x2, arrow_y2),
                xytext=(arrow_x1, arrow_y2),
                arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
            )
            ax.text(
                (arrow_x1 + arrow_x2) / 2,
                arrow_y2 - padding * 0.2,
                f"ESS_Thr={metric.ESS_Thr_bottom:.6f}ms",
                ha='center',
                va='top',
                fontweight='bold',
            )
            top_y = metric.target_max_bottom + abs(10 * metric.Over_Shoot_bottom)
            ax.vlines(
                [arrow_x1, arrow_x2],
                ymin=arrow_y2,
                ymax=top_y,
                linestyles='--',
                colors='gray',
                linewidth=1,
            )
    elif metric.test_type == 2:
        arrow_x1 = 0.8 * total_length
        vertical_1 = metric.acc_max_target
        vertical_2 = metric.acc_ess_response
        lower, upper = min(vertical_1, vertical_2), max(vertical_1, vertical_2)
        
        ax.annotate(
            "",
            xy=(arrow_x1, lower),
            xytext=(arrow_x1, upper),
            arrowprops=dict(arrowstyle="<->", color="black", linewidth=1.3),
        )
        ax.text(
            arrow_x1,
            (vertical_1 + vertical_2) / 2,
            f"ESS_Thr={metric.ESS_Thr:.4f}N·M",
            ha='center',
            va='top',
            fontweight='bold',
        )
        ax.plot([0, segment_time[-1]], 
                [lower, lower], 
                '-', color='gray', lw=1)
        
        # 终点水平线
        ax.plot([0, segment_time[-1]],
                [upper, upper], 
                '-', color='gray', lw=1)
def eps_plot(metric:MetricItem,png_name):
    segment_start = metric.start
    segment_end = metric.terminate
    segment_samples = np.arange(segment_start, segment_end)
    segment_time = (segment_samples - segment_start) * 0.01
    segment_target = np.array(metric.target[segment_start:segment_end])
    segment_real = np.array(metric.response[segment_start:segment_end])
    fig, ax = plt.subplots(figsize=(14, 7))
    ax.plot(segment_time, segment_target, label="Target steering angle", color="C0", linewidth=2)
    ax.plot(segment_time, segment_real, label="Actual steering angle", color="C1", linewidth=1.5)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Steering angle value (deg)")
    ax.set_title(f"Critical window classification (Index: {png_name})")
    ax.grid(True, linestyle="--", linewidth=0.8, alpha=1.0)
    ax.set_facecolor("#f4f6fb")
    ax.xaxis.set_major_locator(MaxNLocator(6))
    legend = ax.legend(loc="best", frameon=True)
    legend.set_title("Signal trace")
    ax.text(
        0.01,
        0.95,
        f"source: {png_name}",
        transform=ax.transAxes,
        fontsize=9,
        color="#2f4f4f",
        bbox=dict(facecolor="white", alpha=0.8, edgecolor="none"),
    )
    annotate_tdl(ax, segment_time, segment_target, segment_real, metric)
    fig.tight_layout()
    file_name = f"{png_name}_start{segment_start}_end{segment_end}.png"
    PLOT_OUTPUT_DIR = os.environ.get("CASE_PLOT_DIR", os.path.join("output", "critical_cases"))
    save_path = os.path.join(PLOT_OUTPUT_DIR, file_name)
    fig.savefig(save_path, dpi=150)
    img_stream = BytesIO()
    fig.savefig(img_stream, format='png', dpi=100, bbox_inches='tight')
    plt.close(fig)
    return img_stream

def acc_plot(metric:MetricItem,png_name):
    segment_start = metric.start
    segment_end = metric.terminate
    segment_samples = np.arange(segment_start, segment_end)
    segment_time = (segment_samples - segment_start) * 0.01
    segment_target = np.array(metric.target[segment_start:segment_end])
    segment_real = np.array(metric.response[segment_start:segment_end])
    fig, ax = plt.subplots(figsize=(14, 7))
    ax.plot(segment_time, segment_target, label="Target Torque (N·M)", color="C0", linewidth=2)
    ax.plot(segment_time, segment_real, label="Response Torque value (N·M)", color="C1", linewidth=1.5)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Response Torque value (N·M)")
    ax.set_title(f"Critical window classification (Index: {png_name})")
    ax.grid(True, linestyle="--", linewidth=0.8, alpha=1.0)
    ax.set_facecolor("#f4f6fb")
    ax.xaxis.set_major_locator(MaxNLocator(6))
    legend = ax.legend(loc="best", frameon=True)
    legend.set_title("Signal trace")
    ax.text(
        0.01,
        0.95,
        f"source: {png_name}",
        transform=ax.transAxes,
        fontsize=9,
        color="#2f4f4f",
        bbox=dict(facecolor="white", alpha=0.8, edgecolor="none"),
    )
    annotate_tdl(ax, segment_time, segment_target, segment_real, metric)
    fig.tight_layout()
    file_name = f"{png_name}_start{segment_start}_end{segment_end}.png"
    PLOT_OUTPUT_DIR = os.environ.get("CASE_PLOT_DIR", os.path.join("output", "critical_cases"))
    save_path = os.path.join(PLOT_OUTPUT_DIR, file_name)
    fig.savefig(save_path, dpi=150)
    img_stream = BytesIO()
    fig.savefig(img_stream, format='png', dpi=100, bbox_inches='tight')
    plt.close(fig)
    return img_stream