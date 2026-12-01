#!/usr/bin/env python3
"""
deskBuddy – rychlý pomocník pro organizaci práce
Funkce: To-do list, rychlé poznámky, Pomodoro timer (25 min práce / 5 min pauza)
Tmavý design, žádné externí závislosti (jen tkinter).
Data se ukládají do ~/.deskbuddy.json
"""

import json
import tkinter as tk
from tkinter import ttk
from pathlib import Path

DATA_FILE = Path.home() / ".deskbuddy.json"

# ---------- Barvy (tmavý motiv) ----------
BG = "#14161a"
PANEL = "#1d2026"
PANEL_2 = "#262a32"
FG = "#e6e8ec"
MUTED = "#8a909c"
ACCENT = "#7c5cff"
WORK = "#ff6b6b"
BREAK = "#4ecb8d"
FONT = ("Segoe UI", 11)

WORK_MIN = 25
BREAK_MIN = 5


class DeskBuddy(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("deskBuddy")
        self.geometry("420x600")
        self.minsize(380, 520)
        self.configure(bg=BG)

        self.data = self.load_data()
        self.setup_style()
        self.build_ui()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---------- Data ----------
    def load_data(self):
        default = {"todos": [], "notes": "", "pomodoros": 0}
        try:
            loaded = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            default.update(loaded)
        except Exception:
            pass
        return default

    def save_data(self):
        self.data["notes"] = self.notes.get("1.0", "end-1c")
        try:
            DATA_FILE.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as e:
            print("Nepodařilo se uložit data:", e)

    def on_close(self):
        self.save_data()
        self.destroy()

    # ---------- Styl ----------
    def setup_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure(
            "TNotebook.Tab",
            background=PANEL, foreground=MUTED,
            padding=(18, 8), borderwidth=0, font=("Segoe UI", 10, "bold"),
        )
        s.map(
            "TNotebook.Tab",
            background=[("selected", PANEL_2)],
            foreground=[("selected", FG)],
        )
        s.configure("TFrame", background=BG)

    def button(self, parent, text, command, color=ACCENT, **kw):
        b = tk.Button(
            parent, text=text, command=command,
            bg=color, fg="white", activebackground=color, activeforeground="white",
            relief="flat", bd=0, padx=14, pady=7, cursor="hand2",
            font=("Segoe UI", 10, "bold"), **kw,
        )
        return b

    # ---------- UI ----------
    def build_ui(self):
        tk.Label(
            self, text="deskBuddy", bg=BG, fg=FG,
            font=("Segoe UI", 18, "bold"),
        ).pack(pady=(14, 6))

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.tab_todo = tk.Frame(nb, bg=PANEL_2)
        self.tab_notes = tk.Frame(nb, bg=PANEL_2)
        self.tab_pomo = tk.Frame(nb, bg=PANEL_2)
        nb.add(self.tab_todo, text="✔ Úkoly")
        nb.add(self.tab_notes, text="✎ Poznámky")
        nb.add(self.tab_pomo, text="⏱ Pomodoro")

        self.build_todo()
        self.build_notes()
        self.build_pomodoro()

    # ---------- To-do ----------
    def build_todo(self):
        f = self.tab_todo
        top = tk.Frame(f, bg=PANEL_2)
        top.pack(fill="x", padx=12, pady=12)

        self.todo_entry = tk.Entry(
            top, bg=PANEL, fg=FG, insertbackground=FG,
            relief="flat", font=FONT,
        )
        self.todo_entry.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self.todo_entry.bind("<Return>", lambda e: self.add_todo())
        self.button(top, "Přidat", self.add_todo).pack(side="right")

        mid = tk.Frame(f, bg=PANEL_2)
        mid.pack(fill="both", expand=True, padx=12)

        self.todo_list = tk.Listbox(
            mid, bg=PANEL, fg=FG, font=FONT, relief="flat", bd=0,
            highlightthickness=0, activestyle="none",
            selectbackground=ACCENT, selectforeground="white",
        )
        sb = tk.Scrollbar(mid, command=self.todo_list.yview)
        self.todo_list.config(yscrollcommand=sb.set)
        self.todo_list.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.todo_list.bind("<Double-Button-1>", lambda e: self.toggle_todo())

        bottom = tk.Frame(f, bg=PANEL_2)
        bottom.pack(fill="x", padx=12, pady=12)
        self.button(bottom, "Hotovo / vrátit", self.toggle_todo, BREAK).pack(side="left")
        self.button(bottom, "Smazat", self.delete_todo, WORK).pack(side="left", padx=8)
        self.button(bottom, "Smazat hotové", self.clear_done, PANEL).pack(side="right")

        tk.Label(
            f, text="Tip: dvojklik na úkol = hotovo", bg=PANEL_2, fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(pady=(0, 8))

        self.refresh_todos()

    def refresh_todos(self):
        self.todo_list.delete(0, "end")
        for i, t in enumerate(self.data["todos"]):
            mark = "☑" if t["done"] else "☐"
            self.todo_list.insert("end", f"  {mark}  {t['text']}")
            if t["done"]:
                self.todo_list.itemconfig(i, fg=MUTED)

    def add_todo(self):
        text = self.todo_entry.get().strip()
        if not text:
            return
        self.data["todos"].append({"text": text, "done": False})
        self.todo_entry.delete(0, "end")
        self.refresh_todos()
        self.save_data()

    def selected_index(self):
        sel = self.todo_list.curselection()
        return sel[0] if sel else None

    def toggle_todo(self):
        i = self.selected_index()
        if i is None:
            return
        self.data["todos"][i]["done"] = not self.data["todos"][i]["done"]
        self.refresh_todos()
        self.todo_list.selection_set(i)
        self.save_data()

    def delete_todo(self):
        i = self.selected_index()
        if i is None:
            return
        del self.data["todos"][i]
        self.refresh_todos()
        self.save_data()

    def clear_done(self):
        self.data["todos"] = [t for t in self.data["todos"] if not t["done"]]
        self.refresh_todos()
        self.save_data()

    # ---------- Poznámky ----------
    def build_notes(self):
        f = self.tab_notes
        tk.Label(
            f, text="Rychlé poznámky (ukládají se automaticky)",
            bg=PANEL_2, fg=MUTED, font=("Segoe UI", 9),
        ).pack(anchor="w", padx=14, pady=(12, 4))

        self.notes = tk.Text(
            f, bg=PANEL, fg=FG, insertbackground=FG, font=FONT,
            relief="flat", wrap="word", padx=10, pady=10, undo=True,
            highlightthickness=0,
        )
        self.notes.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.notes.insert("1.0", self.data.get("notes", ""))
        self._notes_job = None
        self.notes.bind("<<Modified>>", self.on_notes_modified)

    def on_notes_modified(self, _event):
        if not self.notes.edit_modified():
            return
        self.notes.edit_modified(False)
        if self._notes_job:
            self.after_cancel(self._notes_job)
        self._notes_job = self.after(800, self.save_data)  # debounce

    # ---------- Pomodoro ----------
    def build_pomodoro(self):
        f = self.tab_pomo
        self.mode = "work"
        self.total = WORK_MIN * 60
        self.remaining = self.total
        self.running = False
        self._tick_job = None

        self.mode_label = tk.Label(
            f, text="PRÁCE", bg=PANEL_2, fg=WORK, font=("Segoe UI", 14, "bold")
        )
        self.mode_label.pack(pady=(20, 6))

        self.canvas = tk.Canvas(
            f, width=240, height=240, bg=PANEL_2, highlightthickness=0
        )
        self.canvas.pack()
        self.canvas.create_oval(20, 20, 220, 220, outline=PANEL, width=12)
        self.arc = self.canvas.create_arc(
            20, 20, 220, 220, start=90, extent=359.9,
            style="arc", outline=WORK, width=12,
        )
        self.time_text = self.canvas.create_text(
            120, 120, text=self.fmt(self.remaining),
            fill=FG, font=("Segoe UI", 38, "bold"),
        )

        btns = tk.Frame(f, bg=PANEL_2)
        btns.pack(pady=18)
        self.start_btn = self.button(btns, "▶ Start", self.toggle_timer, BREAK)
        self.start_btn.pack(side="left", padx=4)
        self.button(btns, "↺ Reset", self.reset_timer, PANEL).pack(side="left", padx=4)
        self.button(btns, "⏭ Přeskočit", self.skip_phase, PANEL).pack(side="left", padx=4)

        self.count_label = tk.Label(
            f, text="", bg=PANEL_2, fg=MUTED, font=("Segoe UI", 10)
        )
        self.count_label.pack()
        self.update_count()

    @staticmethod
    def fmt(sec):
        return f"{sec // 60:02d}:{sec % 60:02d}"

    def update_count(self):
        self.count_label.config(
            text=f"Dokončených pomodoro celkem: {self.data['pomodoros']} 🍅"
        )

    def draw_timer(self):
        color = WORK if self.mode == "work" else BREAK
        frac = self.remaining / self.total
        self.canvas.itemconfig(self.arc, extent=max(frac * 359.9, 0.1), outline=color)
        self.canvas.itemconfig(self.time_text, text=self.fmt(self.remaining))
        self.mode_label.config(
            text="PRÁCE" if self.mode == "work" else "PAUZA", fg=color
        )
        self.title(f"{self.fmt(self.remaining)} – deskBuddy" if self.running else "deskBuddy")

    def toggle_timer(self):
        if self.running:
            self.running = False
            self.start_btn.config(text="▶ Start")
            if self._tick_job:
                self.after_cancel(self._tick_job)
        else:
            self.running = True
            self.start_btn.config(text="⏸ Pauza")
            self.tick()

    def tick(self):
        if not self.running:
            return
        if self.remaining <= 0:
            self.phase_finished()
            return
        self.remaining -= 1
        self.draw_timer()
        self._tick_job = self.after(1000, self.tick)

    def phase_finished(self):
        self.bell()
        if self.mode == "work":
            self.data["pomodoros"] += 1
            self.update_count()
            self.save_data()
        self.switch_phase()
        self.lift()
        self.attributes("-topmost", True)
        self.after(1500, lambda: self.attributes("-topmost", False))
        self.tick()

    def switch_phase(self):
        if self.mode == "work":
            self.mode, self.total = "break", BREAK_MIN * 60
        else:
            self.mode, self.total = "work", WORK_MIN * 60
        self.remaining = self.total
        self.draw_timer()

    def skip_phase(self):
        self.switch_phase()

    def reset_timer(self):
        self.running = False
        if self._tick_job:
            self.after_cancel(self._tick_job)
        self.mode, self.total = "work", WORK_MIN * 60
        self.remaining = self.total
        self.start_btn.config(text="▶ Start")
        self.draw_timer()


if __name__ == "__main__":
    DeskBuddy().mainloop()