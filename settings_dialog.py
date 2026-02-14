from __future__ import annotations

import itertools
import json
import threading
from typing import Callable


def open_settings_dialog(config_path: str, on_config_saved: Callable[[dict], None]) -> None:
    """Open a tkinter settings dialog in a daemon thread.

    Args:
        config_path: Path to config.json (read on open, written on save).
        on_config_saved: Called with the new config dict after saving.
    """
    t = threading.Thread(target=_run_dialog, args=(config_path, on_config_saved), daemon=True)
    t.start()


def _build_monitor_options(monitors: list) -> list[tuple[str, list[int]]]:
    """Build friendly monitor selection options from detected monitors.

    Returns list of (display_label, indices_list) tuples.
    Includes individual monitors, "All monitors", and pair combinations for 3+ monitors.
    """
    options: list[tuple[str, list[int]]] = []
    n = len(monitors)
    if n == 0:
        options.append(("No monitors detected", []))
        return options

    for i, m in enumerate(monitors):
        tag = " (primary)" if m.is_primary else ""
        options.append((f"Monitor {i} only  \u2014  {m.width}x{m.height}{tag}", [i]))

    if n >= 2:
        all_indices = list(range(n))
        label_parts = ", ".join(str(i) for i in all_indices)
        options.append((f"All monitors ({label_parts})", all_indices))

    # Add pair combinations for 3+ monitors
    if n >= 3:
        for pair in itertools.combinations(range(n), 2):
            options.append((f"Monitors {pair[0]} and {pair[1]}", list(pair)))

    return options


def _build_platform_monitor_options(monitors: list) -> list[tuple[str, int | None]]:
    """Build per-platform monitor assignment options.

    Returns list of (display_label, monitor_index_or_None) tuples.
    """
    options: list[tuple[str, int | None]] = [("Auto (grid setting)", None)]
    for i, m in enumerate(monitors):
        tag = " (primary)" if m.is_primary else ""
        options.append((f"Monitor {i}  \u2014  {m.width}x{m.height}{tag}", i))
    return options


