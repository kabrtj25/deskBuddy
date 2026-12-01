#!/usr/bin/env python3
"""
deskBuddy v3 – rychlý pomocník pro organizaci práce
  • To-do list (priority, filtry, úpravy, progress)
  • Rychlé poznámky (více poznámek, autosave)
  • Pomodoro (25/5, dlouhá pauza, nastavení, statistiky, zvuk)
Tmavý design. Žádné externí knihovny – jen standardní tkinter.

Spuštění:  python deskbuddy_v3.py
Data:      ~/.deskbuddy_v3.json
"""

import json
import math
import os
import sys
import time
import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont
from datetime import date
from pathlib import Path

# ostřejší vykreslení na Windows s vysokým DPI
if sys.platform.startswith("win"):
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

DATA_FILE = Path.home() / ".deskbuddy_v3.json"

# ---------- Paleta ----------
BG = "#0f1115"
CARD = "#181b21"
CARD2 = "#20242c"
BORDER = "#2a2f39"
FG = "#e8eaee"
MUTED = "#8b919d"
ACCENT = "#7c5cff"
ACCENT_H = "#6a4af0"
WORK = "#ff6b6b"
SHORT = "#4ecb8d"
SHORT_H = "#3db57a"
LONG = "#4aa8ff"
DANGER = "#ff5c6c"

PRIO_COLORS = {"Nízká": "#5b7083", "Střední": "#f5b94a", "Vysoká": "#ff5c6c"}
PRIO_ORDER = {"Vysoká": 0, "Střední": 1, "Nízká": 2}
PRIO_CYCLE = ["Nízká", "Střední", "Vysoká"]

if sys.platform.startswith("win"):
    FAMILY = "Segoe UI"
elif sys.platform == "darwin":
    FAMILY = "Helvetica Neue"
else:
    FAMILY = "DejaVu Sans"

DEFAULTS = {
    "todos": [],
    "notes": [],
    "stats": {"total": 0, "date": "", "today": 0},
    "settings": {
        "work": 25, "short": 5, "long": 15, "long_every": 4,
        "sound": True, "auto_next": True, "topmost": False,
    },
}


def uid():
    return time.time_ns()


def F(size=11, weight="normal", **kw):
    return (FAMILY, size, weight) if not kw else tkfont.Font(family=FAMILY, size=size, weight=weight, **kw)


