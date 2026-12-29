"""Render the same configured figure for preview and publication exports."""

from io import BytesIO
from threading import Lock

import numpy as np
import pandas as pd
from scipy import stats

from .data import require
from .science import numeric, predict, survival_curves, survival_data, valid_name

KINDS = [
    "Horizontal bar",
    "Line",
    "Histogram",
    "Scatter",
    "Box",
    "Violin",
    "Density",
    "Stacked bar",
    "Donut",
    "Correlation heatmap",
    "Clustered heatmap",
    "Q-Q",
    "Kaplan-Meier",
    "PCA",
    "Forest",
    "ROC",
    "Precision-recall",
    "Sankey",
    "Coordinate map",
    "Regression",
]
PALETTES = {
    "Marigold": ["#E6A928", "#AB81D7", "#4BBFA3", "#EB886E", "#669EE0", "#ECABD4"],
    "Ocean": ["#2C92BC", "#55BB99", "#AC82D6", "#F3BB5F", "#DB688B", "#93D5DC"],
    "Accessible": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"],
}
FORMAT = {"png": "image/png", "svg": "image/svg+xml", "pdf": "application/pdf", "tiff": "image/tiff"}
LOCK = Lock()


def label(value):
    return str(value).replace("_", " ")[:64]


def stream(df, config, fmt, preview=False):
    import matplotlib
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    require(fmt in FORMAT, "Choose PNG, PDF, SVG or TIFF.")
    require(not df.empty, "This cohort has no observations.")
    width, height = int(config.get("width", 10)), int(config.get("height", 6))
    require(5 <= width <= 14 and 4 <= height <= 10, "Choose a supported figure size.")
    kind = config.get("kind", "Horizontal bar")
    require(kind in KINDS, "Choose a chart type.")
    colors = PALETTES[config.get("palette", "Marigold")]
    bg, fg, grid = (
        ("#111117", "#DCE5EA", "#33313E")
        if config.get("dark", True)
        else ("white", "#202134", "#DDDFE7")
    )
    with (
        LOCK,
        matplotlib.rc_context(
            {
                "text.parse_math": False,
                "svg.fonttype": "path",
                "font.family": "DejaVu Sans",
                "font.size": 9,
                "axes.facecolor": bg,
                "figure.facecolor": bg,
                "text.color": fg,
                "axes.labelcolor": fg,
                "axes.edgecolor": grid,
                "xtick.color": fg,
                "ytick.color": fg,
                "axes.spines.right": False,
                "axes.spines.top": False,
            }
        ),
    ):
        fig = Figure(figsize=(width, height), layout="constrained")
        FigureCanvasAgg(fig)
        ax = fig.subplots()
        ax.set_axisbelow(True)
        ax.grid(color=grid, alpha=0.6, axis="y", linewidth=0.55)
        x, y, group = [config.get(key) or None for key in ("x", "y", "group")]
        cols = config.get("features", [])
        require(
            isinstance(cols, list) and len(set(cols)) == len(cols) <= 15,
            "Choose up to 15 different features.",
        )
        for name in [x, y, group, *cols]:
            if name:
                valid_name(df, name)
        note = ""
        xname, yname = label(x or ""), label(y or "Records")
        show = config.get("labels", True)
        ci = config.get("ci", True)
        confidence = float(config.get("confidence", 0.95))
        require(confidence in (0.90, 0.95, 0.99), "Choose 90, 95 or 99% confidence.")
        if group:
            require(df[group].nunique() <= 16, "Limit figures to 16 grouping levels.")

        def series(frame):
            return frame.groupby(group, observed=True) if group else [("All records", frame)]

        n = len(df)
        if kind in ("Horizontal bar", "Line", "Donut", "Stacked bar"):
            valid_name(df, x)
            d = df.dropna(subset=[x]).copy()
            if pd.api.types.is_datetime64_any_dtype(d[x]):
                d[x] = d[x].dt.strftime("%Y-%m")
            if y:
                require(y != x, "Select distinct axes.")
                d[y] = pd.to_numeric(d[y], errors="coerce")
                d = d.dropna(subset=[y])
                yname = "Mean " + label(y)
            if group:
                d = d.dropna(subset=[group])
            n = len(d)
            require(
                0 < d[x].nunique() <= (120 if kind == "Line" else 35),
                "Use an axis with fewer categories or filter the cohort.",
            )
            if kind == "Stacked bar":
                require(group and group != x, "Choose a different stacking variable.")
                table = pd.crosstab(d[x], d[group])
                pos, bottom = np.arange(len(table)), np.zeros(len(table))
                for i, c in enumerate(table):
                    ax.bar(pos, table[c], bottom=bottom, color=colors[i % len(colors)], label=label(c))
                    bottom += table[c].to_numpy()
                ax.set_xticks(pos, list(map(label, table.index)), rotation=33, ha="right")
                yname = "Records"
            elif kind == "Line":
                for i, (key, subset) in enumerate(series(d)):
                    by = subset.groupby(x, observed=True)
                    data = by[y].mean() if y else by.size()
                    axis = (
                        list(map(str, data.index))
                        if not pd.api.types.is_numeric_dtype(data.index)
                        else data.index
                    )
                    ax.plot(
                        axis, data, color=colors[i % len(colors)], label=label(key), marker="o", ms=4
                    )
                    if y and ci:
                        half = by[y].sem() * stats.t.ppf((1 + confidence) / 2, by[y].count() - 1)
                        ax.fill_between(
                            axis, data - half, data + half, color=colors[i % len(colors)], alpha=0.2
                        )
                        note = f"{confidence:.0%} t intervals for group means"
                ax.tick_params(axis="x", labelrotation=42)
            else:
                by = d.groupby(x, observed=True)
                data = (by[y].mean() if y else by.size()).sort_values()
                if kind == "Horizontal bar":
                    err = None
                    if y and ci:
                        err = (
                            by[y].sem() * stats.t.ppf((1 + confidence) / 2, by[y].count() - 1)
                        ).reindex(data.index)
                        note = f"{confidence:.0%} t intervals for group means"
                    bars = ax.barh(
                        list(map(label, data.index)),
                        data,
                        xerr=err,
                        color=colors[0],
                        height=0.59,
                        error_kw={"ecolor": fg, "capsize": 3},
                    )
                    ax.margins(x=0.15)
                    if show:
                        ax.bar_label(bars, fmt="%.5g", padding=6, color=fg)
                    xname, yname = yname, xname
                else:
                    require(not y, "Donut charts use record counts.")
                    ax.pie(
                        data,
                        labels=list(map(label, data.index)),
                        autopct="%1.1f%%" if show else None,
                        colors=colors,
                        wedgeprops={"width": 0.4, "edgecolor": bg},
                        pctdistance=0.8,
                    )
                    ax.text(0, 0, f"{n:,}", ha="center", va="center", size=20)
                    xname = yname = ""
        elif kind in ("Histogram", "Density", "Box", "Violin", "Q-Q", "Forest"):
            valid_name(df, x)
            d = df.copy()
            d[x] = numeric(d, [x])[x]
            d = d.dropna(subset=[x] + ([group] if group else []))
            n = len(d)
            groups = [(label(k), a[x].to_numpy(float)) for k, a in series(d)]
            require(n > 1 and groups, "Choose a numerical variable with observations.")
            names, arrays = zip(*groups)
            if kind in ("Box", "Violin"):
                if kind == "Box":
                    ax.boxplot(
                        arrays,
                        tick_labels=names,
                        patch_artist=True,
                        boxprops=dict(facecolor=colors[0]),
                        medianprops=dict(color="#24202b", linewidth=2),
                        whiskerprops=dict(color=fg),
                        capprops=dict(color=fg),
                        flierprops=dict(markeredgecolor=fg),
                    )
                else:
                    require(all(np.ptp(a) > 0 for a in arrays), "Each violin needs variation.")
                    artists = ax.violinplot(arrays, showmedians=True, showextrema=False)
                    for i, b in enumerate(artists["bodies"]):
                        b.set_facecolor(colors[i % len(colors)])
                        b.set_alpha(0.85)
                    artists["cmedians"].set_color(fg)
                    ax.set_xticks(range(1, len(names) + 1), names)
                xname, yname = label(group or "Group"), xname
                ax.tick_params(axis="x", labelrotation=24)
            elif kind == "Forest":
                require(
                    all(len(a) > 1 for a in arrays), "At least two observations per group are needed."
                )
                for i, (key, a) in enumerate(groups):
                    half = stats.sem(a) * stats.t.ppf((1 + confidence) / 2, len(a) - 1)
                    ax.errorbar(
                        a.mean(),
                        key,
                        xerr=half if ci else None,
                        fmt="o",
                        capsize=5,
                        color=colors[i % len(colors)],
                    )
                xname, yname = "Mean " + xname, label(group or "Group")
                note = f"{confidence:.0%} t intervals" if ci else "Group means"
            elif kind == "Q-Q":
                (theory, observed), (slope, intercept, r) = stats.probplot(d[x])
                ax.scatter(theory, observed, s=9, color=colors[0])
                ax.plot(theory, slope * theory + intercept, color=colors[1])
                xname, yname = "Theoretical normal quantiles", xname
            else:
                for i, (key, a) in enumerate(groups):
                    if kind == "Density":
                        require(np.ptp(a) > 0, "Density estimates require varying values.")
                        grid_x = np.linspace(a.min(), a.max(), 140)
                        ax.plot(
                            grid_x,
                            stats.gaussian_kde(a)(grid_x),
                            color=colors[i % len(colors)],
                            label=key,
                        )
                        yname = "Probability density"
                    else:
                        ax.hist(
                            a,
                            bins=np.histogram_bin_edges(d[x], bins=min(25, d[x].nunique())),
                            label=key,
                            alpha=0.8 if not group else 0.53,
                            color=colors[i % len(colors)],
                            edgecolor=bg,
                        )
        elif kind in ("Scatter", "Regression", "Coordinate map"):
            require(x and y and x != y, "Choose two different numerical axes.")
            d = df.copy()
            d[[x, y]] = numeric(df, [x, y])
            d = d.dropna(subset=[x, y] + ([group] if group else []))
            n = len(d)
            require(n > 1, "Choose numerical coordinates.")
            if kind == "Coordinate map":
                require(
                    d[x].between(-180, 180).all() and d[y].between(-90, 90).all(),
                    "Use longitude and latitude.",
                )
                ax.grid(True, color=grid)
                xname, yname = "Longitude (degrees)", "Latitude (degrees)"
                note = "Coordinate grid. No geographic boundaries inferred."
            for i, (key, subset) in enumerate(series(d)):
                xs, ys = subset[x].to_numpy(float), subset[y].to_numpy(float)
                color = colors[i % len(colors)]
                ax.scatter(
                    xs,
                    ys,
                    s=14,
                    alpha=0.5,
                    c=color,
                    label=label(key),
                    linewidths=0,
                    rasterized=n > 3000,
                )
                if kind == "Regression":
                    require(
                        len(xs) > 2 and np.ptp(xs) > 0,
                        "Each line needs three observations with varying x.",
                    )
                    fit = stats.linregress(xs, ys)
                    axis = np.linspace(xs.min(), xs.max(), 100)
                    line = axis * fit.slope + fit.intercept
                    ax.plot(axis, line, color=color)
                    if ci:
                        error = np.sqrt(
                            np.square(ys - xs * fit.slope - fit.intercept).sum() / (len(xs) - 2)
                        )
                        half = (
                            stats.t.ppf((1 + confidence) / 2, len(xs) - 2)
                            * error
                            * np.sqrt(
                                1 / len(xs) + (axis - xs.mean()) ** 2 / np.square(xs - xs.mean()).sum()
                            )
                        )
                        ax.fill_between(axis, line - half, line + half, color=color, alpha=0.18)
                        note = f"OLS with {confidence:.0%} mean response intervals"
                    if show and not group:
                        note += f"    slope {fit.slope:.4g}    R² {fit.rvalue**2:.3f}"
        elif kind in ("Correlation heatmap", "Clustered heatmap", "PCA"):
            require(len(cols) >= 2, "Select two or more measurements.")
            d = numeric(df, cols).dropna()
            n = len(d)
            require(
                n >= 3 and (d.std() > 0).all(),
                "Use varying variables and three or more complete observations.",
            )
            if kind == "PCA":
                from sklearn.decomposition import PCA

                pc = PCA(n_components=2, random_state=42)
                points = pc.fit_transform((d - d.mean()) / d.std())
                ax.scatter(points[:, 0], points[:, 1], s=10, color=colors[0], alpha=0.5)
                xname, yname = [
                    f"PC{i + 1} ({v:.1%})" for i, v in enumerate(pc.explained_variance_ratio_)
                ]
            else:
                r = d.corr()
                if kind == "Clustered heatmap":
                    from scipy.cluster.hierarchy import leaves_list, linkage

                    ix = leaves_list(linkage(r.to_numpy(), method="average"))
                    r = r.iloc[ix, ix]
                from matplotlib.colors import LinearSegmentedColormap

                cmap = LinearSegmentedColormap.from_list("divergent", [colors[1], bg, colors[0]])
                img = ax.imshow(r, cmap=cmap, vmin=-1, vmax=1)
                if config.get("legend", True):
                    fig.colorbar(img, ax=ax, label="Pearson r")
                ax.grid(False)
                ax.set_xticks(range(len(r)), list(map(label, r.columns)), rotation=30, ha="right")
                ax.set_yticks(range(len(r)), list(map(label, r.columns)))
                if show:
                    for i, j in np.ndindex(r.shape):
                        ax.text(
                            j,
                            i,
                            f"{r.iloc[i, j]:.2f}",
                            ha="center",
                            va="center",
                            fontsize=8,
                            color=bg if abs(r.iloc[i, j]) > 0.65 else fg,
                        )
                xname = yname = ""
        elif kind == "Kaplan-Meier":
            require(x and y, "Choose follow-up time and event status.")
            d = survival_data(df, x, y, [group] if group else [])
            n = len(d)
            for i, curve in enumerate(survival_curves(d, x, y, group)):
                ax.step(
                    curve["time"],
                    curve["probability"],
                    where="post",
                    color=colors[i % len(colors)],
                    label=curve["group"],
                )
            yname = "Event-free probability"
        elif kind in ("ROC", "Precision-recall"):
            require(x and cols and x not in cols, "Choose a binary target and distinct predictors.")
            roc, pr = predict(df, x, cols, None, True, int(config.get("seed", 42)), curve=True)
            n = len(numeric(df, [x, *cols]).dropna())
            if kind == "ROC":
                ax.plot(roc[0], roc[1], color=colors[0])
                ax.plot([0, 1], [0, 1], "--", color=colors[1])
                xname, yname = "False positive rate", "True positive rate"
            else:
                ax.plot(pr[1], pr[0], color=colors[0])
                xname, yname = "Recall", "Precision"
            note = "Logistic regression, 25% holdout. N is the full complete-case sample."
        elif kind == "Sankey":
            require(x and y and x != y, "Choose distinct source and destination fields.")
            require(max(df[x].nunique(), df[y].nunique()) <= 12, "Choose at most 12 levels per side.")
            table = pd.crosstab(df[x], df[y])
            n = int(table.to_numpy().sum())
            require(n > 0, "No observations to display.")
            from matplotlib.path import Path
            from matplotlib.patches import PathPatch

            left = table.sum(axis=1).to_numpy() / n
            right = table.sum(axis=0).to_numpy() / n
            start = np.cumsum(left) - left
            end = np.cumsum(right) - right
            for i, name in enumerate(table.index):
                ax.text(-0.03, start[i] + left[i] / 2, label(name), ha="right", va="center")
            for j, name in enumerate(table.columns):
                ax.text(1.03, end[j] + right[j] / 2, label(name), va="center")
            for i, j in np.ndindex(table.shape):
                v = table.iloc[i, j] / n
                a, b = start[i], end[j]
                path = Path(
                    [
                        (0, a),
                        (0.45, a),
                        (0.55, b),
                        (1, b),
                        (1, b + v),
                        (0.55, b + v),
                        (0.45, a + v),
                        (0, a + v),
                        (0, a),
                    ],
                    [1, 4, 4, 4, 2, 4, 4, 4, 79],
                )
                ax.add_patch(
                    PathPatch(
                        path, facecolor=colors[i % len(colors)], alpha=0.68, edgecolor=bg, lw=0.45
                    )
                )
                start[i] += v
                end[j] += v
            ax.set(xlim=(-0.33, 1.33), ylim=(-0.02, 1.02))
            ax.set_axis_off()
            xname = yname = ""
        ax.set_xlabel(label(config.get("xlabel") or xname))
        ax.set_ylabel(label(config.get("ylabel") or yname))
        ax.set_title(
            label(config.get("title") or kind), loc="left", fontsize=15, weight="bold", pad=18, color=fg
        )
        if group and config.get("legend", True) and ax.get_legend_handles_labels()[0]:
            ax.legend(fontsize=8, frameon=False)
        fig.supxlabel(f"HealthAnalytics    /    n = {n:,}    {note}", fontsize=8, color=fg)
        buffer = BytesIO()
        fig.savefig(
            buffer,
            format=fmt,
            dpi=95 if preview else 300,
            **({"pil_kwargs": {"compression": "tiff_lzw"}} if fmt == "tiff" else {}),
        )
        fig.clear()
        buffer.seek(0)
        return buffer