def _run_dialog(config_path: str, on_config_saved: Callable[[dict], None]) -> None:
    import tkinter as tk
    from tkinter import ttk, colorchooser, messagebox
    from monitor_info import get_monitors
    from config_manager import prepare_config, ConfigValidationError

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    # Snapshot real monitors once for the preview
    real_monitors = get_monitors()

    root = tk.Tk()
    root.title("TableNinja Settings")
    root.geometry("620x620")
    root.minsize(500, 420)
    root.resizable(True, True)

    # --- Global styling ---
    FONT = ("Segoe UI", 11)
    FONT_SMALL = ("Segoe UI", 10)
    FONT_HINT = ("Segoe UI", 9)
    SECTION_PAD = 12

    style = ttk.Style()
    style.configure(".", font=FONT)
    style.configure("TLabel", font=FONT)
    style.configure("TCheckbutton", font=FONT)
    style.configure("TButton", font=FONT, padding=(10, 4))
    style.configure("TLabelframe.Label", font=("Segoe UI", 11, "bold"))
    style.configure("TSpinbox", font=FONT)
    style.configure("TCombobox", font=FONT)
    style.configure("TEntry", font=FONT)
    style.configure("Hint.TLabel", font=FONT_HINT, foreground="gray")
    style.configure("Save.TButton", font=("Segoe UI", 11, "bold"), padding=(16, 5))

    root.option_add("*TCombobox*Listbox.font", FONT)

    # --- Notebook (tabs) ---
    notebook = ttk.Notebook(root)
    notebook.grid(row=0, column=0, sticky="nsew", padx=8, pady=(8, 0))
    root.rowconfigure(0, weight=1)
    root.columnconfigure(0, weight=1)

    # =================================================================
    # Tab 1: Layout
    # =================================================================
    layout_tab = ttk.Frame(notebook, padding=SECTION_PAD)
    notebook.add(layout_tab, text="Layout")

    grid_cfg = config.get("grid", {})
    per_mon = grid_cfg.get("per_monitor", {})

    # --- Monitor selection ---
    monitor_options = _build_monitor_options(real_monitors)
    monitor_labels = [label for label, _ in monitor_options]
    monitor_index_map: dict[str, list[int]] = {label: indices for label, indices in monitor_options}

    current_indices = grid_cfg.get("monitor_indices", [0, 1])
    current_label = ""
    for label, indices in monitor_options:
        if indices == current_indices:
            current_label = label
            break
    if not current_label:
        custom_label = f"Custom ({','.join(str(i) for i in current_indices)})"
        monitor_labels.insert(0, custom_label)
        monitor_index_map[custom_label] = current_indices
        current_label = custom_label

    controls_frame = ttk.Frame(layout_tab)
    controls_frame.grid(row=0, column=0, sticky="nw")

    ttk.Label(controls_frame, text="Monitors:").grid(row=0, column=0, sticky="w", padx=(0, 8))
    mon_select_var = tk.StringVar(value=current_label)
    mon_combo = ttk.Combobox(
        controls_frame, textvariable=mon_select_var,
        values=monitor_labels, width=30, state="readonly",
    )
    mon_combo.grid(row=0, column=1, padx=5, pady=4, sticky="w")

    mon_indices_var = tk.StringVar(value=",".join(str(i) for i in current_indices))

    def _on_monitor_select(event=None):
        label = mon_select_var.get()
        indices = monitor_index_map.get(label, [])
        mon_indices_var.set(",".join(str(i) for i in indices))

    mon_combo.bind("<<ComboboxSelected>>", _on_monitor_select)

    ttk.Label(controls_frame, text="Columns:").grid(row=1, column=0, sticky="w", padx=(0, 8))
    cols_var = tk.IntVar(value=per_mon.get("cols", 2))
    ttk.Spinbox(controls_frame, textvariable=cols_var, from_=1, to=10, width=6, font=FONT).grid(
        row=1, column=1, padx=5, pady=4, sticky="w"
    )

    ttk.Label(controls_frame, text="Rows:").grid(row=2, column=0, sticky="w", padx=(0, 8))
    rows_var = tk.IntVar(value=per_mon.get("rows", 2))
    ttk.Spinbox(controls_frame, textvariable=rows_var, from_=1, to=10, width=6, font=FONT).grid(
        row=2, column=1, padx=5, pady=4, sticky="w"
    )

    ttk.Label(controls_frame, text="Padding:").grid(row=3, column=0, sticky="w", padx=(0, 8))
    padding_var = tk.IntVar(value=grid_cfg.get("padding", 0))
    ttk.Spinbox(controls_frame, textvariable=padding_var, from_=0, to=100, width=6, font=FONT).grid(
        row=3, column=1, padx=5, pady=4, sticky="w"
    )

    ttk.Label(controls_frame, text="Gap:").grid(row=4, column=0, sticky="w", padx=(0, 8))
    gap_var = tk.IntVar(value=grid_cfg.get("gap", 0))
    ttk.Spinbox(controls_frame, textvariable=gap_var, from_=0, to=100, width=6, font=FONT).grid(
        row=4, column=1, padx=5, pady=4, sticky="w"
    )

    ttk.Label(controls_frame, text="Distribution:").grid(row=5, column=0, sticky="w", padx=(0, 8))
    dist_var = tk.StringVar(value=grid_cfg.get("distribution", "balanced"))
    ttk.Combobox(
        controls_frame, textvariable=dist_var,
        values=["balanced", "fill_first"], width=14, state="readonly",
    ).grid(row=5, column=1, padx=5, pady=4, sticky="w")

    # --- Window Size ---
    window_size = grid_cfg.get("window_size")
    ws_w_str = str(window_size["width"]) if window_size else ""
    ws_h_str = str(window_size["height"]) if window_size else ""

    ttk.Label(controls_frame, text="Win width:").grid(row=6, column=0, sticky="w", padx=(0, 8))
    ws_w_var = tk.StringVar(value=ws_w_str)
    ttk.Entry(controls_frame, textvariable=ws_w_var, width=10, font=FONT).grid(
        row=6, column=1, padx=5, pady=4, sticky="w"
    )

    ttk.Label(controls_frame, text="Win height:").grid(row=7, column=0, sticky="w", padx=(0, 8))
    ws_h_var = tk.StringVar(value=ws_h_str)
    ttk.Entry(controls_frame, textvariable=ws_h_var, width=10, font=FONT).grid(
        row=7, column=1, padx=5, pady=4, sticky="w"
    )

    ttk.Label(controls_frame, text="Leave blank to auto-fill grid cells", style="Hint.TLabel").grid(
        row=8, column=0, columnspan=2, sticky="w", pady=(4, 0)
    )

    # --- Live preview canvas ---
    preview = tk.Canvas(
        layout_tab, width=280, height=180,
        bg="#2b2b2b", highlightthickness=1, highlightbackground="#555",
    )
    preview.grid(row=0, column=1, padx=(14, 0), sticky="ne")

    _preview_after_id: list[int | None] = [None]

    def _update_preview(event=None):
        preview.delete("all")
        if not real_monitors:
            preview.create_text(140, 90, text="No monitors", fill="#888", font=FONT_HINT)
            return

        try:
            indices_str = mon_indices_var.get()
            active_indices = [int(x.strip()) for x in indices_str.split(",") if x.strip()]
        except ValueError:
            active_indices = []

        try:
            cols = max(1, cols_var.get())
            rows = max(1, rows_var.get())
            padding = max(0, padding_var.get())
            gap = max(0, gap_var.get())
        except (tk.TclError, ValueError):
            return

        cw = preview.winfo_width() or 280
        ch = preview.winfo_height() or 180
        margin = 14

        min_x = min(m.x for m in real_monitors)
        min_y = min(m.y for m in real_monitors)
        max_x = max(m.x + m.width for m in real_monitors)
        max_y = max(m.y + m.height for m in real_monitors)
        total_w = max_x - min_x
        total_h = max_y - min_y

        if total_w == 0 or total_h == 0:
            return

        scale = min((cw - 2 * margin) / total_w, (ch - 2 * margin) / total_h)
        off_x = margin + ((cw - 2 * margin) - total_w * scale) / 2
        off_y = margin + ((ch - 2 * margin) - total_h * scale) / 2

        def to_canvas(px, py):
            return off_x + (px - min_x) * scale, off_y + (py - min_y) * scale

        for i, m in enumerate(real_monitors):
            x1, y1 = to_canvas(m.x, m.y)
            x2, y2 = to_canvas(m.x + m.width, m.y + m.height)
            is_active = i in active_indices

            fill = "#3a3a4a" if is_active else "#1e1e1e"
            outline = "#6a6a8a" if is_active else "#333"
            preview.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline, width=1)

            label_x = (x1 + x2) / 2
            label_y = y1 + 12
            preview.create_text(
                label_x, label_y, text=f"Monitor {i}",
                fill="#aaa" if is_active else "#555", font=("Segoe UI", 8),
            )

            if is_active:
                pad_s = padding * scale
                gap_s = gap * scale
                inner_x1 = x1 + pad_s
                inner_y1 = y1 + pad_s
                inner_x2 = x2 - pad_s
                inner_y2 = y2 - pad_s
                inner_w = inner_x2 - inner_x1
                inner_h = inner_y2 - inner_y1

                if inner_w <= 0 or inner_h <= 0:
                    continue

                usable_w = inner_w - max(0, cols - 1) * gap_s
                usable_h = inner_h - max(0, rows - 1) * gap_s
                cell_w = usable_w / cols
                cell_h = usable_h / rows

                if cell_w <= 0 or cell_h <= 0:
                    continue

                for r in range(rows):
                    for c in range(cols):
                        cx1 = inner_x1 + c * (cell_w + gap_s)
                        cy1 = inner_y1 + r * (cell_h + gap_s)
                        cx2 = cx1 + cell_w
                        cy2 = cy1 + cell_h
                        preview.create_rectangle(
                            cx1, cy1, cx2, cy2,
                            fill="#4a5a6a", outline="#7a8a9a", width=1,
                        )

    def _schedule_preview(*args):
        if _preview_after_id[0] is not None:
            root.after_cancel(_preview_after_id[0])
        _preview_after_id[0] = root.after(50, _update_preview)

    mon_indices_var.trace_add("write", _schedule_preview)
    cols_var.trace_add("write", _schedule_preview)
    rows_var.trace_add("write", _schedule_preview)
    padding_var.trace_add("write", _schedule_preview)
    gap_var.trace_add("write", _schedule_preview)
    dist_var.trace_add("write", _schedule_preview)
    preview.bind("<Configure>", _schedule_preview)

    # =================================================================
    # Tab 2: Platforms
    # =================================================================
    plat_tab = ttk.Frame(notebook, padding=SECTION_PAD)
    notebook.add(plat_tab, text="Platforms")

    platform_vars: dict[str, tk.BooleanVar] = {}
    platform_monitor_vars: dict[str, tk.StringVar] = {}

    plat_mon_options = _build_platform_monitor_options(real_monitors)
    plat_mon_labels = [label for label, _ in plat_mon_options]
    plat_mon_value_map: dict[str, int | None] = {label: val for label, val in plat_mon_options}

    ttk.Label(plat_tab, text="Platform", font=("Segoe UI", 10, "bold")).grid(
        row=0, column=0, sticky="w", padx=(0, 16)
    )
    ttk.Label(plat_tab, text="Enabled", font=("Segoe UI", 10, "bold")).grid(
        row=0, column=1, sticky="w", padx=(0, 16)
    )
    ttk.Label(plat_tab, text="Monitor", font=("Segoe UI", 10, "bold")).grid(
        row=0, column=2, sticky="w"
    )

    for i, (pkey, pcfg) in enumerate(config.get("platforms", {}).items()):
        row = i + 1
        display_name = pkey.replace("_", " ").title()
        ttk.Label(plat_tab, text=display_name).grid(row=row, column=0, sticky="w", padx=(0, 16), pady=4)

        var = tk.BooleanVar(value=pcfg.get("enabled", True))
        platform_vars[pkey] = var
        ttk.Checkbutton(plat_tab, variable=var).grid(row=row, column=1, sticky="w", padx=(0, 16), pady=4)

        # Find current monitor assignment label
        current_mon = pcfg.get("monitor")
        current_mon_label = plat_mon_labels[0]  # "Auto (grid setting)"
        for lbl, val in plat_mon_options:
            if val == current_mon:
                current_mon_label = lbl
                break

        mon_var = tk.StringVar(value=current_mon_label)
        platform_monitor_vars[pkey] = mon_var
        ttk.Combobox(
            plat_tab, textvariable=mon_var,
            values=plat_mon_labels, width=30, state="readonly",
        ).grid(row=row, column=2, sticky="w", pady=4)

    hint_row = len(config.get("platforms", {})) + 1
    ttk.Label(
        plat_tab,
        text="\"Auto\" uses the global monitor/grid setting. Specific monitor overrides grid routing.",
        style="Hint.TLabel",
        wraplength=450,
    ).grid(row=hint_row, column=0, columnspan=3, sticky="w", pady=(12, 0))

    # =================================================================
    # Tab 3: Hotkeys
    # =================================================================
    hk_tab = ttk.Frame(notebook, padding=SECTION_PAD)
    notebook.add(hk_tab, text="Hotkeys")

    layout_commands_cfg = config.get("layout_commands", {})
    platform_filter_default = layout_commands_cfg.get("platform_filter", [])
    if not isinstance(platform_filter_default, list):
        platform_filter_default = []
    platform_filter_str = ",".join(str(p) for p in platform_filter_default)

    tile_all_default = config.get("hotkey_tile_all", config.get("hotkey", "ctrl+shift+t"))
    tile_active_default = config.get("hotkey_tile_active_monitor", "ctrl+shift+a")
    tile_platform_default = config.get("hotkey_tile_platform", "ctrl+shift+p")

    ttk.Label(hk_tab, text="Tile all:").grid(row=0, column=0, sticky="w", padx=(0, 8))
    tile_all_hk = ttk.Entry(hk_tab, width=24, font=FONT)
    tile_all_hk.insert(0, tile_all_default)
    tile_all_hk.grid(row=0, column=1, padx=5, pady=4)

    ttk.Label(hk_tab, text="Tile active monitor:").grid(row=1, column=0, sticky="w", padx=(0, 8))
    tile_active_hk = ttk.Entry(hk_tab, width=24, font=FONT)
    tile_active_hk.insert(0, tile_active_default)
    tile_active_hk.grid(row=1, column=1, padx=5, pady=4)

    ttk.Label(hk_tab, text="Tile platform filter:").grid(row=2, column=0, sticky="w", padx=(0, 8))
    tile_platform_hk = ttk.Entry(hk_tab, width=24, font=FONT)
    tile_platform_hk.insert(0, tile_platform_default)
    tile_platform_hk.grid(row=2, column=1, padx=5, pady=4)

    ttk.Label(hk_tab, text="Cycle next:").grid(row=3, column=0, sticky="w", padx=(0, 8))
    next_hk = ttk.Entry(hk_tab, width=22, font=FONT)
    next_hk.insert(0, config.get("hotkey_cycle_next", "f5"))
    next_hk.grid(row=3, column=1, padx=5, pady=4)

    ttk.Label(hk_tab, text="Cycle prev:").grid(row=4, column=0, sticky="w", padx=(0, 8))
    prev_hk = ttk.Entry(hk_tab, width=22, font=FONT)
    prev_hk.insert(0, config.get("hotkey_cycle_prev", "f6"))
    prev_hk.grid(row=4, column=1, padx=5, pady=4)

    ttk.Label(hk_tab, text="Platform filter (comma-separated keys):").grid(
        row=5, column=0, sticky="w", padx=(0, 8)
    )
    platform_filter_var = tk.StringVar(value=platform_filter_str)
    ttk.Entry(hk_tab, textvariable=platform_filter_var, width=32, font=FONT).grid(
        row=5, column=1, padx=5, pady=4, sticky="w"
    )

    ttk.Label(hk_tab, text="Example: pokerstars,ggpoker", style="Hint.TLabel").grid(
        row=6, column=0, columnspan=2, sticky="w", pady=(4, 0)
    )

    ttk.Label(hk_tab, text="Changes require restart", style="Hint.TLabel").grid(
        row=7, column=0, columnspan=2, sticky="w", pady=(4, 0)
    )

    # =================================================================
    # Tab 4: Appearance
    # =================================================================
    appear_tab = ttk.Frame(notebook, padding=SECTION_PAD)
    notebook.add(appear_tab, text="Appearance")

    cycling_cfg = config.get("cycling", {})
    hl_color = cycling_cfg.get("highlight_color", [255, 165, 0])
    color_var = list(hl_color)  # mutable copy

    color_preview = tk.Canvas(appear_tab, width=28, height=28, highlightthickness=1, highlightbackground="#999")
    _set_preview_color(color_preview, color_var)
    color_preview.grid(row=0, column=2, padx=(8, 0))

    def _pick_color() -> None:
        result = colorchooser.askcolor(
            initialcolor=_rgb_tuple(color_var),
            title="Highlight Color",
            parent=root,
        )
        if result and result[0]:
            color_var[:] = [int(c) for c in result[0]]
            _set_preview_color(color_preview, color_var)

    ttk.Label(appear_tab, text="Color:").grid(row=0, column=0, sticky="w", padx=(0, 8))
    ttk.Button(appear_tab, text="Choose...", command=_pick_color).grid(row=0, column=1, padx=5, pady=4)

    ttk.Label(appear_tab, text="Thickness:").grid(row=1, column=0, sticky="w", padx=(0, 8))
    thick_var = tk.IntVar(value=cycling_cfg.get("border_thickness", 4))
    ttk.Spinbox(appear_tab, textvariable=thick_var, from_=1, to=20, width=6, font=FONT).grid(
        row=1, column=1, padx=5, pady=4, sticky="w"
    )

    ttk.Label(appear_tab, text="Cycle scope:").grid(row=2, column=0, sticky="w", padx=(0, 8))
    cycle_scope_var = tk.StringVar(value=cycling_cfg.get("scope", "all"))
    ttk.Combobox(
        appear_tab,
        textvariable=cycle_scope_var,
        values=["all", "platform", "current_monitor"],
        width=20,
        state="readonly",
    ).grid(row=2, column=1, padx=5, pady=4, sticky="w")

    wrap_var = tk.BooleanVar(value=cycling_cfg.get("wrap", True))
    ttk.Checkbutton(appear_tab, text="Wrap cycling at ends", variable=wrap_var).grid(
        row=3, column=0, columnspan=2, sticky="w", pady=4
    )

    skip_min_var = tk.BooleanVar(value=cycling_cfg.get("skip_minimized", False))
    ttk.Checkbutton(appear_tab, text="Skip minimized tables", variable=skip_min_var).grid(
        row=4, column=0, columnspan=2, sticky="w", pady=4
    )

    ttk.Label(
        appear_tab,
        text="Scope 'platform' uses platform filter from Hotkeys tab.",
        style="Hint.TLabel",
    ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(4, 0))

    # Focus guard settings
    tracking_cfg = config.get("tracking", {})
    ttk.Label(appear_tab, text="Focus guard mode:").grid(row=6, column=0, sticky="w", padx=(0, 8))
    focus_mode_var = tk.StringVar(value=tracking_cfg.get("focus_guard_mode", "strict"))
    ttk.Combobox(
        appear_tab,
        textvariable=focus_mode_var,
        values=["strict", "normal", "relaxed"],
        width=20,
        state="readonly",
    ).grid(row=6, column=1, padx=5, pady=4, sticky="w")

    focus_allow_default = tracking_cfg.get("focus_allowlist", [])
    if not isinstance(focus_allow_default, list):
        focus_allow_default = []
    focus_allow_var = tk.StringVar(value=",".join(focus_allow_default))
    ttk.Label(appear_tab, text="Focus allowlist:").grid(row=7, column=0, sticky="w", padx=(0, 8))
    ttk.Entry(appear_tab, textvariable=focus_allow_var, width=32, font=FONT).grid(
        row=7, column=1, padx=5, pady=4, sticky="w"
    )
    ttk.Label(
        appear_tab,
        text="Use tokens like: title:auth, class:#32770, process:notepad.exe",
        style="Hint.TLabel",
        wraplength=420,
    ).grid(row=8, column=0, columnspan=3, sticky="w", pady=(0, 4))

    # =================================================================
    # Button bar (pinned at bottom, outside notebook)
    # =================================================================
    sep = ttk.Separator(root, orient="horizontal")
    sep.grid(row=1, column=0, sticky="ew")

    btn_frame = ttk.Frame(root, padding=(14, 10))
    btn_frame.grid(row=2, column=0, sticky="ew")

    def _save() -> None:
        # Parse monitor indices from the hidden var
        try:
            indices = [int(x.strip()) for x in mon_indices_var.get().split(",") if x.strip()]
        except ValueError:
            messagebox.showerror("Error", "Invalid monitor selection.", parent=root)
            return

        # Parse optional window size
        w_str = ws_w_var.get().strip()
        h_str = ws_h_var.get().strip()
        if w_str and h_str:
            try:
                win_size = {"width": int(w_str), "height": int(h_str)}
            except ValueError:
                messagebox.showerror("Error", "Window size must be integers.", parent=root)
                return
        else:
            win_size = None

        # Build updated platforms dict preserving all detection rules
        new_platforms = {}
        for pkey, pcfg in config.get("platforms", {}).items():
            # Resolve monitor assignment
            mon_label = platform_monitor_vars[pkey].get() if pkey in platform_monitor_vars else ""
            mon_value = plat_mon_value_map.get(mon_label)  # None for "Auto"

            new_platforms[pkey] = {
                **pcfg,
                "enabled": platform_vars[pkey].get() if pkey in platform_vars else pcfg.get("enabled", True),
                "monitor": mon_value,
            }

        # Parse layout command platform filter
        platform_filter = [
            p.strip() for p in platform_filter_var.get().split(",") if p.strip()
        ]
        focus_allowlist = [
            p.strip() for p in focus_allow_var.get().split(",") if p.strip()
        ]

        tile_all_hotkey = tile_all_hk.get().strip()
        tile_active_hotkey = tile_active_hk.get().strip()
        tile_platform_hotkey = tile_platform_hk.get().strip()

        new_config = {
            **config,
            # Keep legacy alias for compatibility
            "hotkey": tile_all_hotkey,
            "hotkey_tile_all": tile_all_hotkey,
            "hotkey_tile_active_monitor": tile_active_hotkey,
            "hotkey_tile_platform": tile_platform_hotkey,
            "hotkey_cycle_next": next_hk.get().strip(),
            "hotkey_cycle_prev": prev_hk.get().strip(),
            "layout_commands": {
                **config.get("layout_commands", {}),
                "platform_filter": platform_filter,
            },
            "platforms": new_platforms,
            "grid": {
                **config.get("grid", {}),
                "monitor_indices": indices,
                "padding": padding_var.get(),
                "gap": gap_var.get(),
                "distribution": dist_var.get(),
                "per_monitor": {
                    "cols": cols_var.get(),
                    "rows": rows_var.get(),
                },
                "window_size": win_size,
            },
            "cycling": {
                **config.get("cycling", {}),
                "highlight_color": list(color_var),
                "border_thickness": thick_var.get(),
                "scope": cycle_scope_var.get(),
                "wrap": wrap_var.get(),
                "skip_minimized": skip_min_var.get(),
            },
            "tracking": {
                **config.get("tracking", {}),
                "focus_guard_mode": focus_mode_var.get(),
                "focus_allowlist": focus_allowlist,
            },
        }

        try:
            prepared_config, _, _ = prepare_config(new_config)
        except ConfigValidationError as exc:
            messagebox.showerror(
                "Invalid Configuration",
                "Please fix the following issues:\n\n- " + "\n- ".join(exc.errors),
                parent=root,
            )
            return

        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(prepared_config, f, indent=2, ensure_ascii=False)
            f.write("\n")

        on_config_saved(prepared_config)
        root.destroy()

    ttk.Button(btn_frame, text="Save", command=_save, style="Save.TButton").pack(side="right", padx=(8, 0))
    ttk.Button(btn_frame, text="Cancel", command=root.destroy).pack(side="right")

    # Initial preview draw after window is mapped
    root.after(100, _update_preview)

    root.mainloop()


def _rgb_tuple(color: list[int]) -> tuple[int, int, int]:
    return (color[0], color[1], color[2])


def _set_preview_color(canvas: object, color: list[int]) -> None:
    hex_color = f"#{color[0]:02x}{color[1]:02x}{color[2]:02x}"
    canvas.configure(bg=hex_color)  # type: ignore[union-attr]
