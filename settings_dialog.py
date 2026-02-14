from __future__ import annotations

import itertools
import json
import threading
from typing import Callable


def open_settings_dialog(config_path: str, on_config_saved: Callable[[dict], None]) -> None:
    """Open the CustomTkinter settings dialog in a daemon thread."""

    def _worker() -> None:
        try:
            _run_dialog(config_path, on_config_saved)
        except Exception as exc:
            print(f"ERROR: Failed to open settings dialog: {exc}")

    t = threading.Thread(target=_worker, daemon=True)
    t.start()


def _build_monitor_options(monitors: list) -> list[tuple[str, list[int]]]:
    options: list[tuple[str, list[int]]] = []
    n = len(monitors)
    if n == 0:
        options.append(("No monitors detected", []))
        return options

    for i, m in enumerate(monitors):
        tag = " (primary)" if m.is_primary else ""
        options.append((f"Monitor {i} only - {m.width}x{m.height}{tag}", [i]))

    if n >= 2:
        all_indices = list(range(n))
        label_parts = ", ".join(str(i) for i in all_indices)
        options.append((f"All monitors ({label_parts})", all_indices))

    if n >= 3:
        for pair in itertools.combinations(range(n), 2):
            options.append((f"Monitors {pair[0]} and {pair[1]}", list(pair)))

    return options


def _build_platform_monitor_options(monitors: list) -> list[tuple[str, int | None]]:
    options: list[tuple[str, int | None]] = [("Auto (grid setting)", None)]
    for i, m in enumerate(monitors):
        tag = " (primary)" if m.is_primary else ""
        options.append((f"Monitor {i} - {m.width}x{m.height}{tag}", i))
    return options


