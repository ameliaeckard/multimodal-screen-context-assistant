# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Draws Iris's visual cursor, issue notification, highlight, and floating safety controls. It uses transient Tk windows rather than a second OS pointer.
# -------------------------
import tkinter as tk
import time


class DesktopOverlay:
    """Display transient visual markers and a floating stop/approval interface."""
    def __init__(self, parent, on_fix, on_stop):
        self.parent = parent
        self.on_fix = on_fix
        self.on_stop = on_stop
        self.cursor = self.window()
        self.cursor.configure(bg="#1688ed")
        tk.Label(self.cursor, text="➤", fg="white", bg="#1688ed", font=("TkDefaultFont", 14)).pack()
        self.stop = self.window()
        tk.Button(self.stop, text="STOP", command=on_stop, bg="#bd2424", fg="white").pack()
        self.bubble = self.window()
        self.detail = tk.Label(self.bubble, wraplength=300, justify="left", padx=10, pady=8)
        self.detail.pack()
        tk.Button(self.bubble, text="Fix it", command=on_fix).pack(side="left")
        tk.Button(self.bubble, text="Dismiss", command=self.dismiss).pack(side="right")
        self.confirmation = self.window()
        self.confirm_text = tk.Label(self.confirmation, wraplength=430, justify="left", padx=12, pady=12)
        self.confirm_text.pack()
        self.plan = self.window()
        self.plan_text = tk.Label(self.plan, wraplength=460, justify="left", padx=12, pady=10,
                                  bg="#102a43", fg="white")
        self.plan_text.pack()
        self.last_issue = ("", 0)
        self.edges = [self.window() for _ in range(4)]
        for edge in self.edges:
            edge.configure(bg="#df9b47")

    def window(self):
        window = tk.Toplevel(self.parent)
        window.withdraw()
        window.overrideredirect(True)
        window.attributes("-topmost", True)
        return window

    def show_cursor(self, x, y):
        # Visual marker only; the OS has one actual pointer. Hide before input.
        self.cursor.geometry(f"+{x+8}+{y+8}")
        self.cursor.deiconify()
        self.cursor.update_idletasks()

    def hide_cursor(self):
        self.cursor.withdraw()
        self.cursor.update_idletasks()

    def show_stop(self):
        self.stop.geometry("+20+20")
        self.stop.deiconify()

    def hide_stop(self):
        self.stop.withdraw()

    def notify(self, heading, detail, region=None):
        if detail == self.last_issue[0] and time.monotonic() - self.last_issue[1] < 120:
            return
        self.last_issue = (detail, time.monotonic())
        self.detail.configure(text=heading + "\n" + detail[:350])
        self.bubble.geometry(f"+{max(0,self.parent.winfo_screenwidth()-340)}+120")
        self.bubble.deiconify()
        if isinstance(region, list) and len(region) == 4:
            width, height = self.parent.winfo_screenwidth(), self.parent.winfo_screenheight()
            l, t, r, b = [round(v * size / 1000) for v, size in zip(region, (width, height, width, height))]
            for edge, (x, y, w, h) in zip(self.edges, ((l,t,r-l,3),(l,b-3,r-l,3),(l,t,3,b-t),(r-3,t,3,b-t))):
                edge.geometry(f"{max(1,w)}x{max(1,h)}+{max(0,x)}+{max(0,y)}")
                edge.deiconify()

    def dismiss(self):
        self.bubble.withdraw()
        for edge in self.edges:
            edge.withdraw()

    def show_confirmation(self, reason):
        self.confirm_text.configure(text="Confirm irreversible action:\n" + reason +
            "\n\nCtrl+Alt+Shift+Enter approves this action.\nCtrl+Alt+Shift+S or STOP cancels.")
        self.confirmation.geometry("+110+20")
        self.confirmation.deiconify()

    def hide_confirmation(self):
        self.confirmation.withdraw()
        self.confirmation.update_idletasks()

    def show_plan(self, text):
        # Shown before Iris acts, then hidden so it never covers controls in screenshots.
        self.plan_text.configure(text=text[:900])
        self.plan.update_idletasks()
        height = self.plan.winfo_reqheight()
        self.plan.geometry(f"+20+{max(60, self.parent.winfo_screenheight() - height - 80)}")
        self.plan.deiconify()

    def hide_plan(self):
        self.plan.withdraw()
        self.plan.update_idletasks()