# =====================================================================
#   Vlastní widgety
# =====================================================================
class RButton(tk.Canvas):
    """Zaoblené tlačítko s hover efektem."""

    def __init__(self, parent, text, command, color=ACCENT, hover=None, fg="white",
                 width=100, height=36, radius=10, font=None):
        super().__init__(
            parent, width=width, height=height, bg=parent.cget("bg"),
            highlightthickness=0, bd=0, cursor="hand2",
        )
        self.w, self.h, self.r = width, height, min(radius, height // 2)
        self.command = command
        self.color = color
        self.hover = hover or color
        self.fg = fg
        self.font = font or F(10, "bold")
        self.text = text
        self._draw(self.color)
        self.bind("<Enter>", lambda e: self._draw(self.hover))
        self.bind("<Leave>", lambda e: self._draw(self.color))
        self.bind("<ButtonRelease-1>", self._click)

    def _draw(self, fill):
        self.delete("all")
        x1, y1, x2, y2, r = 1, 1, self.w - 1, self.h - 1, self.r
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        self.create_polygon(pts, smooth=True, fill=fill, outline=fill)
        self.create_text(self.w / 2, self.h / 2, text=self.text, fill=self.fg, font=self.font)

    def _click(self, e):
        if 0 <= e.x <= self.w and 0 <= e.y <= self.h and self.command:
            self.command()

    def set_text(self, text):
        self.text = text
        self._draw(self.color)


class Segmented(tk.Frame):
    """Segmentový přepínač (záložky / filtry)."""

    def __init__(self, parent, values, command, bg=CARD, sel=ACCENT, font=None, pad=8):
        super().__init__(parent, bg=bg)
        self.cmd, self.base_bg, self.sel = command, bg, sel
        self.value = values[0]
        self.labels = {}
        for i, v in enumerate(values):
            self.columnconfigure(i, weight=1, uniform="seg")
            lb = tk.Label(self, text=v, bg=bg, fg=MUTED, font=font or F(11, "bold"),
                          pady=pad, cursor="hand2")
            lb.grid(row=0, column=i, sticky="nsew", padx=2, pady=2)
            lb.bind("<Button-1>", lambda e, v=v: self.select(v))
            lb.bind("<Enter>", lambda e, v=v: self._hover(v, True))
            lb.bind("<Leave>", lambda e, v=v: self._hover(v, False))
            self.labels[v] = lb
        self.set(values[0])

    def _hover(self, v, inside):
        if v != self.value:
            self.labels[v].config(bg=CARD2 if inside else self.base_bg)

    def set(self, v):
        self.value = v
        for k, lb in self.labels.items():
            if k == v:
                lb.config(bg=self.sel, fg="white")
            else:
                lb.config(bg=self.base_bg, fg=MUTED)

    def select(self, v):
        self.set(v)
        self.cmd(v)

    def get(self):
        return self.value


class Toggle(tk.Canvas):
    """Přepínač (switch)."""

    def __init__(self, parent, value=False, command=None):
        super().__init__(parent, width=42, height=24, bg=parent.cget("bg"),
                         highlightthickness=0, cursor="hand2")
        self.value, self.command = bool(value), command
        self._draw()
        self.bind("<Button-1>", self._toggle)

    def _draw(self):
        self.delete("all")
        col = ACCENT if self.value else BORDER
        self.create_oval(1, 1, 23, 23, fill=col, outline=col)
        self.create_oval(19, 1, 41, 23, fill=col, outline=col)
        self.create_rectangle(12, 1, 30, 23, fill=col, outline=col)
        x = 31 if self.value else 11
        self.create_oval(x - 9, 3, x + 9, 21, fill="white", outline="white")

    def _toggle(self, _e=None):
        self.value = not self.value
        self._draw()
        if self.command:
            self.command(self.value)

    def get(self):
        return self.value


class CheckBox(tk.Canvas):
    def __init__(self, parent, checked, command):
        super().__init__(parent, width=24, height=24, bg=parent.cget("bg"),
                         highlightthickness=0, cursor="hand2")
        self.checked, self.command = checked, command
        if checked:
            self.create_oval(2, 2, 22, 22, fill=SHORT, outline=SHORT)
            self.create_text(12, 12, text="✓", fill="#0b1a12", font=F(11, "bold"))
        else:
            self.create_oval(2, 2, 22, 22, outline=MUTED, width=2)
        self.bind("<Button-1>", lambda e: self.command())


class PEntry(tk.Entry):
    """Textové pole s placeholderem."""

    def __init__(self, parent, placeholder="", bg=CARD2, font=None, **kw):
        super().__init__(
            parent, bg=bg, fg=FG, insertbackground=FG, relief="flat", bd=0,
            highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT,
            font=font or F(12), selectbackground=ACCENT, selectforeground="white", **kw,
        )
        self.ph, self.showing = placeholder, False
        self.bind("<FocusIn>", self._in)
        self.bind("<FocusOut>", self._out)
        self._out()

    def _in(self, _=None):
        if self.showing:
            self.delete(0, "end")
            self.config(fg=FG)
            self.showing = False

    def _out(self, _=None):
        if not super().get() and self.ph:
            self.insert(0, self.ph)
            self.config(fg=MUTED)
            self.showing = True

    def value(self):
        return "" if self.showing else super().get().strip()

    def set(self, text):
        self._in()
        self.delete(0, "end")
        self.insert(0, text)
        self.config(fg=FG)

    def clear(self):
        self._in()
        self.delete(0, "end")
        if self.focus_get() is not self:
            self._out()


class Scrollable(tk.Frame):
    """Posuvný kontejner s kolečkem myši."""

    def __init__(self, parent, bg=CARD):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview,
                           style="Dark.Vertical.TScrollbar")
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.win, width=e.width))
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)
        self.inner.bind("<Enter>", self._bind_wheel)

    def _bind_wheel(self, _e=None):
        self.canvas.bind_all("<MouseWheel>", self._wheel)
        self.canvas.bind_all("<Button-4>", self._wheel)
        self.canvas.bind_all("<Button-5>", self._wheel)

    def _unbind_wheel(self, _e=None):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _wheel(self, e):
        if self.inner.winfo_height() <= self.canvas.winfo_height():
            return
        if e.num == 4:
            d = -1
        elif e.num == 5:
            d = 1
        else:
            d = -1 if e.delta > 0 else 1
        self.canvas.yview_scroll(d * 2, "units")

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()