def _run_dialog(config_path: str, on_config_saved: Callable[[dict], None]) -> None:
    import tkinter as tk
    from tkinter import colorchooser, messagebox

    try:
        import customtkinter as ctk
    except ImportError as exc:
        raise RuntimeError(
            "CustomTkinter is required. Install it with: pip install customtkinter"
        ) from exc

    from monitor_info import get_monitors
    from config_manager import ConfigValidationError, prepare_config

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    monitors = get_monitors()

    ctk.set_appearance_mode("system")
    ctk.set_default_color_theme("blue")

    root = ctk.CTk()
    root.title("TableNinja Settings")
    root.geometry("980x760")
    root.minsize(820, 620)
    root.grid_rowconfigure(0, weight=1)
    root.grid_columnconfigure(0, weight=1)

    shell = ctk.CTkFrame(root, corner_radius=12)
    shell.grid(row=0, column=0, padx=12, pady=12, sticky="nsew")
    shell.grid_rowconfigure(1, weight=1)
    shell.grid_columnconfigure(0, weight=1)

    header = ctk.CTkLabel(
        shell,
        text="TableNinja Settings",
        font=ctk.CTkFont(size=24, weight="bold"),
    )
    header.grid(row=0, column=0, sticky="w", padx=16, pady=(14, 4))

    tabs = ctk.CTkTabview(shell)
    tabs.grid(row=1, column=0, sticky="nsew", padx=12, pady=12)

    layout_tab = tabs.add("Layout")
    platforms_tab = tabs.add("Platforms")
    hotkeys_tab = tabs.add("Hotkeys")
    appearance_tab = tabs.add("Appearance")

    # --- Layout tab ---
    layout_tab.grid_columnconfigure(0, weight=0)
    layout_tab.grid_columnconfigure(1, weight=1)

    grid_cfg = config.get("grid", {})
    per_mon = grid_cfg.get("per_monitor", {})

    monitor_options = _build_monitor_options(monitors)
    monitor_labels = [label for label, _ in monitor_options]
    monitor_index_map = {label: indices for label, indices in monitor_options}

    current_indices = grid_cfg.get("monitor_indices", [0])
    current_label = ""
    for label, indices in monitor_options:
        if indices == current_indices:
            current_label = label
            break
    if not current_label:
        current_label = f"Custom ({','.join(str(i) for i in current_indices)})"
        monitor_labels.insert(0, current_label)
        monitor_index_map[current_label] = current_indices

    mon_select_var = tk.StringVar(value=current_label)
    mon_indices_var = tk.StringVar(value=",".join(str(i) for i in current_indices))

    cols_var = tk.IntVar(value=per_mon.get("cols", 2))
    rows_var = tk.IntVar(value=per_mon.get("rows", 2))
    padding_var = tk.IntVar(value=grid_cfg.get("padding", 0))
    gap_var = tk.IntVar(value=grid_cfg.get("gap", 0))
    distribution_var = tk.StringVar(value=grid_cfg.get("distribution", "balanced"))
    resize_mode_var = tk.StringVar(value=grid_cfg.get("resize_mode", "resize_fill"))

    window_size = grid_cfg.get("window_size")
    ws_w_var = tk.StringVar(value=str(window_size["width"]) if window_size else "")
    ws_h_var = tk.StringVar(value=str(window_size["height"]) if window_size else "")

    r = 0
    ctk.CTkLabel(layout_tab, text="Monitors").grid(row=r, column=0, sticky="w", padx=10, pady=6)
    mon_combo = ctk.CTkComboBox(layout_tab, values=monitor_labels, variable=mon_select_var, width=300)
    mon_combo.grid(row=r, column=1, sticky="w", padx=10, pady=6)

    def _on_monitor_selected(_choice: str) -> None:
        mon_indices_var.set(",".join(str(i) for i in monitor_index_map.get(mon_select_var.get(), [])))
        _schedule_preview()

    mon_combo.configure(command=_on_monitor_selected)

    r += 1
    ctk.CTkLabel(layout_tab, text="Columns").grid(row=r, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkEntry(layout_tab, textvariable=cols_var, width=120).grid(row=r, column=1, sticky="w", padx=10, pady=6)

    r += 1
    ctk.CTkLabel(layout_tab, text="Rows").grid(row=r, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkEntry(layout_tab, textvariable=rows_var, width=120).grid(row=r, column=1, sticky="w", padx=10, pady=6)

    r += 1
    ctk.CTkLabel(layout_tab, text="Padding").grid(row=r, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkEntry(layout_tab, textvariable=padding_var, width=120).grid(row=r, column=1, sticky="w", padx=10, pady=6)

    r += 1
    ctk.CTkLabel(layout_tab, text="Gap").grid(row=r, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkEntry(layout_tab, textvariable=gap_var, width=120).grid(row=r, column=1, sticky="w", padx=10, pady=6)

    r += 1
    ctk.CTkLabel(layout_tab, text="Distribution").grid(row=r, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkComboBox(
        layout_tab,
        values=["balanced", "fill_first"],
        variable=distribution_var,
        width=200,
    ).grid(row=r, column=1, sticky="w", padx=10, pady=6)

    r += 1
    ctk.CTkLabel(layout_tab, text="Resize mode").grid(row=r, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkComboBox(
        layout_tab,
        values=["resize_fill", "move_only", "ratio_fit"],
        variable=resize_mode_var,
        width=200,
    ).grid(row=r, column=1, sticky="w", padx=10, pady=6)

    r += 1
    ctk.CTkLabel(layout_tab, text="Window width (optional)").grid(row=r, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkEntry(layout_tab, textvariable=ws_w_var, width=120).grid(row=r, column=1, sticky="w", padx=10, pady=6)

    r += 1
    ctk.CTkLabel(layout_tab, text="Window height (optional)").grid(row=r, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkEntry(layout_tab, textvariable=ws_h_var, width=120).grid(row=r, column=1, sticky="w", padx=10, pady=6)

    r += 1
    ctk.CTkLabel(
        layout_tab,
        text="Leave width and height blank to auto-fill cells.",
        text_color=("#4a4a4a", "#c5c5c5"),
    ).grid(row=r, column=0, columnspan=2, sticky="w", padx=10, pady=(4, 2))

    preview = tk.Canvas(
        layout_tab,
        width=380,
        height=220,
        bg="#151515",
        highlightthickness=1,
        highlightbackground="#444",
    )
    preview.grid(row=0, column=2, rowspan=10, sticky="ne", padx=14, pady=8)

    preview_after_id: list[str | None] = [None]

    def _update_preview() -> None:
        preview.delete("all")
        if not monitors:
            preview.create_text(180, 105, text="No monitors", fill="#888")
            return

        try:
            active_indices = [int(x.strip()) for x in mon_indices_var.get().split(",") if x.strip()]
            cols = max(1, int(cols_var.get()))
            rows = max(1, int(rows_var.get()))
            pad = max(0, int(padding_var.get()))
            gap = max(0, int(gap_var.get()))
        except Exception:
            return

        cw = preview.winfo_width() or 380
        ch = preview.winfo_height() or 220
        margin = 14

        min_x = min(m.x for m in monitors)
        min_y = min(m.y for m in monitors)
        max_x = max(m.x + m.width for m in monitors)
        max_y = max(m.y + m.height for m in monitors)
        total_w = max_x - min_x
        total_h = max_y - min_y
        if total_w <= 0 or total_h <= 0:
            return

        scale = min((cw - 2 * margin) / total_w, (ch - 2 * margin) / total_h)
        off_x = margin + ((cw - 2 * margin) - total_w * scale) / 2
        off_y = margin + ((ch - 2 * margin) - total_h * scale) / 2

        def to_canvas(px: int, py: int) -> tuple[float, float]:
            return off_x + (px - min_x) * scale, off_y + (py - min_y) * scale

        for i, m in enumerate(monitors):
            x1, y1 = to_canvas(m.x, m.y)
            x2, y2 = to_canvas(m.x + m.width, m.y + m.height)
            is_active = i in active_indices
            fill = "#1f2d3a" if is_active else "#101010"
            outline = "#5f8398" if is_active else "#303030"
            preview.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline, width=1)
            preview.create_text((x1 + x2) / 2, y1 + 12, text=f"Mon {i}", fill="#b0b0b0")

            if not is_active:
                continue

            pad_s = pad * scale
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

            for row in range(rows):
                for col in range(cols):
                    cx1 = inner_x1 + col * (cell_w + gap_s)
                    cy1 = inner_y1 + row * (cell_h + gap_s)
                    cx2 = cx1 + cell_w
                    cy2 = cy1 + cell_h
                    preview.create_rectangle(cx1, cy1, cx2, cy2, fill="#2f4d63", outline="#7ea7c4")

    def _schedule_preview(*_args: object) -> None:
        if preview_after_id[0] is not None:
            root.after_cancel(preview_after_id[0])
        preview_after_id[0] = root.after(50, _update_preview)

    mon_indices_var.trace_add("write", _schedule_preview)
    cols_var.trace_add("write", _schedule_preview)
    rows_var.trace_add("write", _schedule_preview)
    padding_var.trace_add("write", _schedule_preview)
    gap_var.trace_add("write", _schedule_preview)
    preview.bind("<Configure>", lambda _evt: _schedule_preview())

    # --- Platforms tab ---
    platforms_tab.grid_columnconfigure(0, weight=1)

    platform_vars: dict[str, tk.BooleanVar] = {}
    platform_monitor_vars: dict[str, tk.StringVar] = {}
    plat_mon_options = _build_platform_monitor_options(monitors)
    plat_mon_labels = [label for label, _ in plat_mon_options]
    plat_mon_value_map = {label: val for label, val in plat_mon_options}

    ctk.CTkLabel(platforms_tab, text="Platform", font=ctk.CTkFont(weight="bold")).grid(
        row=0, column=0, sticky="w", padx=10, pady=6
    )
    ctk.CTkLabel(platforms_tab, text="Enabled", font=ctk.CTkFont(weight="bold")).grid(
        row=0, column=1, sticky="w", padx=10, pady=6
    )
    ctk.CTkLabel(platforms_tab, text="Monitor", font=ctk.CTkFont(weight="bold")).grid(
        row=0, column=2, sticky="w", padx=10, pady=6
    )

    for i, (pkey, pcfg) in enumerate(config.get("platforms", {}).items(), start=1):
        ctk.CTkLabel(platforms_tab, text=pkey.replace("_", " ").title()).grid(
            row=i, column=0, sticky="w", padx=10, pady=5
        )
        enabled_var = tk.BooleanVar(value=pcfg.get("enabled", True))
        platform_vars[pkey] = enabled_var
        ctk.CTkCheckBox(platforms_tab, text="", variable=enabled_var).grid(
            row=i, column=1, sticky="w", padx=10, pady=5
        )

        current_mon = pcfg.get("monitor")
        current_mon_label = plat_mon_labels[0]
        for label, value in plat_mon_options:
            if value == current_mon:
                current_mon_label = label
                break
        mon_var = tk.StringVar(value=current_mon_label)
        platform_monitor_vars[pkey] = mon_var
        ctk.CTkComboBox(
            platforms_tab,
            values=plat_mon_labels,
            variable=mon_var,
            width=260,
        ).grid(row=i, column=2, sticky="w", padx=10, pady=5)

    ctk.CTkLabel(
        platforms_tab,
        text="Auto uses global grid monitors. Specific monitor overrides routing.",
        text_color=("#4a4a4a", "#c5c5c5"),
    ).grid(row=len(config.get("platforms", {})) + 1, column=0, columnspan=3, sticky="w", padx=10, pady=10)

    # --- Hotkeys tab ---
    hotkeys_tab.grid_columnconfigure(1, weight=1)

    layout_commands_cfg = config.get("layout_commands", {})
    platform_filter_default = layout_commands_cfg.get("platform_filter", [])
    if not isinstance(platform_filter_default, list):
        platform_filter_default = []

    tile_all_var = tk.StringVar(value=config.get("hotkey_tile_all", config.get("hotkey", "ctrl+shift+t")))
    tile_active_var = tk.StringVar(value=config.get("hotkey_tile_active_monitor", "ctrl+shift+a"))
    tile_platform_var = tk.StringVar(value=config.get("hotkey_tile_platform", "ctrl+shift+p"))
    minimize_all_var = tk.StringVar(value=config.get("hotkey_minimize_all", "ctrl+shift+m"))
    restore_all_var = tk.StringVar(value=config.get("hotkey_restore_all", "ctrl+shift+r"))
    maximize_active_var = tk.StringVar(value=config.get("hotkey_maximize_active", "ctrl+shift+x"))
    cycle_next_var = tk.StringVar(value=config.get("hotkey_cycle_next", "f5"))
    cycle_prev_var = tk.StringVar(value=config.get("hotkey_cycle_prev", "f6"))
    platform_filter_var = tk.StringVar(value=",".join(str(p) for p in platform_filter_default))

    hotkey_rows = [
        ("Tile all", tile_all_var),
        ("Tile active monitor", tile_active_var),
        ("Tile platform filter", tile_platform_var),
        ("Minimize all tables", minimize_all_var),
        ("Restore all tables", restore_all_var),
        ("Maximize active table", maximize_active_var),
        ("Cycle next", cycle_next_var),
        ("Cycle prev", cycle_prev_var),
    ]

    for idx, (label, var) in enumerate(hotkey_rows):
        ctk.CTkLabel(hotkeys_tab, text=label).grid(row=idx, column=0, sticky="w", padx=10, pady=6)
        ctk.CTkEntry(hotkeys_tab, textvariable=var, width=260).grid(row=idx, column=1, sticky="w", padx=10, pady=6)

    ctk.CTkLabel(hotkeys_tab, text="Platform filter (comma-separated platform keys)").grid(
        row=len(hotkey_rows), column=0, sticky="w", padx=10, pady=6
    )
    ctk.CTkEntry(hotkeys_tab, textvariable=platform_filter_var, width=340).grid(
        row=len(hotkey_rows), column=1, sticky="w", padx=10, pady=6
    )

    ctk.CTkLabel(
        hotkeys_tab,
        text="Hotkey changes require app restart.",
        text_color=("#4a4a4a", "#c5c5c5"),
    ).grid(row=len(hotkey_rows) + 1, column=0, columnspan=2, sticky="w", padx=10, pady=(4, 0))

    # --- Appearance tab (cycling + focus guard) ---
    appearance_tab.grid_columnconfigure(1, weight=1)

    cycling_cfg = config.get("cycling", {})
    tracking_cfg = config.get("tracking", {})

    color_var = list(cycling_cfg.get("highlight_color", [255, 165, 0]))
    thickness_var = tk.IntVar(value=cycling_cfg.get("border_thickness", 4))
    cycle_scope_var = tk.StringVar(value=cycling_cfg.get("scope", "all"))
    wrap_var = tk.BooleanVar(value=cycling_cfg.get("wrap", True))
    skip_minimized_var = tk.BooleanVar(value=cycling_cfg.get("skip_minimized", False))
    focus_mode_var = tk.StringVar(value=tracking_cfg.get("focus_guard_mode", "strict"))

    allowlist_default = tracking_cfg.get("focus_allowlist", [])
    if not isinstance(allowlist_default, list):
        allowlist_default = []
    focus_allowlist_var = tk.StringVar(value=",".join(allowlist_default))

    ctk.CTkLabel(appearance_tab, text="Highlight color").grid(row=0, column=0, sticky="w", padx=10, pady=6)
    color_preview = ctk.CTkFrame(appearance_tab, width=28, height=28, corner_radius=4)
    color_preview.grid(row=0, column=1, sticky="w", padx=(10, 80), pady=6)

    def _update_color_preview() -> None:
        color_preview.configure(fg_color=f"#{color_var[0]:02x}{color_var[1]:02x}{color_var[2]:02x}")

    def _pick_color() -> None:
        result = colorchooser.askcolor(initialcolor=(color_var[0], color_var[1], color_var[2]), parent=root)
        if result and result[0]:
            color_var[:] = [int(x) for x in result[0]]
            _update_color_preview()

    ctk.CTkButton(appearance_tab, text="Choose...", command=_pick_color, width=110).grid(
        row=0, column=1, sticky="w", padx=48, pady=6
    )
    _update_color_preview()

    ctk.CTkLabel(appearance_tab, text="Border thickness").grid(row=1, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkEntry(appearance_tab, textvariable=thickness_var, width=120).grid(
        row=1, column=1, sticky="w", padx=10, pady=6
    )

    ctk.CTkLabel(appearance_tab, text="Cycle scope").grid(row=2, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkComboBox(
        appearance_tab,
        values=["all", "platform", "current_monitor"],
        variable=cycle_scope_var,
        width=200,
    ).grid(row=2, column=1, sticky="w", padx=10, pady=6)

    ctk.CTkCheckBox(appearance_tab, text="Wrap cycling at ends", variable=wrap_var).grid(
        row=3, column=0, columnspan=2, sticky="w", padx=10, pady=6
    )
    ctk.CTkCheckBox(appearance_tab, text="Skip minimized tables", variable=skip_minimized_var).grid(
        row=4, column=0, columnspan=2, sticky="w", padx=10, pady=6
    )

    ctk.CTkLabel(appearance_tab, text="Focus guard mode").grid(row=5, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkComboBox(
        appearance_tab,
        values=["strict", "normal", "relaxed"],
        variable=focus_mode_var,
        width=200,
    ).grid(row=5, column=1, sticky="w", padx=10, pady=6)

    ctk.CTkLabel(appearance_tab, text="Focus allowlist").grid(row=6, column=0, sticky="w", padx=10, pady=6)
    ctk.CTkEntry(appearance_tab, textvariable=focus_allowlist_var, width=420).grid(
        row=6, column=1, sticky="w", padx=10, pady=6
    )
    ctk.CTkLabel(
        appearance_tab,
        text="Tokens: title:<part>, class:<part>, process:<part>, or bare token.",
        text_color=("#4a4a4a", "#c5c5c5"),
    ).grid(row=7, column=0, columnspan=2, sticky="w", padx=10, pady=(0, 4))

    # --- Footer buttons ---
    footer = ctk.CTkFrame(shell, fg_color="transparent")
    footer.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 12))

    def _save() -> None:
        try:
            indices = [int(x.strip()) for x in mon_indices_var.get().split(",") if x.strip()]
        except ValueError:
            messagebox.showerror("Error", "Invalid monitor selection.", parent=root)
            return

        ws_w = ws_w_var.get().strip()
        ws_h = ws_h_var.get().strip()
        if ws_w and ws_h:
            try:
                window_size_cfg = {"width": int(ws_w), "height": int(ws_h)}
            except ValueError:
                messagebox.showerror("Error", "Window size must be integers.", parent=root)
                return
        else:
            window_size_cfg = None

        new_platforms: dict[str, dict] = {}
        for pkey, pcfg in config.get("platforms", {}).items():
            label = platform_monitor_vars[pkey].get()
            new_platforms[pkey] = {
                **pcfg,
                "enabled": platform_vars[pkey].get(),
                "monitor": plat_mon_value_map.get(label),
            }

        platform_filter = [p.strip() for p in platform_filter_var.get().split(",") if p.strip()]
        focus_allowlist = [p.strip() for p in focus_allowlist_var.get().split(",") if p.strip()]

        tile_all_hotkey = tile_all_var.get().strip()
        try:
            grid_padding = int(padding_var.get())
            grid_gap = int(gap_var.get())
            grid_cols = int(cols_var.get())
            grid_rows = int(rows_var.get())
            border_thickness = int(thickness_var.get())
        except Exception:
            messagebox.showerror("Error", "Numeric fields must contain valid integers.", parent=root)
            return

        new_config = {
            **config,
            "hotkey": tile_all_hotkey,
            "hotkey_tile_all": tile_all_hotkey,
            "hotkey_tile_active_monitor": tile_active_var.get().strip(),
            "hotkey_tile_platform": tile_platform_var.get().strip(),
            "hotkey_minimize_all": minimize_all_var.get().strip(),
            "hotkey_restore_all": restore_all_var.get().strip(),
            "hotkey_maximize_active": maximize_active_var.get().strip(),
            "hotkey_cycle_next": cycle_next_var.get().strip(),
            "hotkey_cycle_prev": cycle_prev_var.get().strip(),
            "layout_commands": {
                **config.get("layout_commands", {}),
                "platform_filter": platform_filter,
            },
            "platforms": new_platforms,
            "grid": {
                **config.get("grid", {}),
                "monitor_indices": indices,
                "padding": grid_padding,
                "gap": grid_gap,
                "distribution": distribution_var.get(),
                "resize_mode": resize_mode_var.get(),
                "per_monitor": {
                    "cols": grid_cols,
                    "rows": grid_rows,
                },
                "window_size": window_size_cfg,
            },
            "cycling": {
                **config.get("cycling", {}),
                "highlight_color": list(color_var),
                "border_thickness": border_thickness,
                "scope": cycle_scope_var.get(),
                "wrap": bool(wrap_var.get()),
                "skip_minimized": bool(skip_minimized_var.get()),
            },
            "tracking": {
                **config.get("tracking", {}),
                "focus_guard_mode": focus_mode_var.get(),
                "focus_allowlist": focus_allowlist,
            },
        }

        try:
            prepared, _, _ = prepare_config(new_config)
        except ConfigValidationError as exc:
            messagebox.showerror(
                "Invalid Configuration",
                "Please fix the following issues:\n\n- " + "\n- ".join(exc.errors),
                parent=root,
            )
            return

        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(prepared, f, indent=2, ensure_ascii=False)
            f.write("\n")

        on_config_saved(prepared)
        root.destroy()

    ctk.CTkButton(footer, text="Cancel", command=root.destroy, width=120).pack(side="right", padx=(8, 0))
    ctk.CTkButton(footer, text="Save", command=_save, width=120).pack(side="right")

    root.after(120, _update_preview)
    root.mainloop()
