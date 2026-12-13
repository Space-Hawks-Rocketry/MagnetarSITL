import os
from datetime import datetime

import numpy as np


class SimReport:

    # ---- Tunable settings -------------------------------------------------------
    OMEGA_IN_RADIANS = True       # omega is reported in rad/s (converted to deg/s for output)
    EULER_IN_RADIANS = True       # Euler angles (roll, pitch, yaw) are reported in rad (converted to deg for output)
    TERM_VEL_ACCEL_THRESH = 0.5   # [m/s^2] |d(vz)/dt| below this counts as "steady" (~0.05 g)
    TERM_VEL_HOLD_TIME = 1.0      # [s] must stay steady this long to count as terminal velocity
    TERM_VEL_MIN_SPEED = 1.0      # [m/s] ignore "steady" periods slower than this (e.g. near apogee or on the ground)
    PLOT_DPI = 150

    _AXIS_NAMES = ("East (x)", "North (y)", "Up (z)")
    _EULER_NAMES = ("Roll", "Pitch", "Yaw")
    _EVENT_COLORS = ("#9467bd", "#8c564b", "#e377c2", "#17becf", "#bcbd22", "#ff7f0e")
    _AXIS_COLORS = ("#1f77b4", "#2ca02c", "#d62728")
    _TRUE_STYLE = dict(color="#222222", lw=1.8, ls="-")
    _EST_STYLE = dict(color="#1f77b4", lw=1.5, ls="--")

    def __init__(self):
        ## World frame info (ENU)
        self._pos_w_true = [] # (t, (x,y,z))
        self._pos_w_est = [] # (t, (x,y,z))
        self._vel_w_true = [] # (t, (x,y,z))
        self._vel_w_est = [] # (t, (x,y,z))
        self._accel_w_true = [] # (t, (x,y,z))
        self._accel_w_est = [] # (t, (x,y,z))
        self._omega_w_true = [] # (t, (x,y,z))
        self._omega_w_est = [] # (t, (x,y,z))
        self._euler_w_true = [] # (t, (roll, pitch, yaw))
        self._euler_w_est = [] # (t, (roll, pitch, yaw))

        ## Events
        self._events = [] # (t, name)

        ## Body frame info
        # self._vel_b_true = [] # (t, (x,y,z))
        # self._vel_b_est = [] # (t, (x,y,z))
        # self._accel_b_true = [] # (t, (x,y,z))
        # self._accel_b_est = [] # (t, (x,y,z))

    def reportEvent(self, t, name):
        '''Mark a flight event (e.g. "parachute deployed"). Shown as a labeled dotted line on every plot
        and listed in the report.'''
        self._events.append((float(t), str(name)))

    def reportStateEstimate(self, t, pos_w_est=None, vel_w_est=None, accel_w_est=None, omega_w_est=None,
                            euler_w_est=None):
        if pos_w_est is not None:
            self._pos_w_est.append((t, pos_w_est))
        if vel_w_est is not None:
            self._vel_w_est.append((t, vel_w_est))
        if accel_w_est is not None:
            self._accel_w_est.append((t, accel_w_est))
        if omega_w_est is not None:
            self._omega_w_est.append((t, omega_w_est))
        if euler_w_est is not None:
            self._euler_w_est.append((t, euler_w_est))

    def reportStateTruth(self, t, pos_w_true=None, vel_w_true=None, accel_w_true=None, omega_w_true=None,
                         euler_w_true=None):
        if pos_w_true is not None:
            self._pos_w_true.append((t, pos_w_true))
        if vel_w_true is not None:
            self._vel_w_true.append((t, vel_w_true))
        if accel_w_true is not None:
            self._accel_w_true.append((t, accel_w_true))
        if omega_w_true is not None:
            self._omega_w_true.append((t, omega_w_true))
        if euler_w_true is not None:
            self._euler_w_true.append((t, euler_w_true))

    # =============================================================================
    #  Public API
    # =============================================================================

    def plot(self, save_dir=None, show=True):
        '''Plot relevant available data and save img to folder if specified. Plot images will be named
        according to date and time (no risk of overwrite).'''
        import matplotlib.pyplot as plt
        d = self._collect()
        figs = {}

        fig = self._plot_trajectory(d)
        if fig is not None:
            figs["trajectory"] = fig
        fig = self._plot_errors(d)
        if fig is not None:
            figs["errors"] = fig

        if not figs:
            print("[SimReport] Nothing to plot: no data reported.")
            return

        if save_dir is not None:
            stem = self._unique_stem(save_dir, [f"_{k}.png" for k in ("trajectory", "errors")])
            for name, fig in figs.items():
                path = os.path.join(save_dir, f"{stem}_{name}.png")
                fig.savefig(path, dpi=self.PLOT_DPI, bbox_inches="tight")
                print(f"[SimReport] Saved plot: {path}")

        if show:
            plt.show()
        for fig in figs.values():
            plt.close(fig)

    def generateReport(self, save_dir=None):
        '''Log relevant available statistical data to console, and save to folder if specified. Log
        files will be named according to date and time (no risk of overwrite).'''
        d = self._collect()
        text = self._build_report(d)
        print(text)

        if save_dir is not None:
            stem = self._unique_stem(save_dir, ["_report.txt"])
            path = os.path.join(save_dir, f"{stem}_report.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text + "\n")
            print(f"[SimReport] Saved report: {path}")
        return text

    # =============================================================================
    #  Data handling
    # =============================================================================

    @staticmethod
    def _to_arrays(series):
        '''List of (t, (x,y,z)) -> (t[N], v[N,3]) sorted by time, or None if empty.'''
        if not series:
            return None
        n = len(series)
        # One bulk conversion per series (per-sample np.asarray/reshape was the bottleneck)
        t = np.array([s[0] for s in series], dtype=float)
        v = np.array([s[1] for s in series], dtype=float).reshape(n, 3)
        if n > 1 and np.any(np.diff(t) < 0):
            order = np.argsort(t, kind="stable")
            t, v = t[order], v[order]
        return t, v

    def _collect(self):
        # Cache: plot() and generateReport() on the same data only convert it once
        key = (tuple(len(x) for x in (self._pos_w_est, self._pos_w_true, self._vel_w_est, self._vel_w_true,
                                      self._accel_w_est, self._accel_w_true, self._omega_w_est,
                                      self._omega_w_true, self._euler_w_est, self._euler_w_true)),
               self.OMEGA_IN_RADIANS, self.EULER_IN_RADIANS, self.TERM_VEL_ACCEL_THRESH,
               self.TERM_VEL_HOLD_TIME, self.TERM_VEL_MIN_SPEED)
        cache = getattr(self, "_collect_cache", None)
        if cache is not None and cache[0] == key:
            return cache[1]
        d = self._collect_uncached()
        self._collect_cache = (key, d)
        return d

    def _collect_uncached(self):
        def omega(series):
            a = self._to_arrays(series)
            return a if (a is None or not self.OMEGA_IN_RADIANS) else (a[0], np.degrees(a[1]))
        def euler(series):
            a = self._to_arrays(series)
            return a if (a is None or not self.EULER_IN_RADIANS) else (a[0], np.degrees(a[1]))

        d = {
            "pos": (self._to_arrays(self._pos_w_est), self._to_arrays(self._pos_w_true)),
            "vel": (self._to_arrays(self._vel_w_est), self._to_arrays(self._vel_w_true)),
            "accel": (self._to_arrays(self._accel_w_est), self._to_arrays(self._accel_w_true)),
            "omega": (omega(self._omega_w_est), omega(self._omega_w_true)),
            "euler": (euler(self._euler_w_est), euler(self._euler_w_true)),
        }
        d["err"] = {k: self._error(*d[k]) for k in ("pos", "vel", "accel", "omega", "euler")}
        if d["err"]["euler"] is not None:   # wrap angle errors to [-180, 180) so e.g. 359 vs 1 deg = -2 deg
            te, ee = d["err"]["euler"]
            d["err"]["euler"] = (te, (ee + 180.0) % 360.0 - 180.0)

        # Apogee (true & estimated)
        d["apo_true"] = self._apogee(d["pos"][1], d["vel"][1])
        d["apo_est"] = self._apogee(d["pos"][0], d["vel"][0])

        # Ascent/descent split: prefer true apogee, fall back to estimated
        if d["apo_true"] is not None:
            d["split"], d["split_src"] = d["apo_true"][0], "true apogee"
        elif d["apo_est"] is not None:
            d["split"], d["split_src"] = d["apo_est"][0], "estimated apogee"
        else:
            d["split"], d["split_src"] = None, None

        # Terminal velocity (true & estimated)
        d["term_true"] = self._terminal_velocity(d["vel"][1], d["apo_true"])
        d["term_est"] = self._terminal_velocity(d["vel"][0], d["apo_est"])
        return d

    @staticmethod
    def _error(est, true):
        '''est - true, evaluated at estimate timestamps (truth linearly interpolated).'''
        if est is None or true is None:
            return None
        te, ve = est
        tt, vt = true
        mask = (te >= tt[0]) & (te <= tt[-1])
        if not mask.any():
            return None
        te, ve = te[mask], ve[mask]
        vt_i = np.column_stack([np.interp(te, tt, vt[:, i]) for i in range(3)])
        return te, ve - vt_i

    @staticmethod
    def _apogee(pos, vel):
        '''Returns (t_apogee, height or None). Uses max altitude if position is available,
        otherwise the first + to - zero crossing of vertical velocity.'''
        if pos is not None:
            t, p = pos
            i = int(np.argmax(p[:, 2]))
            if i < len(t) - 1:          # max at the last sample = still climbing, no apogee yet
                return t[i], p[i, 2]
            return None
        if vel is not None:
            t, v = vel
            vz = v[:, 2]
            idx = np.where((vz[:-1] > 0) & (vz[1:] <= 0))[0]
            if idx.size:
                i = idx[0]
                frac = vz[i] / (vz[i] - vz[i + 1]) if vz[i] != vz[i + 1] else 0.0
                return t[i] + frac * (t[i + 1] - t[i]), None
        return None

    def _terminal_velocity(self, vel, apogee):
        '''First time after apogee where vertical velocity stays steady (|dvz/dt| small)
        for TERM_VEL_HOLD_TIME while descending. Returns (t, vz) or None.'''
        if vel is None or apogee is None:
            return None
        t, v = vel
        m = t >= apogee[0]
        t, vz = t[m], v[m, 2]
        if t.size < 5:
            return None

        # Smooth vz over ~0.25 s before differentiating (helps with noisy estimates)
        dt = np.median(np.diff(t))
        if dt <= 0:
            return None
        w = max(1, int(round(0.25 / dt)))
        if w > 1:   # centered moving average via running sum: O(N) regardless of window size
            padded = np.pad(vz, (w // 2, w - 1 - w // 2), mode="edge")
            c = np.concatenate(([0.0], np.cumsum(padded)))
            vz_s = (c[w:] - c[:-w]) / w
        else:
            vz_s = vz
        az = np.gradient(vz_s, t)

        steady = (np.abs(az) < self.TERM_VEL_ACCEL_THRESH) & (vz_s < -self.TERM_VEL_MIN_SPEED)
        hold = max(1, int(round(self.TERM_VEL_HOLD_TIME / dt)))
        if steady.size < hold:
            return None
        c = np.concatenate(([0], np.cumsum(steady, dtype=np.int64)))
        window_sum = c[hold:] - c[:-hold]          # number of steady samples in each hold-length window
        hits = np.flatnonzero(window_sum == hold)
        if hits.size == 0:
            return None
        j = hits[0]
        return t[j], vz_s[j]

    @staticmethod
    def _interp_at(series, t_query, axis=2):
        if series is None:
            return None
        t, v = series
        if t_query < t[0] or t_query > t[-1]:
            return None
        return float(np.interp(t_query, t, v[:, axis]))

    @staticmethod
    def _unique_stem(save_dir, suffixes):
        '''YYYY-MM-DD_HH-MM, with (1), (2)... appended if any file with that stem already exists.'''
        os.makedirs(save_dir, exist_ok=True)
        base = datetime.now().strftime("%Y-%m-%d_%H-%M")
        n = 0
        while True:
            stem = base if n == 0 else f"{base}({n})"
            if not any(os.path.exists(os.path.join(save_dir, stem + s)) for s in suffixes):
                return stem
            n += 1

    # =============================================================================
    #  Plotting
    # =============================================================================

    @staticmethod
    def _style_axes(ax):
        ax.grid(True, which="major", alpha=0.35)
        ax.grid(True, which="minor", alpha=0.12, ls=":")
        ax.minorticks_on()
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.tick_params(labelsize=9, labelbottom=True)   # time numbers on every subplot, even with sharex
        ax.set_xlabel("Time [s]", fontsize=9)

    @staticmethod
    def _no_data(ax, title):
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.text(0.5, 0.5, "No data available", ha="center", va="center",
                transform=ax.transAxes, color="0.5", fontsize=11, style="italic")
        # NOTE: don't use set_xticks([]) here: with sharex it wipes the ticks off every subplot
        ax.tick_params(axis="both", which="both", bottom=False, left=False,
                       labelbottom=False, labelleft=False)
        for s in ax.spines.values():
            s.set_color("0.85")

    @staticmethod
    def _set_window_title(fig, title):
        try:
            fig.canvas.manager.set_window_title(title)
        except AttributeError:
            pass  # non-interactive backend

    def _annotate_point(self, ax, x, y, text, color, offset):
        ax.plot(x, y, marker="o", ms=7, color=color, mec="white", mew=1.2, zorder=5, ls="none")
        ax.annotate(text, xy=(x, y), xytext=offset, textcoords="offset points", fontsize=8.5,
                    color=color, ha="left" if offset[0] >= 0 else "right", va="center",
                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=color, lw=0.8, alpha=0.6),
                    arrowprops=dict(arrowstyle="-", color=color, lw=0.8), zorder=6)

    def _plot_trajectory(self, d):
        (pe, pt), (ve, vt), (ae, at), (ee, et) = d["pos"], d["vel"], d["accel"], d["euler"]
        if all(x is None for x in (pe, pt, ve, vt, ae, at, ee, et)):
            return None

        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(4, 3, figsize=(17, 16.5), sharex=True)
        title = "Trajectory: Estimated vs. True (World Frame, ENU)"
        fig.suptitle(title, fontsize=15, fontweight="bold")
        self._set_window_title(fig, title)

        # Column order: Altitude first (most relevant), then East, North
        cols = [(2, "Altitude (z)"), (0, "East (x)"), (1, "North (y)")]
        euler_cols = [(i, n) for i, n in enumerate(self._EULER_NAMES)]
        rows = [("Position", "m", pe, pt, cols), ("Velocity", "m/s", ve, vt, cols),
                ("Acceleration", "m/s²", ae, at, cols), ("Angle", "deg", ee, et, euler_cols)]

        for r, (qty, unit, est, true, row_cols) in enumerate(rows):
            for c, (ax_i, name) in enumerate(row_cols):
                ax = axes[r, c]
                sub_title = f"{name} {qty}" if qty != "Angle" else f"{name} Angle (Euler, World Frame)"
                if est is None and true is None:
                    self._no_data(ax, sub_title)
                    continue
                if true is not None:
                    ax.plot(true[0], true[1][:, ax_i], label="True", **self._TRUE_STYLE)
                if est is not None:
                    ax.plot(est[0], est[1][:, ax_i], label="Estimated", **self._EST_STYLE)

                if r < 2 and ax_i == 2:
                    self._decorate_z(ax, d, is_pos=(r == 0))

                self._draw_events(ax)
                ax.set_title(sub_title, fontsize=11, fontweight="bold")
                ax.set_ylabel(f"{qty} [{unit}]")
                self._style_axes(ax)
                ax.legend(fontsize=8, loc="best", framealpha=0.9)

        fig.tight_layout(rect=(0, 0, 1, 0.96))
        return fig

    def _draw_events(self, ax):
        '''Labeled dotted vertical line per reported event. Same color for an event on every plot.'''
        if not self._events:
            return
        from matplotlib.transforms import blended_transform_factory
        trans = blended_transform_factory(ax.transData, ax.transAxes)   # x in seconds, y in axes fraction
        for k, (t_ev, name) in enumerate(sorted(self._events, key=lambda e: e[0])):
            color = self._EVENT_COLORS[k % len(self._EVENT_COLORS)]
            ax.axvline(t_ev, color=color, ls=":", lw=1.6, zorder=3, label=name)
            # ax.text(t_ev, 0.97, f"{name} ", transform=trans, rotation=90, ha="right", va="top",
            #         fontsize=7.5, color=color, fontweight="bold", zorder=4,
            #         bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))

    def _decorate_z(self, ax, d, is_pos):
        '''Apogee points + terminal velocity lines on the z plots.'''
        for kind, color, offset in (("true", self._TRUE_STYLE["color"], (-18, -36)),
                                    ("est", self._EST_STYLE["color"], (18, -36))):
            label = "True" if kind == "true" else "Est."
            apo = d[f"apo_{kind}"]
            if apo is not None:
                t_ap = apo[0]
                if is_pos and apo[1] is not None:
                    self._annotate_point(ax, t_ap, apo[1],
                                         f"{label} apogee\nt = {t_ap:.2f} s\nh = {apo[1]:.1f} m",
                                         color, offset)
                elif not is_pos:
                    series = d["vel"][0 if kind == "est" else 1]
                    vz = self._interp_at(series, t_ap)
                    if vz is not None:
                        self._annotate_point(ax, t_ap, vz,
                                             f"{label} apogee\nt = {t_ap:.2f} s\nvz = {vz:.2f} m/s",
                                             color, offset)
            term = d[f"term_{kind}"]
            if term is not None:
                ax.axvline(term[0], color=color, ls=":", lw=1.4,
                           label=f"{label} terminal vel. (t = {term[0]:.2f} s, {term[1]:.1f} m/s)")

    def _plot_errors(self, d):
        errs = d["err"]
        if all(e is None for e in errs.values()):
            return None

        import matplotlib.pyplot as plt
        fig = plt.figure(figsize=(16, 13))
        gs = fig.add_gridspec(3, 2)
        ax0 = fig.add_subplot(gs[0, 0])
        axes = [ax0,
                fig.add_subplot(gs[0, 1], sharex=ax0),
                fig.add_subplot(gs[1, 0], sharex=ax0),
                fig.add_subplot(gs[1, 1], sharex=ax0),
                fig.add_subplot(gs[2, :], sharex=ax0)]   # Euler error spans the full bottom row
        title = "Estimation Error (Estimated − True, World Frame, ENU)"
        fig.suptitle(title, fontsize=15, fontweight="bold")
        self._set_window_title(fig, title)

        panels = [("pos", "Position Error", "m"),
                  ("vel", "Velocity Error", "m/s"),
                  ("accel", "Acceleration Error", "m/s²"),
                  ("omega", "Angular Rate Error", "deg/s"),
                  ("euler", "Euler Angle Error (wrapped to ±180°)", "deg")]

        for ax, (key, sub_title, unit) in zip(axes, panels):
            e = errs[key]
            if e is None:
                self._no_data(ax, sub_title)
                continue
            t, v = e
            names = self._EULER_NAMES if key == "euler" else self._AXIS_NAMES
            for i in range(3):
                ax.plot(t, v[:, i], color=self._AXIS_COLORS[i], lw=1.2, label=names[i])
            ax.axhline(0, color="0.3", lw=0.8)
            if d["split"] is not None:
                ax.axvline(d["split"], color="0.45", ls="--", lw=1.0,
                           label=f"Apogee (t = {d['split']:.2f} s)")
            self._draw_events(ax)
            ax.set_title(sub_title, fontsize=11, fontweight="bold")
            ax.set_ylabel(f"Error [{unit}]")
            self._style_axes(ax)
            ax.legend(fontsize=8, loc="best", framealpha=0.9)

        fig.tight_layout(rect=(0, 0, 1, 0.96))
        return fig

    # =============================================================================
    #  Report
    # =============================================================================

    def _build_report(self, d):
        W = 84
        L = []
        L.append("=" * W)
        L.append(f" SIMULATION REPORT{datetime.now().strftime('%Y-%m-%d %H:%M:%S'):>{W - 18}}")
        L.append("=" * W)

        # ---- Apogee -------------------------------------------------------------
        L.append("")
        L.append("APOGEE")
        L.append("-" * W)
        at, ae = d["apo_true"], d["apo_est"]
        if at is None and ae is None:
            L.append("  No position/velocity data available.")
        else:
            def fmt(x, spec, sign=False):
                if x is None:
                    return "—"
                return format(x, ("+" if sign else "") + spec)

            L.append(f"  {'':<20}{'Time [s]':>14}{'Height [m]':>16}")
            L.append(f"  {'True':<20}{fmt(at and at[0], '.3f'):>14}{fmt(at and at[1], '.2f'):>16}")
            L.append(f"  {'Estimated':<20}{fmt(ae and ae[0], '.3f'):>14}{fmt(ae and ae[1], '.2f'):>16}")
            dt_ap = (ae[0] - at[0]) if (at and ae) else None
            dh_ap = (ae[1] - at[1]) if (at and ae and at[1] is not None and ae[1] is not None) else None
            L.append(f"  {'Error (est - true)':<20}{fmt(dt_ap, '.3f', True):>14}{fmt(dh_ap, '.2f', True):>16}")

        # Terminal velocity (bonus context, short)
        for kind, label in (("true", "True"), ("est", "Estimated")):
            tv = d[f"term_{kind}"]
            if tv is not None:
                L.append(f"  {label} terminal velocity reached at t = {tv[0]:.2f} s  (vz = {tv[1]:.2f} m/s)")

        if d["split"] is not None:
            L.append(f"  Ascent/descent split at t = {d['split']:.3f} s ({d['split_src']})")
        else:
            L.append("  Ascent/descent split unavailable (no apogee) — RMSE reported over full flight as 'ascent'.")

        # ---- Events -------------------------------------------------------------
        if self._events:
            L.append("")
            L.append("EVENTS")
            L.append("-" * W)
            for t_ev, name in sorted(self._events, key=lambda e: e[0]):
                L.append(f"  t = {t_ev:>9.3f} s   {name}")

        # ---- Error tables -------------------------------------------------------
        sections = [("pos", "POSITION ERROR", "m"),
                    ("vel", "VELOCITY ERROR", "m/s"),
                    ("accel", "ACCELERATION ERROR", "m/s^2"),
                    ("omega", "ANGULAR RATE ERROR", "deg/s"),
                    ("euler", "EULER ANGLE ERROR", "deg")]
        for key, name, unit in sections:
            L.append("")
            L.append(f"{name} [{unit}]  (est - true)")
            L.append("-" * W)
            e = d["err"][key]
            if e is None:
                L.append("  Not available (missing estimate and/or truth data).")
                continue
            t, v = e
            if d["split"] is not None:
                asc, desc = t <= d["split"], t > d["split"]
            else:
                asc, desc = np.ones_like(t, bool), np.zeros_like(t, bool)

            L.append(f"  {'Axis':<12}{'RMSE ascent':>14}{'RMSE descent':>15}{'Max error':>14}{'at t [s]':>12}")
            for i in range(3):
                col = v[:, i]
                r_a = np.sqrt(np.mean(col[asc] ** 2)) if asc.any() else None
                r_d = np.sqrt(np.mean(col[desc] ** 2)) if desc.any() else None
                k = int(np.argmax(np.abs(col)))
                names = self._EULER_NAMES if key == "euler" else self._AXIS_NAMES
                L.append(f"  {names[i]:<12}"
                         f"{'—' if r_a is None else f'{r_a:.4f}':>14}"
                         f"{'—' if r_d is None else f'{r_d:.4f}':>15}"
                         f"{col[k]:>+14.4f}{t[k]:>12.3f}")

        L.append("")
        L.append("=" * W)
        return "\n".join(L)



# import os
# from datetime import datetime

# import numpy as np


# class SimReport:

#     # ---- Tunable settings -------------------------------------------------------
#     OMEGA_IN_RADIANS = True       # omega is reported in rad/s (converted to deg/s for output)
#     EULER_IN_RADIANS = True       # Euler angles (roll, pitch, yaw) are reported in rad (converted to deg for output)
#     TERM_VEL_ACCEL_THRESH = 0.5   # [m/s^2] |d(vz)/dt| below this counts as "steady" (~0.05 g)
#     TERM_VEL_HOLD_TIME = 1.0      # [s] must stay steady this long to count as terminal velocity
#     TERM_VEL_MIN_SPEED = 1.0      # [m/s] ignore "steady" periods slower than this (e.g. near apogee or on the ground)
#     PLOT_DPI = 150

#     _AXIS_NAMES = ("East (x)", "North (y)", "Up (z)")
#     _EULER_NAMES = ("Roll", "Pitch", "Yaw")
#     _AXIS_COLORS = ("#1f77b4", "#2ca02c", "#d62728")
#     _TRUE_STYLE = dict(color="#222222", lw=1.8, ls="-")
#     _EST_STYLE = dict(color="#1f77b4", lw=1.5, ls="--")

#     def __init__(self):
#         ## World frame info (ENU)
#         self._pos_w_true = [] # (t, (x,y,z))
#         self._pos_w_est = [] # (t, (x,y,z))
#         self._vel_w_true = [] # (t, (x,y,z))
#         self._vel_w_est = [] # (t, (x,y,z))
#         self._accel_w_true = [] # (t, (x,y,z))
#         self._accel_w_est = [] # (t, (x,y,z))
#         self._omega_w_true = [] # (t, (x,y,z))
#         self._omega_w_est = [] # (t, (x,y,z))
#         self._euler_w_true = [] # (t, (roll, pitch, yaw))
#         self._euler_w_est = [] # (t, (roll, pitch, yaw))

#         ## Body frame info
#         # self._vel_b_true = [] # (t, (x,y,z))
#         # self._vel_b_est = [] # (t, (x,y,z))
#         # self._accel_b_true = [] # (t, (x,y,z))
#         # self._accel_b_est = [] # (t, (x,y,z))

#     def reportStateEstimate(self, t, pos_w_est=None, vel_w_est=None, accel_w_est=None, omega_w_est=None,
#                             euler_w_est=None):
#         if pos_w_est is not None:
#             self._pos_w_est.append((t, pos_w_est))
#         if vel_w_est is not None:
#             self._vel_w_est.append((t, vel_w_est))
#         if accel_w_est is not None:
#             self._accel_w_est.append((t, accel_w_est))
#         if omega_w_est is not None:
#             self._omega_w_est.append((t, omega_w_est))
#         if euler_w_est is not None:
#             self._euler_w_est.append((t, euler_w_est))

#     def reportStateTruth(self, t, pos_w_true=None, vel_w_true=None, accel_w_true=None, omega_w_true=None,
#                          euler_w_true=None):
#         if pos_w_true is not None:
#             self._pos_w_true.append((t, pos_w_true))
#         if vel_w_true is not None:
#             self._vel_w_true.append((t, vel_w_true))
#         if accel_w_true is not None:
#             self._accel_w_true.append((t, accel_w_true))
#         if omega_w_true is not None:
#             self._omega_w_true.append((t, omega_w_true))
#         if euler_w_true is not None:
#             self._euler_w_true.append((t, euler_w_true))

#     # =============================================================================
#     #  Public API
#     # =============================================================================

#     def plot(self, save_dir=None, show=True):
#         '''Plot relevant available data and save img to folder if specified. Plot images will be named
#         according to date and time (no risk of overwrite).'''
#         import matplotlib.pyplot as plt
#         d = self._collect()
#         figs = {}

#         fig = self._plot_trajectory(d)
#         if fig is not None:
#             figs["trajectory"] = fig
#         fig = self._plot_errors(d)
#         if fig is not None:
#             figs["errors"] = fig

#         if not figs:
#             print("[SimReport] Nothing to plot: no data reported.")
#             return

#         if save_dir is not None:
#             stem = self._unique_stem(save_dir, [f"_{k}.png" for k in ("trajectory", "errors")])
#             for name, fig in figs.items():
#                 path = os.path.join(save_dir, f"{stem}_{name}.png")
#                 fig.savefig(path, dpi=self.PLOT_DPI, bbox_inches="tight")
#                 print(f"[SimReport] Saved plot: {path}")

#         if show:
#             plt.show()
#         for fig in figs.values():
#             plt.close(fig)

#     def generateReport(self, save_dir=None):
#         '''Log relevant available statistical data to console, and save to folder if specified. Log
#         files will be named according to date and time (no risk of overwrite).'''
#         d = self._collect()
#         text = self._build_report(d)
#         print(text)

#         if save_dir is not None:
#             stem = self._unique_stem(save_dir, ["_report.txt"])
#             path = os.path.join(save_dir, f"{stem}_report.txt")
#             with open(path, "w", encoding="utf-8") as f:
#                 f.write(text + "\n")
#             print(f"[SimReport] Saved report: {path}")
#         return text

#     # =============================================================================
#     #  Data handling
#     # =============================================================================

#     @staticmethod
#     def _to_arrays(series):
#         '''List of (t, (x,y,z)) -> (t[N], v[N,3]) sorted by time, or None if empty.'''
#         if not series:
#             return None
#         n = len(series)
#         # One bulk conversion per series (per-sample np.asarray/reshape was the bottleneck)
#         t = np.array([s[0] for s in series], dtype=float)
#         v = np.array([s[1] for s in series], dtype=float).reshape(n, 3)
#         if n > 1 and np.any(np.diff(t) < 0):
#             order = np.argsort(t, kind="stable")
#             t, v = t[order], v[order]
#         return t, v

#     def _collect(self):
#         # Cache: plot() and generateReport() on the same data only convert it once
#         key = (tuple(len(x) for x in (self._pos_w_est, self._pos_w_true, self._vel_w_est, self._vel_w_true,
#                                       self._accel_w_est, self._accel_w_true, self._omega_w_est,
#                                       self._omega_w_true, self._euler_w_est, self._euler_w_true)),
#                self.OMEGA_IN_RADIANS, self.EULER_IN_RADIANS, self.TERM_VEL_ACCEL_THRESH,
#                self.TERM_VEL_HOLD_TIME, self.TERM_VEL_MIN_SPEED)
#         cache = getattr(self, "_collect_cache", None)
#         if cache is not None and cache[0] == key:
#             return cache[1]
#         d = self._collect_uncached()
#         self._collect_cache = (key, d)
#         return d

#     def _collect_uncached(self):
#         def omega(series):
#             a = self._to_arrays(series)
#             return a if (a is None or not self.OMEGA_IN_RADIANS) else (a[0], np.degrees(a[1]))
#         def euler(series):
#             a = self._to_arrays(series)
#             return a if (a is None or not self.EULER_IN_RADIANS) else (a[0], np.degrees(a[1]))

#         d = {
#             "pos": (self._to_arrays(self._pos_w_est), self._to_arrays(self._pos_w_true)),
#             "vel": (self._to_arrays(self._vel_w_est), self._to_arrays(self._vel_w_true)),
#             "accel": (self._to_arrays(self._accel_w_est), self._to_arrays(self._accel_w_true)),
#             "omega": (omega(self._omega_w_est), omega(self._omega_w_true)),
#             "euler": (euler(self._euler_w_est), euler(self._euler_w_true)),
#         }
#         d["err"] = {k: self._error(*d[k]) for k in ("pos", "vel", "accel", "omega", "euler")}
#         if d["err"]["euler"] is not None:   # wrap angle errors to [-180, 180) so e.g. 359 vs 1 deg = -2 deg
#             te, ee = d["err"]["euler"]
#             d["err"]["euler"] = (te, (ee + 180.0) % 360.0 - 180.0)

#         # Apogee (true & estimated)
#         d["apo_true"] = self._apogee(d["pos"][1], d["vel"][1])
#         d["apo_est"] = self._apogee(d["pos"][0], d["vel"][0])

#         # Ascent/descent split: prefer true apogee, fall back to estimated
#         if d["apo_true"] is not None:
#             d["split"], d["split_src"] = d["apo_true"][0], "true apogee"
#         elif d["apo_est"] is not None:
#             d["split"], d["split_src"] = d["apo_est"][0], "estimated apogee"
#         else:
#             d["split"], d["split_src"] = None, None

#         # Terminal velocity (true & estimated)
#         d["term_true"] = self._terminal_velocity(d["vel"][1], d["apo_true"])
#         d["term_est"] = self._terminal_velocity(d["vel"][0], d["apo_est"])
#         return d

#     @staticmethod
#     def _error(est, true):
#         '''est - true, evaluated at estimate timestamps (truth linearly interpolated).'''
#         if est is None or true is None:
#             return None
#         te, ve = est
#         tt, vt = true
#         mask = (te >= tt[0]) & (te <= tt[-1])
#         if not mask.any():
#             return None
#         te, ve = te[mask], ve[mask]
#         vt_i = np.column_stack([np.interp(te, tt, vt[:, i]) for i in range(3)])
#         return te, ve - vt_i

#     @staticmethod
#     def _apogee(pos, vel):
#         '''Returns (t_apogee, height or None). Uses max altitude if position is available,
#         otherwise the first + to - zero crossing of vertical velocity.'''
#         if pos is not None:
#             t, p = pos
#             i = int(np.argmax(p[:, 2]))
#             if i < len(t) - 1:          # max at the last sample = still climbing, no apogee yet
#                 return t[i], p[i, 2]
#             return None
#         if vel is not None:
#             t, v = vel
#             vz = v[:, 2]
#             idx = np.where((vz[:-1] > 0) & (vz[1:] <= 0))[0]
#             if idx.size:
#                 i = idx[0]
#                 frac = vz[i] / (vz[i] - vz[i + 1]) if vz[i] != vz[i + 1] else 0.0
#                 return t[i] + frac * (t[i + 1] - t[i]), None
#         return None

#     def _terminal_velocity(self, vel, apogee):
#         '''First time after apogee where vertical velocity stays steady (|dvz/dt| small)
#         for TERM_VEL_HOLD_TIME while descending. Returns (t, vz) or None.'''
#         if vel is None or apogee is None:
#             return None
#         t, v = vel
#         m = t >= apogee[0]
#         t, vz = t[m], v[m, 2]
#         if t.size < 5:
#             return None

#         # Smooth vz over ~0.25 s before differentiating (helps with noisy estimates)
#         dt = np.median(np.diff(t))
#         if dt <= 0:
#             return None
#         w = max(1, int(round(0.25 / dt)))
#         if w > 1:   # centered moving average via running sum: O(N) regardless of window size
#             padded = np.pad(vz, (w // 2, w - 1 - w // 2), mode="edge")
#             c = np.concatenate(([0.0], np.cumsum(padded)))
#             vz_s = (c[w:] - c[:-w]) / w
#         else:
#             vz_s = vz
#         az = np.gradient(vz_s, t)

#         steady = (np.abs(az) < self.TERM_VEL_ACCEL_THRESH) & (vz_s < -self.TERM_VEL_MIN_SPEED)
#         hold = max(1, int(round(self.TERM_VEL_HOLD_TIME / dt)))
#         if steady.size < hold:
#             return None
#         c = np.concatenate(([0], np.cumsum(steady, dtype=np.int64)))
#         window_sum = c[hold:] - c[:-hold]          # number of steady samples in each hold-length window
#         hits = np.flatnonzero(window_sum == hold)
#         if hits.size == 0:
#             return None
#         j = hits[0]
#         return t[j], vz_s[j]

#     @staticmethod
#     def _interp_at(series, t_query, axis=2):
#         if series is None:
#             return None
#         t, v = series
#         if t_query < t[0] or t_query > t[-1]:
#             return None
#         return float(np.interp(t_query, t, v[:, axis]))

#     @staticmethod
#     def _unique_stem(save_dir, suffixes):
#         '''YYYY-MM-DD_HH-MM, with (1), (2)... appended if any file with that stem already exists.'''
#         os.makedirs(save_dir, exist_ok=True)
#         base = datetime.now().strftime("%Y-%m-%d_%H-%M")
#         n = 0
#         while True:
#             stem = base if n == 0 else f"{base}({n})"
#             if not any(os.path.exists(os.path.join(save_dir, stem + s)) for s in suffixes):
#                 return stem
#             n += 1

#     # =============================================================================
#     #  Plotting
#     # =============================================================================

#     @staticmethod
#     def _style_axes(ax):
#         ax.grid(True, which="major", alpha=0.35)
#         ax.grid(True, which="minor", alpha=0.12, ls=":")
#         ax.minorticks_on()
#         ax.spines["top"].set_visible(False)
#         ax.spines["right"].set_visible(False)
#         ax.tick_params(labelsize=9, labelbottom=True)   # time numbers on every subplot, even with sharex
#         ax.set_xlabel("Time [s]", fontsize=9)

#     @staticmethod
#     def _no_data(ax, title):
#         ax.set_title(title, fontsize=11, fontweight="bold")
#         ax.text(0.5, 0.5, "No data available", ha="center", va="center",
#                 transform=ax.transAxes, color="0.5", fontsize=11, style="italic")
#         # NOTE: don't use set_xticks([]) here: with sharex it wipes the ticks off every subplot
#         ax.tick_params(axis="both", which="both", bottom=False, left=False,
#                        labelbottom=False, labelleft=False)
#         for s in ax.spines.values():
#             s.set_color("0.85")

#     @staticmethod
#     def _set_window_title(fig, title):
#         try:
#             fig.canvas.manager.set_window_title(title)
#         except AttributeError:
#             pass  # non-interactive backend

#     def _annotate_point(self, ax, x, y, text, color, offset):
#         ax.plot(x, y, marker="o", ms=7, color=color, mec="white", mew=1.2, zorder=5, ls="none")
#         ax.annotate(text, xy=(x, y), xytext=offset, textcoords="offset points", fontsize=8.5,
#                     color=color, ha="left" if offset[0] >= 0 else "right", va="center",
#                     bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=color, lw=0.8, alpha=0.9),
#                     arrowprops=dict(arrowstyle="-", color=color, lw=0.8), zorder=6)

#     def _plot_trajectory(self, d):
#         (pe, pt), (ve, vt), (ee, et) = d["pos"], d["vel"], d["euler"]
#         if all(x is None for x in (pe, pt, ve, vt, ee, et)):
#             return None

#         import matplotlib.pyplot as plt
#         fig, axes = plt.subplots(3, 3, figsize=(17, 12.5), sharex=True)
#         title = "Trajectory: Estimated vs. True (World Frame, ENU)"
#         fig.suptitle(title, fontsize=15, fontweight="bold")
#         self._set_window_title(fig, title)

#         # Column order: Altitude first (most relevant), then East, North
#         cols = [(2, "Altitude (z)"), (0, "East (x)"), (1, "North (y)")]
#         euler_cols = [(i, n) for i, n in enumerate(self._EULER_NAMES)]
#         rows = [("Position", "m", pe, pt, cols), ("Velocity", "m/s", ve, vt, cols),
#                 ("Angle", "deg", ee, et, euler_cols)]

#         for r, (qty, unit, est, true, row_cols) in enumerate(rows):
#             for c, (ax_i, name) in enumerate(row_cols):
#                 ax = axes[r, c]
#                 sub_title = f"{name} {qty}" if r < 2 else f"{name} Angle (Euler, World Frame)"
#                 if est is None and true is None:
#                     self._no_data(ax, sub_title)
#                     continue
#                 if true is not None:
#                     ax.plot(true[0], true[1][:, ax_i], label="True", **self._TRUE_STYLE)
#                 if est is not None:
#                     ax.plot(est[0], est[1][:, ax_i], label="Estimated", **self._EST_STYLE)

#                 if r < 2 and ax_i == 2:
#                     self._decorate_z(ax, d, is_pos=(r == 0))

#                 ax.set_title(sub_title, fontsize=11, fontweight="bold")
#                 ax.set_ylabel(f"{qty} [{unit}]")
#                 self._style_axes(ax)
#                 ax.legend(fontsize=8, loc="best", framealpha=0.9)

#         fig.tight_layout(rect=(0, 0, 1, 0.96))
#         return fig

#     def _decorate_z(self, ax, d, is_pos):
#         '''Apogee points + terminal velocity lines on the z plots.'''
#         for kind, color, offset in (("true", self._TRUE_STYLE["color"], (-18, -36)),
#                                     ("est", self._EST_STYLE["color"], (18, -36))):
#             label = "True" if kind == "true" else "Est."
#             apo = d[f"apo_{kind}"]
#             if apo is not None:
#                 t_ap = apo[0]
#                 if is_pos and apo[1] is not None:
#                     self._annotate_point(ax, t_ap, apo[1],
#                                          f"{label} apogee\nt = {t_ap:.2f} s\nh = {apo[1]:.1f} m",
#                                          color, offset)
#                 elif not is_pos:
#                     series = d["vel"][0 if kind == "est" else 1]
#                     vz = self._interp_at(series, t_ap)
#                     if vz is not None:
#                         self._annotate_point(ax, t_ap, vz,
#                                              f"{label} apogee\nt = {t_ap:.2f} s\nvz = {vz:.2f} m/s",
#                                              color, offset)
#             term = d[f"term_{kind}"]
#             if term is not None:
#                 ax.axvline(term[0], color=color, ls=":", lw=1.4,
#                            label=f"{label} terminal vel. (t = {term[0]:.2f} s, {term[1]:.1f} m/s)")

#     def _plot_errors(self, d):
#         errs = d["err"]
#         if all(e is None for e in errs.values()):
#             return None

#         import matplotlib.pyplot as plt
#         fig = plt.figure(figsize=(16, 13))
#         gs = fig.add_gridspec(3, 2)
#         ax0 = fig.add_subplot(gs[0, 0])
#         axes = [ax0,
#                 fig.add_subplot(gs[0, 1], sharex=ax0),
#                 fig.add_subplot(gs[1, 0], sharex=ax0),
#                 fig.add_subplot(gs[1, 1], sharex=ax0),
#                 fig.add_subplot(gs[2, :], sharex=ax0)]   # Euler error spans the full bottom row
#         title = "Estimation Error (Estimated − True, World Frame, ENU)"
#         fig.suptitle(title, fontsize=15, fontweight="bold")
#         self._set_window_title(fig, title)

#         panels = [("pos", "Position Error", "m"),
#                   ("vel", "Velocity Error", "m/s"),
#                   ("accel", "Acceleration Error", "m/s²"),
#                   ("omega", "Angular Rate Error", "deg/s"),
#                   ("euler", "Euler Angle Error (wrapped to ±180°)", "deg")]

#         for ax, (key, sub_title, unit) in zip(axes, panels):
#             e = errs[key]
#             if e is None:
#                 self._no_data(ax, sub_title)
#                 continue
#             t, v = e
#             names = self._EULER_NAMES if key == "euler" else self._AXIS_NAMES
#             for i in range(3):
#                 ax.plot(t, v[:, i], color=self._AXIS_COLORS[i], lw=1.2, label=names[i])
#             ax.axhline(0, color="0.3", lw=0.8)
#             if d["split"] is not None:
#                 ax.axvline(d["split"], color="0.45", ls="--", lw=1.0,
#                            label=f"Apogee (t = {d['split']:.2f} s)")
#             ax.set_title(sub_title, fontsize=11, fontweight="bold")
#             ax.set_ylabel(f"Error [{unit}]")
#             self._style_axes(ax)
#             ax.legend(fontsize=8, loc="best", framealpha=0.9)

#         fig.tight_layout(rect=(0, 0, 1, 0.96))
#         return fig

#     # =============================================================================
#     #  Report
#     # =============================================================================

#     def _build_report(self, d):
#         W = 84
#         L = []
#         L.append("=" * W)
#         L.append(f" SIMULATION REPORT{datetime.now().strftime('%Y-%m-%d %H:%M:%S'):>{W - 18}}")
#         L.append("=" * W)

#         # ---- Apogee -------------------------------------------------------------
#         L.append("")
#         L.append("APOGEE")
#         L.append("-" * W)
#         at, ae = d["apo_true"], d["apo_est"]
#         if at is None and ae is None:
#             L.append("  No position/velocity data available.")
#         else:
#             def fmt(x, spec, sign=False):
#                 if x is None:
#                     return "—"
#                 return format(x, ("+" if sign else "") + spec)

#             L.append(f"  {'':<20}{'Time [s]':>14}{'Height [m]':>16}")
#             L.append(f"  {'True':<20}{fmt(at and at[0], '.3f'):>14}{fmt(at and at[1], '.2f'):>16}")
#             L.append(f"  {'Estimated':<20}{fmt(ae and ae[0], '.3f'):>14}{fmt(ae and ae[1], '.2f'):>16}")
#             dt_ap = (ae[0] - at[0]) if (at and ae) else None
#             dh_ap = (ae[1] - at[1]) if (at and ae and at[1] is not None and ae[1] is not None) else None
#             L.append(f"  {'Error (est - true)':<20}{fmt(dt_ap, '.3f', True):>14}{fmt(dh_ap, '.2f', True):>16}")

#         # Terminal velocity (bonus context, short)
#         for kind, label in (("true", "True"), ("est", "Estimated")):
#             tv = d[f"term_{kind}"]
#             if tv is not None:
#                 L.append(f"  {label} terminal velocity reached at t = {tv[0]:.2f} s  (vz = {tv[1]:.2f} m/s)")

#         if d["split"] is not None:
#             L.append(f"  Ascent/descent split at t = {d['split']:.3f} s ({d['split_src']})")
#         else:
#             L.append("  Ascent/descent split unavailable (no apogee) — RMSE reported over full flight as 'ascent'.")

#         # ---- Error tables -------------------------------------------------------
#         sections = [("pos", "POSITION ERROR", "m"),
#                     ("vel", "VELOCITY ERROR", "m/s"),
#                     ("accel", "ACCELERATION ERROR", "m/s^2"),
#                     ("omega", "ANGULAR RATE ERROR", "deg/s"),
#                     ("euler", "EULER ANGLE ERROR", "deg")]
#         for key, name, unit in sections:
#             L.append("")
#             L.append(f"{name} [{unit}]  (est - true)")
#             L.append("-" * W)
#             e = d["err"][key]
#             if e is None:
#                 L.append("  Not available (missing estimate and/or truth data).")
#                 continue
#             t, v = e
#             if d["split"] is not None:
#                 asc, desc = t <= d["split"], t > d["split"]
#             else:
#                 asc, desc = np.ones_like(t, bool), np.zeros_like(t, bool)

#             L.append(f"  {'Axis':<12}{'RMSE ascent':>14}{'RMSE descent':>15}{'Max error':>14}{'at t [s]':>12}")
#             for i in range(3):
#                 col = v[:, i]
#                 r_a = np.sqrt(np.mean(col[asc] ** 2)) if asc.any() else None
#                 r_d = np.sqrt(np.mean(col[desc] ** 2)) if desc.any() else None
#                 k = int(np.argmax(np.abs(col)))
#                 names = self._EULER_NAMES if key == "euler" else self._AXIS_NAMES
#                 L.append(f"  {names[i]:<12}"
#                          f"{'—' if r_a is None else f'{r_a:.4f}':>14}"
#                          f"{'—' if r_d is None else f'{r_d:.4f}':>15}"
#                          f"{col[k]:>+14.4f}{t[k]:>12.3f}")

#         L.append("")
#         L.append("=" * W)
#         return "\n".join(L)



# import os
# from datetime import datetime

# import numpy as np
# import matplotlib.pyplot as plt


# class SimReport:

#     # ---- Tunable settings -------------------------------------------------------
#     OMEGA_IN_RADIANS = True       # omega is reported in rad/s (converted to deg/s for output)
#     TERM_VEL_ACCEL_THRESH = 0.5   # [m/s^2] |d(vz)/dt| below this counts as "steady" (~0.05 g)
#     TERM_VEL_HOLD_TIME = 1.0      # [s] must stay steady this long to count as terminal velocity
#     TERM_VEL_MIN_SPEED = 1.0      # [m/s] ignore "steady" periods slower than this (e.g. near apogee or on the ground)
#     PLOT_DPI = 150

#     _AXIS_NAMES = ("East (x)", "North (y)", "Up (z)")
#     _AXIS_COLORS = ("#1f77b4", "#2ca02c", "#d62728")
#     _TRUE_STYLE = dict(color="#222222", lw=1.8, ls="-")
#     _EST_STYLE = dict(color="#1f77b4", lw=1.5, ls="--")

#     def __init__(self):
#         ## World frame info (ENU)
#         self._pos_w_true = [] # (t, (x,y,z))
#         self._pos_w_est = [] # (t, (x,y,z))
#         self._vel_w_true = [] # (t, (x,y,z))
#         self._vel_w_est = [] # (t, (x,y,z))
#         self._accel_w_true = [] # (t, (x,y,z))
#         self._accel_w_est = [] # (t, (x,y,z))
#         self._omega_w_true = [] # (t, (x,y,z))
#         self._omega_w_est = [] # (t, (x,y,z))

#         ## Body frame info
#         # self._vel_b_true = [] # (t, (x,y,z))
#         # self._vel_b_est = [] # (t, (x,y,z))
#         # self._accel_b_true = [] # (t, (x,y,z))
#         # self._accel_b_est = [] # (t, (x,y,z))

#     def reportStateEstimate(self, t, pos_w_est=None, vel_w_est=None, accel_w_est=None, omega_w_est=None):
#         if pos_w_est is not None:
#             self._pos_w_est.append((t, pos_w_est))
#         if vel_w_est is not None:
#             self._vel_w_est.append((t, vel_w_est))
#         if accel_w_est is not None:
#             self._accel_w_est.append((t, accel_w_est))
#         if omega_w_est is not None:
#             self._omega_w_est.append((t, omega_w_est))

#     def reportStateTruth(self, t, pos_w_true=None, vel_w_true=None, accel_w_true=None, omega_w_true=None):
#         if pos_w_true is not None:
#             self._pos_w_true.append((t, pos_w_true))
#         if vel_w_true is not None:
#             self._vel_w_true.append((t, vel_w_true))
#         if accel_w_true is not None:
#             self._accel_w_true.append((t, accel_w_true))
#         if omega_w_true is not None:
#             self._omega_w_true.append((t, omega_w_true))

#     # =============================================================================
#     #  Public API
#     # =============================================================================

#     def plot(self, save_dir=None, show=True):
#         '''Plot relevant available data and save img to folder if specified. Plot images will be named
#         according to date and time (no risk of overwrite).'''
#         d = self._collect()
#         figs = {}

#         fig = self._plot_trajectory(d)
#         if fig is not None:
#             figs["trajectory"] = fig
#         fig = self._plot_errors(d)
#         if fig is not None:
#             figs["errors"] = fig

#         if not figs:
#             print("[SimReport] Nothing to plot: no data reported.")
#             return

#         if save_dir is not None:
#             stem = self._unique_stem(save_dir, [f"_{k}.png" for k in ("trajectory", "errors")])
#             for name, fig in figs.items():
#                 path = os.path.join(save_dir, f"{stem}_{name}.png")
#                 fig.savefig(path, dpi=self.PLOT_DPI, bbox_inches="tight")
#                 print(f"[SimReport] Saved plot: {path}")

#         if show:
#             plt.show()
#         for fig in figs.values():
#             plt.close(fig)

#     def generateReport(self, save_dir=None):
#         '''Log relevant available statistical data to console, and save to folder if specified. Log
#         files will be named according to date and time (no risk of overwrite).'''
#         d = self._collect()
#         text = self._build_report(d)
#         print(text)

#         if save_dir is not None:
#             stem = self._unique_stem(save_dir, ["_report.txt"])
#             path = os.path.join(save_dir, f"{stem}_report.txt")
#             with open(path, "w", encoding="utf-8") as f:
#                 f.write(text + "\n")
#             print(f"[SimReport] Saved report: {path}")
#         return text

#     # =============================================================================
#     #  Data handling
#     # =============================================================================

#     @staticmethod
#     def _to_arrays(series):
#         '''List of (t, (x,y,z)) -> (t[N], v[N,3]) sorted by time, or None if empty.'''
#         if not series:
#             return None
#         t = np.asarray([s[0] for s in series], dtype=float)
#         v = np.asarray([np.asarray(s[1], dtype=float).reshape(3) for s in series])
#         order = np.argsort(t, kind="stable")
#         return t[order], v[order]

#     def _collect(self):
#         omega_scale = np.degrees(1.0) if self.OMEGA_IN_RADIANS else 1.0

#         def omega(series):
#             a = self._to_arrays(series)
#             return None if a is None else (a[0], a[1] * omega_scale)

#         d = {
#             "pos": (self._to_arrays(self._pos_w_est), self._to_arrays(self._pos_w_true)),
#             "vel": (self._to_arrays(self._vel_w_est), self._to_arrays(self._vel_w_true)),
#             "accel": (self._to_arrays(self._accel_w_est), self._to_arrays(self._accel_w_true)),
#             "omega": (omega(self._omega_w_est), omega(self._omega_w_true)),
#         }
#         d["err"] = {k: self._error(*d[k]) for k in ("pos", "vel", "accel", "omega")}

#         # Apogee (true & estimated)
#         d["apo_true"] = self._apogee(d["pos"][1], d["vel"][1])
#         d["apo_est"] = self._apogee(d["pos"][0], d["vel"][0])

#         # Ascent/descent split: prefer true apogee, fall back to estimated
#         if d["apo_true"] is not None:
#             d["split"], d["split_src"] = d["apo_true"][0], "true apogee"
#         elif d["apo_est"] is not None:
#             d["split"], d["split_src"] = d["apo_est"][0], "estimated apogee"
#         else:
#             d["split"], d["split_src"] = None, None

#         # Terminal velocity (true & estimated)
#         d["term_true"] = self._terminal_velocity(d["vel"][1], d["apo_true"])
#         d["term_est"] = self._terminal_velocity(d["vel"][0], d["apo_est"])
#         return d

#     @staticmethod
#     def _error(est, true):
#         '''est - true, evaluated at estimate timestamps (truth linearly interpolated).'''
#         if est is None or true is None:
#             return None
#         te, ve = est
#         tt, vt = true
#         mask = (te >= tt[0]) & (te <= tt[-1])
#         if not mask.any():
#             return None
#         te, ve = te[mask], ve[mask]
#         vt_i = np.column_stack([np.interp(te, tt, vt[:, i]) for i in range(3)])
#         return te, ve - vt_i

#     @staticmethod
#     def _apogee(pos, vel):
#         '''Returns (t_apogee, height or None). Uses max altitude if position is available,
#         otherwise the first + to - zero crossing of vertical velocity.'''
#         if pos is not None:
#             t, p = pos
#             i = int(np.argmax(p[:, 2]))
#             return t[i], p[i, 2]
#         if vel is not None:
#             t, v = vel
#             vz = v[:, 2]
#             idx = np.where((vz[:-1] > 0) & (vz[1:] <= 0))[0]
#             if idx.size:
#                 i = idx[0]
#                 frac = vz[i] / (vz[i] - vz[i + 1]) if vz[i] != vz[i + 1] else 0.0
#                 return t[i] + frac * (t[i + 1] - t[i]), None
#         return None

#     def _terminal_velocity(self, vel, apogee):
#         '''First time after apogee where vertical velocity stays steady (|dvz/dt| small)
#         for TERM_VEL_HOLD_TIME while descending. Returns (t, vz) or None.'''
#         if vel is None or apogee is None:
#             return None
#         t, v = vel
#         m = t >= apogee[0]
#         t, vz = t[m], v[m, 2]
#         if t.size < 5:
#             return None

#         # Smooth vz over ~0.25 s before differentiating (helps with noisy estimates)
#         dt = np.median(np.diff(t))
#         if dt <= 0:
#             return None
#         w = max(1, int(round(0.25 / dt)))
#         if w > 1:
#             kernel = np.ones(w) / w
#             vz_s = np.convolve(np.pad(vz, (w // 2, w - 1 - w // 2), mode="edge"), kernel, mode="valid")
#         else:
#             vz_s = vz
#         az = np.gradient(vz_s, t)

#         steady = (np.abs(az) < self.TERM_VEL_ACCEL_THRESH) & (vz_s < -self.TERM_VEL_MIN_SPEED)
#         hold = max(1, int(round(self.TERM_VEL_HOLD_TIME / dt)))
#         run = 0
#         for i, ok in enumerate(steady):
#             run = run + 1 if ok else 0
#             if run >= hold:
#                 j = i - hold + 1
#                 return t[j], vz_s[j]
#         return None

#     @staticmethod
#     def _interp_at(series, t_query, axis=2):
#         if series is None:
#             return None
#         t, v = series
#         if t_query < t[0] or t_query > t[-1]:
#             return None
#         return float(np.interp(t_query, t, v[:, axis]))

#     @staticmethod
#     def _unique_stem(save_dir, suffixes):
#         '''YYYY-MM-DD_HH-MM, with (1), (2)... appended if any file with that stem already exists.'''
#         os.makedirs(save_dir, exist_ok=True)
#         base = datetime.now().strftime("%Y-%m-%d_%H-%M")
#         n = 0
#         while True:
#             stem = base if n == 0 else f"{base}({n})"
#             if not any(os.path.exists(os.path.join(save_dir, stem + s)) for s in suffixes):
#                 return stem
#             n += 1

#     # =============================================================================
#     #  Plotting
#     # =============================================================================

#     @staticmethod
#     def _style_axes(ax):
#         ax.grid(True, which="major", alpha=0.35)
#         ax.grid(True, which="minor", alpha=0.12, ls=":")
#         ax.minorticks_on()
#         ax.spines["top"].set_visible(False)
#         ax.spines["right"].set_visible(False)
#         ax.tick_params(labelsize=9)

#     @staticmethod
#     def _no_data(ax, title):
#         ax.set_title(title, fontsize=11, fontweight="bold")
#         ax.text(0.5, 0.5, "No data available", ha="center", va="center",
#                 transform=ax.transAxes, color="0.5", fontsize=11, style="italic")
#         ax.set_xticks([])
#         ax.set_yticks([])
#         for s in ax.spines.values():
#             s.set_color("0.85")

#     @staticmethod
#     def _set_window_title(fig, title):
#         try:
#             fig.canvas.manager.set_window_title(title)
#         except AttributeError:
#             pass  # non-interactive backend

#     def _annotate_point(self, ax, x, y, text, color, offset):
#         ax.plot(x, y, marker="o", ms=7, color=color, mec="white", mew=1.2, zorder=5, ls="none")
#         ax.annotate(text, xy=(x, y), xytext=offset, textcoords="offset points", fontsize=8.5,
#                     color=color, ha="left" if offset[0] >= 0 else "right", va="center",
#                     bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=color, lw=0.8, alpha=0.9),
#                     arrowprops=dict(arrowstyle="-", color=color, lw=0.8), zorder=6)

#     def _plot_trajectory(self, d):
#         (pe, pt), (ve, vt) = d["pos"], d["vel"]
#         if all(x is None for x in (pe, pt, ve, vt)):
#             return None

#         fig, axes = plt.subplots(2, 3, figsize=(17, 9), sharex=True)
#         title = "Trajectory: Estimated vs. True (World Frame, ENU)"
#         fig.suptitle(title, fontsize=15, fontweight="bold")
#         self._set_window_title(fig, title)

#         # Column order: Altitude first (most relevant), then East, North
#         cols = [(2, "Altitude (z)"), (0, "East (x)"), (1, "North (y)")]
#         rows = [("Position", "m", pe, pt), ("Velocity", "m/s", ve, vt)]

#         for r, (qty, unit, est, true) in enumerate(rows):
#             for c, (ax_i, name) in enumerate(cols):
#                 ax = axes[r, c]
#                 sub_title = f"{name} {qty}"
#                 if est is None and true is None:
#                     self._no_data(ax, sub_title)
#                     continue
#                 if true is not None:
#                     ax.plot(true[0], true[1][:, ax_i], label="True", **self._TRUE_STYLE)
#                 if est is not None:
#                     ax.plot(est[0], est[1][:, ax_i], label="Estimated", **self._EST_STYLE)

#                 if ax_i == 2:
#                     self._decorate_z(ax, d, is_pos=(r == 0))

#                 ax.set_title(sub_title, fontsize=11, fontweight="bold")
#                 ax.set_ylabel(f"{qty} [{unit}]")
#                 if r == 1:
#                     ax.set_xlabel("Time [s]")
#                 self._style_axes(ax)
#                 ax.legend(fontsize=8, loc="best", framealpha=0.9)

#         fig.tight_layout(rect=(0, 0, 1, 0.96))
#         return fig

#     def _decorate_z(self, ax, d, is_pos):
#         '''Apogee points + terminal velocity lines on the z plots.'''
#         for kind, color, offset in (("true", self._TRUE_STYLE["color"], (-18, -36)),
#                                     ("est", self._EST_STYLE["color"], (18, -36))):
#             label = "True" if kind == "true" else "Est."
#             apo = d[f"apo_{kind}"]
#             if apo is not None:
#                 t_ap = apo[0]
#                 if is_pos and apo[1] is not None:
#                     self._annotate_point(ax, t_ap, apo[1],
#                                          f"{label} apogee\nt = {t_ap:.2f} s\nh = {apo[1]:.1f} m",
#                                          color, offset)
#                 elif not is_pos:
#                     series = d["vel"][0 if kind == "est" else 1]
#                     vz = self._interp_at(series, t_ap)
#                     if vz is not None:
#                         self._annotate_point(ax, t_ap, vz,
#                                              f"{label} apogee\nt = {t_ap:.2f} s\nvz = {vz:.2f} m/s",
#                                              color, offset)
#             term = d[f"term_{kind}"]
#             if term is not None:
#                 ax.axvline(term[0], color=color, ls=":", lw=1.4,
#                            label=f"{label} terminal vel. (t = {term[0]:.2f} s, {term[1]:.1f} m/s)")

#     def _plot_errors(self, d):
#         errs = d["err"]
#         if all(e is None for e in errs.values()):
#             return None

#         fig, axes = plt.subplots(2, 2, figsize=(16, 9), sharex=True)
#         title = "Estimation Error (Estimated − True, World Frame, ENU)"
#         fig.suptitle(title, fontsize=15, fontweight="bold")
#         self._set_window_title(fig, title)

#         panels = [("pos", "Position Error", "m"),
#                   ("vel", "Velocity Error", "m/s"),
#                   ("accel", "Acceleration Error", "m/s²"),
#                   ("omega", "Angular Rate Error", "deg/s")]

#         for ax, (key, sub_title, unit) in zip(axes.flat, panels):
#             e = errs[key]
#             if e is None:
#                 self._no_data(ax, sub_title)
#                 continue
#             t, v = e
#             for i in range(3):
#                 ax.plot(t, v[:, i], color=self._AXIS_COLORS[i], lw=1.2, label=self._AXIS_NAMES[i])
#             ax.axhline(0, color="0.3", lw=0.8)
#             if d["split"] is not None:
#                 ax.axvline(d["split"], color="0.45", ls="--", lw=1.0,
#                            label=f"Apogee (t = {d['split']:.2f} s)")
#             ax.set_title(sub_title, fontsize=11, fontweight="bold")
#             ax.set_ylabel(f"Error [{unit}]")
#             self._style_axes(ax)
#             ax.legend(fontsize=8, loc="best", framealpha=0.9)

#         for ax in axes[1]:
#             ax.set_xlabel("Time [s]")
#             ax.tick_params(labelbottom=True)
#         fig.tight_layout(rect=(0, 0, 1, 0.96))
#         return fig

#     # =============================================================================
#     #  Report
#     # =============================================================================

#     def _build_report(self, d):
#         W = 84
#         L = []
#         L.append("=" * W)
#         L.append(f" SIMULATION REPORT{datetime.now().strftime('%Y-%m-%d %H:%M:%S'):>{W - 18}}")
#         L.append("=" * W)

#         # ---- Apogee -------------------------------------------------------------
#         L.append("")
#         L.append("APOGEE")
#         L.append("-" * W)
#         at, ae = d["apo_true"], d["apo_est"]
#         if at is None and ae is None:
#             L.append("  No position/velocity data available.")
#         else:
#             def fmt(x, spec, sign=False):
#                 if x is None:
#                     return "—"
#                 return format(x, ("+" if sign else "") + spec)

#             L.append(f"  {'':<20}{'Time [s]':>14}{'Height [m]':>16}")
#             L.append(f"  {'True':<20}{fmt(at and at[0], '.3f'):>14}{fmt(at and at[1], '.2f'):>16}")
#             L.append(f"  {'Estimated':<20}{fmt(ae and ae[0], '.3f'):>14}{fmt(ae and ae[1], '.2f'):>16}")
#             dt_ap = (ae[0] - at[0]) if (at and ae) else None
#             dh_ap = (ae[1] - at[1]) if (at and ae and at[1] is not None and ae[1] is not None) else None
#             L.append(f"  {'Error (est - true)':<20}{fmt(dt_ap, '.3f', True):>14}{fmt(dh_ap, '.2f', True):>16}")

#         # Terminal velocity (bonus context, short)
#         for kind, label in (("true", "True"), ("est", "Estimated")):
#             tv = d[f"term_{kind}"]
#             if tv is not None:
#                 L.append(f"  {label} terminal velocity reached at t = {tv[0]:.2f} s  (vz = {tv[1]:.2f} m/s)")

#         if d["split"] is not None:
#             L.append(f"  Ascent/descent split at t = {d['split']:.3f} s ({d['split_src']})")
#         else:
#             L.append("  Ascent/descent split unavailable (no apogee) — RMSE reported over full flight as 'ascent'.")

#         # ---- Error tables -------------------------------------------------------
#         sections = [("pos", "POSITION ERROR", "m"),
#                     ("vel", "VELOCITY ERROR", "m/s"),
#                     ("accel", "ACCELERATION ERROR", "m/s^2"),
#                     ("omega", "ANGULAR RATE ERROR", "deg/s")]
#         for key, name, unit in sections:
#             L.append("")
#             L.append(f"{name} [{unit}]  (est - true)")
#             L.append("-" * W)
#             e = d["err"][key]
#             if e is None:
#                 L.append("  Not available (missing estimate and/or truth data).")
#                 continue
#             t, v = e
#             if d["split"] is not None:
#                 asc, desc = t <= d["split"], t > d["split"]
#             else:
#                 asc, desc = np.ones_like(t, bool), np.zeros_like(t, bool)

#             L.append(f"  {'Axis':<12}{'RMSE ascent':>14}{'RMSE descent':>15}{'Max error':>14}{'at t [s]':>12}")
#             for i in range(3):
#                 col = v[:, i]
#                 r_a = np.sqrt(np.mean(col[asc] ** 2)) if asc.any() else None
#                 r_d = np.sqrt(np.mean(col[desc] ** 2)) if desc.any() else None
#                 k = int(np.argmax(np.abs(col)))
#                 L.append(f"  {self._AXIS_NAMES[i]:<12}"
#                          f"{'—' if r_a is None else f'{r_a:.4f}':>14}"
#                          f"{'—' if r_d is None else f'{r_d:.4f}':>15}"
#                          f"{col[k]:>+14.4f}{t[k]:>12.3f}")

#         L.append("")
#         L.append("=" * W)
#         return "\n".join(L)