class ProgressBar(tk.Canvas):
    def __init__(self, parent, color=SHORT, height=6):
        super().__init__(parent, height=height, bg=parent.cget("bg"), highlightthickness=0)
        self.color, self.frac = color, 0
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, frac):
        self.frac = frac
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width(), int(self["height"])
        self.create_rectangle(0, 0, w, h, fill=CARD2, outline=CARD2)
        if self.frac > 0:
            self.create_rectangle(0, 0, w * self.frac, h, fill=self.color, outline=self.color)


# =====================================================================
#   Aplikace
# =====================================================================
class DeskBuddy(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("deskBuddy")
        self.configure(bg=BG)
        self.geometry("460x700")
        self.minsize(420, 620)

        self.setup_style()
        self.data = self.load_data()
        self.s = self.data["settings"]
        self.roll_stats_date()
        self.f_done = F(12, overstrike=True)

        self.build_header()
        self.build_views()
        self.show_view("Úkoly")

        self.attributes("-topmost", self.s["topmost"])
        self.bind("<Control-Key-1>", lambda e: self.show_view("Úkoly"))
        self.bind("<Control-Key-2>", lambda e: self.show_view("Poznámky"))
        self.bind("<Control-Key-3>", lambda e: self.show_view("Pomodoro"))
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---------- Styl (ttk) ----------
    def setup_style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(
            "Dark.Vertical.TScrollbar", background=BORDER, troughcolor=CARD,
            bordercolor=CARD, lightcolor=BORDER, darkcolor=BORDER,
            arrowcolor=CARD, gripcount=0, relief="flat",
        )
        st.map("Dark.Vertical.TScrollbar", background=[("active", MUTED)])
        st.configure(
            "Dark.TCombobox", fieldbackground=CARD2, background=CARD2, foreground=FG,
            arrowcolor=MUTED, bordercolor=BORDER, lightcolor=CARD2, darkcolor=CARD2,
            selectbackground=CARD2, selectforeground=FG, padding=6,
        )
        st.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", CARD2)],
            foreground=[("readonly", FG)],
            selectbackground=[("readonly", CARD2)],
            selectforeground=[("readonly", FG)],
        )
        self.option_add("*TCombobox*Listbox.background", CARD2)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", "white")
        self.option_add("*TCombobox*Listbox.font", F(11))

    # ---------- Data ----------
    def load_data(self):
        data = json.loads(json.dumps(DEFAULTS))
        try:
            loaded = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            for k, v in loaded.items():
                if isinstance(v, dict) and isinstance(data.get(k), dict):
                    data[k].update(v)
                else:
                    data[k] = v
        except Exception:
            pass
        if not data["notes"]:
            data["notes"].append({"id": uid(), "text": ""})
        return data

    def save_data(self):
        try:
            DATA_FILE.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            print("Uložení selhalo:", e)

    def roll_stats_date(self):
        today = date.today().isoformat()
        if self.data["stats"]["date"] != today:
            self.data["stats"]["date"] = today
            self.data["stats"]["today"] = 0

    def on_close(self):
        if getattr(self, "note_idx", None) is not None:
            self.flush_note()
        self.save_data()
        self.destroy()

    # ---------- Header + navigace ----------
    def build_header(self):
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=18, pady=(16, 6))

        tk.Label(head, text="desk", bg=BG, fg=FG, font=F(20, "bold")).pack(side="left")
        tk.Label(head, text="Buddy", bg=BG, fg=ACCENT, font=F(20, "bold")).pack(side="left")

        right = tk.Frame(head, bg=BG)
        right.pack(side="right")
        tk.Label(right, text="Vždy nahoře", bg=BG, fg=MUTED, font=F(10)).pack(side="left", padx=(0, 8))
        self.pin = Toggle(right, self.s["topmost"], self.toggle_pin)
        self.pin.pack(side="left")

        self.nav = Segmented(self, ["Úkoly", "Poznámky", "Pomodoro"], self.show_view,
                             bg=CARD, pad=9)
        self.nav.pack(fill="x", padx=18, pady=(6, 10))

    def toggle_pin(self, value):
        self.s["topmost"] = value
        self.attributes("-topmost", value)
        self.save_data()

    def build_views(self):
        self.container = tk.Frame(self, bg=BG)
        self.container.pack(fill="both", expand=True, padx=18, pady=(0, 16))
        self.views = {
            "Úkoly": self.build_todo(),
            "Poznámky": self.build_notes(),
            "Pomodoro": self.build_pomodoro(),
        }

    def show_view(self, name):
        for v in self.views.values():
            v.pack_forget()
        self.views[name].pack(fill="both", expand=True)
        self.nav.set(name)

    # ================== TO-DO ==================
    def build_todo(self):
        f = tk.Frame(self.container, bg=CARD)

        row = tk.Frame(f, bg=CARD)
        row.pack(fill="x", padx=14, pady=(14, 8))

        self.todo_prio = "Střední"
        self.prio_btn = RButton(row, "Střední", self.cycle_prio, color=CARD2, hover=BORDER,
                                fg=PRIO_COLORS["Střední"], width=84, height=38)
        self.prio_btn.pack(side="right", padx=(8, 0))
        RButton(row, "+", self.add_todo, color=ACCENT, hover=ACCENT_H, width=38, height=38,
                font=F(18, "bold")).pack(side="right", padx=(8, 0))

        self.todo_entry = PEntry(row, "Nový úkol… (Enter)")
        self.todo_entry.pack(side="left", fill="x", expand=True, ipady=9)
        self.todo_entry.bind("<Return>", lambda e: self.add_todo())

        prog = tk.Frame(f, bg=CARD)
        prog.pack(fill="x", padx=16, pady=(4, 4))
        self.todo_count = tk.Label(prog, text="", bg=CARD, fg=MUTED, font=F(10))
        self.todo_count.pack(side="left")
        self.todo_bar = ProgressBar(f)
        self.todo_bar.pack(fill="x", padx=16, pady=(0, 10))

        self.filter_seg = Segmented(f, ["Vše", "Aktivní", "Hotové"],
                                    lambda v: self.render_todos(), bg=CARD2, sel=BORDER,
                                    font=F(10), pad=5)
        self.filter_seg.pack(fill="x", padx=16, pady=(0, 8))

        self.todo_scroll = Scrollable(f, bg=CARD)
        self.todo_scroll.pack(fill="both", expand=True, padx=8, pady=(0, 4))

        clear = tk.Label(f, text="Smazat hotové", bg=CARD, fg=MUTED, font=F(10), cursor="hand2")
        clear.pack(pady=(2, 12))
        clear.bind("<Button-1>", lambda e: self.clear_done())
        clear.bind("<Enter>", lambda e: clear.config(fg=FG))
        clear.bind("<Leave>", lambda e: clear.config(fg=MUTED))

        self.render_todos()
        return f

    def cycle_prio(self):
        i = (PRIO_CYCLE.index(self.todo_prio) + 1) % 3
        self.todo_prio = PRIO_CYCLE[i]
        self.prio_btn.fg = PRIO_COLORS[self.todo_prio]
        self.prio_btn.set_text(self.todo_prio)

    def render_todos(self):
        sc = self.todo_scroll
        sc.clear()

        todos = self.data["todos"]
        done = sum(t["done"] for t in todos)
        total = len(todos)
        self.todo_count.config(text=f"{done} / {total} hotovo")
        self.todo_bar.set(done / total if total else 0)

        mode = self.filter_seg.get()
        shown = [t for t in todos if mode == "Vše"
                 or (mode == "Aktivní" and not t["done"])
                 or (mode == "Hotové" and t["done"])]
        shown.sort(key=lambda t: (t["done"], PRIO_ORDER.get(t["prio"], 1)))

        if not shown:
            tk.Label(sc.inner, text="Zatím nic tady 🎉", bg=CARD, fg=MUTED,
                     font=F(11)).pack(pady=30)
            return
        for t in shown:
            self.todo_row(sc.inner, t)

    def hover_label(self, parent, text, hover_bg, command, hover_fg=FG):
        lb = tk.Label(parent, text=text, bg=CARD2, fg=MUTED, font=F(12), width=3,
                      cursor="hand2")
        lb.bind("<Button-1>", lambda e: command())
        lb.bind("<Enter>", lambda e: lb.config(bg=hover_bg, fg=hover_fg))
        lb.bind("<Leave>", lambda e: lb.config(bg=CARD2, fg=MUTED))
        return lb

    def todo_row(self, parent, t):
        row = tk.Frame(parent, bg=CARD2)
        row.pack(fill="x", pady=3, padx=4)

        tk.Frame(row, width=4, bg=PRIO_COLORS.get(t["prio"], MUTED)).pack(
            side="left", fill="y", padx=(0, 8))
        CheckBox(row, t["done"], lambda tid=t["id"], v=not t["done"]: self.toggle_todo(tid, v)
                 ).pack(side="left", pady=10)

        self.hover_label(row, "✕", DANGER, lambda tid=t["id"]: self.delete_todo(tid),
                         hover_fg="white").pack(side="right", padx=(0, 6))
        self.hover_label(row, "✎", BORDER, lambda tid=t["id"]: self.edit_todo(tid)
                         ).pack(side="right")

        tk.Label(
            row, text=t["text"], bg=CARD2, fg=MUTED if t["done"] else FG,
            font=self.f_done if t["done"] else F(12), anchor="w", justify="left",
            wraplength=240,
        ).pack(side="left", fill="x", expand=True, padx=8, pady=8)

    def find_todo(self, tid):
        return next((t for t in self.data["todos"] if t["id"] == tid), None)

    def add_todo(self):
        text = self.todo_entry.value()
        if not text:
            return
        self.data["todos"].append(
            {"id": uid(), "text": text, "done": False, "prio": self.todo_prio})
        self.todo_entry.clear()
        self.save_data()
        self.render_todos()

    def toggle_todo(self, tid, value):
        t = self.find_todo(tid)
        if t:
            t["done"] = value
            self.save_data()
            self.render_todos()

    def delete_todo(self, tid):
        self.data["todos"] = [t for t in self.data["todos"] if t["id"] != tid]
        self.save_data()
        self.render_todos()

    def edit_todo(self, tid):
        t = self.find_todo(tid)
        if not t:
            return
        new = self.ask_text("Upravit úkol", t["text"])
        if new:
            t["text"] = new
            self.save_data()
            self.render_todos()

    def clear_done(self):
        self.data["todos"] = [t for t in self.data["todos"] if not t["done"]]
        self.save_data()
        self.render_todos()

    def ask_text(self, title, initial=""):
        win = tk.Toplevel(self, bg=BG)
        win.title(title)
        win.transient(self)
        win.resizable(False, False)
        win.geometry(f"380x150+{self.winfo_x() + 40}+{self.winfo_y() + 160}")

        tk.Label(win, text=title, bg=BG, fg=FG, font=F(13, "bold")).pack(
            anchor="w", padx=20, pady=(18, 8))
        e = PEntry(win)
        e.set(initial)
        e.pack(fill="x", padx=20, ipady=8)

        result = [None]

        def ok(_e=None):
            result[0] = e.value()
            win.destroy()

        e.bind("<Return>", ok)
        win.bind("<Escape>", lambda ev: win.destroy())
        btns = tk.Frame(win, bg=BG)
        btns.pack(fill="x", padx=20, pady=16)
        RButton(btns, "Uložit", ok, ACCENT, ACCENT_H, width=90, height=34).pack(side="right")
        RButton(btns, "Zrušit", win.destroy, CARD2, BORDER, width=90, height=34
                ).pack(side="right", padx=8)

        win.after(60, win.grab_set)
        e.focus_set()
        e.select_range(0, "end")
        self.wait_window(win)
        return result[0]

    # ================== POZNÁMKY ==================
    def build_notes(self):
        f = tk.Frame(self.container, bg=CARD)

        bar = tk.Frame(f, bg=CARD)
        bar.pack(fill="x", padx=14, pady=(14, 8))

        RButton(bar, "🗑", self.delete_note, CARD2, DANGER, width=40, height=36,
                font=F(11)).pack(side="right", padx=(8, 0))
        RButton(bar, "+ Nová", self.new_note, ACCENT, ACCENT_H, width=72, height=36
                ).pack(side="right", padx=(8, 0))

        self.note_combo = ttk.Combobox(bar, state="readonly", style="Dark.TCombobox",
                                       font=F(11))
        self.note_combo.pack(side="left", fill="x", expand=True, ipady=4)
        self.note_combo.bind("<<ComboboxSelected>>", self.select_note)

        wrap = tk.Frame(f, bg=CARD2)
        wrap.pack(fill="both", expand=True, padx=14, pady=(0, 6))
        self.note_text = tk.Text(
            wrap, bg=CARD2, fg=FG, insertbackground=FG, relief="flat", bd=0,
            wrap="word", padx=12, pady=12, undo=True, font=F(12), highlightthickness=0,
            selectbackground=ACCENT, selectforeground="white", spacing3=3,
        )
        self.note_text.pack(fill="both", expand=True)
        self.note_text.bind("<KeyRelease>", self.on_note_key)

        self.note_status = tk.Label(f, text="", bg=CARD, fg=MUTED, font=F(9))
        self.note_status.pack(anchor="e", padx=18, pady=(0, 10))

        self.note_idx = 0
        self._note_job = None
        self.load_note(0)
        return f

    @staticmethod
    def note_title(n):
        txt = n["text"].strip()
        first = txt.split("\n")[0] if txt else "Prázdná poznámka"
        return first[:30] + ("…" if len(first) > 30 else "")

    def note_labels(self):
        return [f"{i + 1}. {self.note_title(n)}" for i, n in enumerate(self.data["notes"])]

    def refresh_note_combo(self):
        labels = self.note_labels()
        self.note_combo["values"] = labels
        self.note_combo.current(self.note_idx)

    def load_note(self, idx):
        self.note_idx = idx
        self.note_text.delete("1.0", "end")
        self.note_text.insert("1.0", self.data["notes"][idx]["text"])
        self.note_text.edit_reset()
        self.refresh_note_combo()
        self.update_note_status()

    def select_note(self, _e=None):
        self.flush_note()
        idx = self.note_combo.current()
        self.load_note(idx)

    def new_note(self):
        self.flush_note()
        self.data["notes"].append({"id": uid(), "text": ""})
        self.load_note(len(self.data["notes"]) - 1)
        self.note_text.focus_set()
        self.save_data()

    def delete_note(self):
        notes = self.data["notes"]
        if len(notes) == 1:
            notes[0]["text"] = ""
        else:
            del notes[self.note_idx]
        self.load_note(min(self.note_idx, len(notes) - 1))
        self.save_data()

    def flush_note(self):
        self.data["notes"][self.note_idx]["text"] = self.note_text.get("1.0", "end-1c")

    def on_note_key(self, _e=None):
        self.flush_note()
        self.update_note_status()
        if self._note_job:
            self.after_cancel(self._note_job)
        self._note_job = self.after(700, self.autosave_note)

    def autosave_note(self):
        self.save_data()
        self.refresh_note_combo()
        self.update_note_status(saved=True)

    def update_note_status(self, saved=False):
        txt = self.data["notes"][self.note_idx]["text"]
        msg = f"{len(txt.split())} slov · {len(txt)} znaků"
        if saved:
            msg += "  ·  uloženo ✓"
        self.note_status.config(text=msg)

    # ================== POMODORO ==================
    def build_pomodoro(self):
        f = tk.Frame(self.container, bg=CARD)

        self.phase = "work"
        self.cycle = 0
        self.running = False
        self._job = None
        self.end_time = 0.0
        self.total = self.s["work"] * 60
        self.remaining = self.total

        self.phase_label = tk.Label(f, text="PRÁCE", bg=CARD, fg=WORK, font=F(14, "bold"))
        self.phase_label.pack(pady=(26, 4))

        self.canvas = tk.Canvas(f, width=260, height=260, bg=CARD, highlightthickness=0)
        self.canvas.pack(pady=4)
        self.canvas.create_oval(20, 20, 240, 240, outline=CARD2, width=14)
        self.arc = self.canvas.create_arc(
            20, 20, 240, 240, start=90, extent=359.9, style="arc", outline=WORK, width=14)
        self.time_text = self.canvas.create_text(
            130, 122, text=self.fmt(self.remaining), fill=FG, font=F(40, "bold"))
        self.dots_text = self.canvas.create_text(
            130, 172, text="", fill=MUTED, font=F(13))

        btns = tk.Frame(f, bg=CARD)
        btns.pack(pady=14)
        self.start_btn = RButton(btns, "▶  Start", self.toggle_timer, SHORT, SHORT_H,
                                 fg="#0b1a12", width=168, height=46, radius=23,
                                 font=F(12, "bold"))
        self.start_btn.pack(side="left", padx=5)
        for text, cmd in (("↺", self.reset_timer), ("⏭", self.skip_phase),
                          ("⚙", self.open_settings)):
            RButton(btns, text, cmd, CARD2, BORDER, width=46, height=46, radius=23,
                    font=F(14)).pack(side="left", padx=5)

        self.stats_label = tk.Label(f, text="", bg=CARD, fg=MUTED, font=F(11))
        self.stats_label.pack(pady=(10, 0))
        tk.Label(f, text="↺ reset   ⏭ přeskočit fázi   ⚙ nastavení",
                 bg=CARD, fg=BORDER, font=F(9)).pack(pady=(4, 0))

        self.draw_timer()
        self.update_stats()
        return f

    @staticmethod
    def fmt(sec):
        return f"{sec // 60:02d}:{sec % 60:02d}"

    def phase_info(self):
        return {
            "work": ("PRÁCE", WORK, self.s["work"]),
            "short": ("KRÁTKÁ PAUZA", SHORT, self.s["short"]),
            "long": ("DLOUHÁ PAUZA", LONG, self.s["long"]),
        }[self.phase]

    def draw_timer(self):
        name, color, _ = self.phase_info()
        frac = self.remaining / self.total if self.total else 0
        self.canvas.itemconfig(self.arc, extent=max(frac * 359.9, 0.1), outline=color)
        self.canvas.itemconfig(self.time_text, text=self.fmt(self.remaining))
        n = self.s["long_every"]
        dots = "  ".join("●" if i < self.cycle else "○" for i in range(n))
        self.canvas.itemconfig(self.dots_text, text=dots)
        self.phase_label.config(text=name, fg=color)
        self.title(f"{self.fmt(self.remaining)} · {name.title()}" if self.running else "deskBuddy")

    def update_stats(self):
        st = self.data["stats"]
        self.stats_label.config(text=f"Dnes: {st['today']} 🍅   ·   Celkem: {st['total']} 🍅")

    def toggle_timer(self):
        if self.running:
            self.running = False
            if self._job:
                self.after_cancel(self._job)
            self.start_btn.set_text("▶  Pokračovat")
            self.draw_timer()
        else:
            self.running = True
            self.end_time = time.monotonic() + self.remaining
            self.start_btn.set_text("⏸  Pauza")
            self.tick()

    def tick(self):
        if not self.running:
            return
        left = self.end_time - time.monotonic()
        self.remaining = max(0, math.ceil(left))
        self.draw_timer()
        if left <= 0:
            self.phase_finished()
        else:
            self._job = self.after(200, self.tick)

    def phase_finished(self):
        self.play_sound()
        if self.phase == "work":
            self.roll_stats_date()
            self.data["stats"]["total"] += 1
            self.data["stats"]["today"] += 1
            self.cycle += 1
            self.save_data()
            self.update_stats()
            if self.cycle >= self.s["long_every"]:
                self.set_phase("long")
                self.cycle = 0
            else:
                self.set_phase("short")
        else:
            self.set_phase("work")

        self.deiconify()
        self.lift()
        was_top = self.s["topmost"]
        self.attributes("-topmost", True)
        if not was_top:
            self.after(1500, lambda: self.attributes("-topmost", False))

        if self.s["auto_next"]:
            self.end_time = time.monotonic() + self.remaining
            self.tick()
        else:
            self.running = False
            self.start_btn.set_text("▶  Start")
            self.draw_timer()

    def set_phase(self, phase):
        self.phase = phase
        self.total = self.phase_info()[2] * 60
        self.remaining = self.total
        self.draw_timer()

    def skip_phase(self):
        self.set_phase("short" if self.phase == "work" else "work")
        if self.running:
            self.end_time = time.monotonic() + self.remaining

    def reset_timer(self):
        self.running = False
        if self._job:
            self.after_cancel(self._job)
        self.cycle = 0
        self.set_phase("work")
        self.start_btn.set_text("▶  Start")

    def play_sound(self):
        if not self.s["sound"]:
            return
        try:
            if sys.platform.startswith("win"):
                import winsound
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            elif sys.platform == "darwin":
                os.system("afplay /System/Library/Sounds/Glass.aiff &")
            else:
                self.bell()
        except Exception:
            self.bell()

    # ---------- Nastavení ----------
    def open_settings(self):
        win = tk.Toplevel(self, bg=BG)
        win.title("Nastavení")
        win.transient(self)
        win.resizable(False, False)
        win.geometry(f"350x440+{self.winfo_x() + 50}+{self.winfo_y() + 120}")

        tk.Label(win, text="Nastavení Pomodora", bg=BG, fg=FG, font=F(14, "bold")).pack(
            pady=(20, 12))

        entries = {}
        fields = [
            ("work", "Práce (min)"),
            ("short", "Krátká pauza (min)"),
            ("long", "Dlouhá pauza (min)"),
            ("long_every", "Dlouhá pauza po … pomodorech"),
        ]
        for key, label in fields:
            row = tk.Frame(win, bg=BG)
            row.pack(fill="x", padx=24, pady=5)
            tk.Label(row, text=label, bg=BG, fg=FG, font=F(11)).pack(side="left")
            e = PEntry(row, bg=CARD2, width=5, justify="center")
            e.set(str(self.s[key]))
            e.pack(side="right", ipady=4)
            entries[key] = e

        def toggle_row(text, value):
            row = tk.Frame(win, bg=BG)
            row.pack(fill="x", padx=24, pady=7)
            tk.Label(row, text=text, bg=BG, fg=FG, font=F(11)).pack(side="left")
            t = Toggle(row, value)
            t.pack(side="right")
            return t

        sound_t = toggle_row("Zvuk na konci fáze", self.s["sound"])
        auto_t = toggle_row("Automaticky spustit další fázi", self.s["auto_next"])

        err = tk.Label(win, text="", bg=BG, fg=DANGER, font=F(10))
        err.pack(pady=(8, 0))

        def save():
            try:
                vals = {k: int(e.value()) for k, e in entries.items()}
                if any(v < 1 or v > 180 for v in vals.values()):
                    raise ValueError
            except ValueError:
                err.config(text="Zadej celá čísla 1–180.")
                return
            self.s.update(vals)
            self.s["sound"] = sound_t.get()
            self.s["auto_next"] = auto_t.get()
            self.save_data()
            if not self.running:
                self.cycle = min(self.cycle, self.s["long_every"] - 1)
                self.set_phase(self.phase)
            else:
                self.draw_timer()
            win.destroy()

        RButton(win, "Uložit", save, ACCENT, ACCENT_H, width=300, height=40
                ).pack(pady=(10, 0))
        win.after(60, win.grab_set)


if __name__ == "__main__":
    DeskBuddy().mainloop()