"""Windows click-through issue highlight, side bubble, and independent blue agent cursor."""
import sys
import time
import tkinter as tk

KEY = "#fe00fe"
BLUE = "#1688ed"


def click_through(window):
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        get = ctypes.windll.user32.GetWindowLongW
        set_style = ctypes.windll.user32.SetWindowLongW
        set_style(hwnd, -20, get(hwnd, -20) | 0x20 | 0x80000 | 0x80 | 0x08000000)
        return True
    except (OSError, AttributeError):
        return False


class DesktopOverlay:
    def __init__(self, parent, on_investigate):
        self.parent = parent
        self.on_investigate = on_investigate
        self.bubble = tk.Toplevel(parent)
        self.bubble.withdraw()
        self.bubble.overrideredirect(True)
        self.bubble.attributes("-topmost", True)
        self.bubble.configure(bg="#f7f9fc", highlightbackground="#9eafc7", highlightthickness=1)
        body = tk.Frame(self.bubble, bg="#f7f9fc", padx=13, pady=12)
        body.pack(fill="both", expand=True)
        self.heading = tk.Label(body, bg="#f7f9fc", font=("Segoe UI", 11, "bold"), anchor="w")
        self.heading.pack(fill="x")
        self.detail = tk.Label(body, bg="#f7f9fc", font=("Segoe UI", 10),
                               justify="left", wraplength=295, anchor="w")
        self.detail.pack(fill="x", pady=(7, 10))
        buttons = tk.Frame(body, bg="#f7f9fc")
        buttons.pack(fill="x")
        tk.Button(buttons, text="Investigate", command=self.on_investigate,
                  relief="flat", bg="#d9e9ff").pack(side="left")
        tk.Button(buttons, text="Dismiss", command=self.dismiss,
                  relief="flat", bg="#f7f9fc").pack(side="right")
        # Compact voice-session status; no controls over the user's application.
        self.voice_pill = tk.Toplevel(parent)
        self.voice_pill.withdraw()
        self.voice_pill.overrideredirect(True)
        self.voice_pill.attributes("-topmost", True)
        self.voice_pill.configure(bg="#eaf3ff", highlightbackground="#a0c4ed", highlightthickness=1)
        self.voice_text = tk.Label(self.voice_pill, text="Iris · Listening", bg="#eaf3ff",
                                   fg="#16538c", font=("Segoe UI", 10, "bold"),
                                   padx=16, pady=10)
        self.voice_text.pack()
        self.highlight = None
        self.cursor = None
        self.previous = ("", 0.0)

    def _window_box(self, window):
        """Screen rectangle of a visible overlay window, or None."""
        if window is None:
            return None
        try:
            if not window.winfo_viewable():
                return None
            window.update_idletasks()
            width, height = window.winfo_width(), window.winfo_height()
            if width < 2 or height < 2:
                return None
            x, y = window.winfo_rootx(), window.winfo_rooty()
        except tk.TclError:
            return None
        return (x, y, x + width, y + height)

    def cover_boxes(self):
        """Every overlay this app is drawing, so a later capture can hide them."""
        boxes = []
        for window in (self.bubble, self.voice_pill, self.highlight, self.cursor):
            box = self._window_box(window)
            if box:
                boxes.append(box)
        return tuple(boxes)

    @property
    def voice_box(self):
        return self._window_box(self.voice_pill)

    def set_voice_status(self, status):
        if status == "Voice off":
            self.voice_pill.withdraw()
            return
        self.voice_text.configure(text="Iris · " + status[:70])
        sw, sh = self.parent.winfo_screenwidth(), self.parent.winfo_screenheight()
        self.voice_pill.geometry(f"+{max(0, sw-230)}+{max(0, sh-100)}")
        self.voice_pill.deiconify()
        self.voice_pill.lift()

    @property
    def bubble_box(self):
        return self._window_box(self.bubble)

    @property
    def highlight_box(self):
        return self._window_box(self.highlight)

    def notify(self, heading, detail, region=None, *, force=False):
        signature = (heading, detail[:120])
        if not force and signature == self.previous[0] and time.monotonic()-self.previous[1] < 120:
            return
        self.previous = (signature, time.monotonic())
        self.heading.configure(text=heading[:90])
        self.detail.configure(text=(detail or "Potential issue observed.")[:350])
        sw, sh = self.parent.winfo_screenwidth(), self.parent.winfo_screenheight()
        self.bubble.geometry(f"345x180+{max(0,sw-365)}+{max(0,sh//3)}")
        self.bubble.deiconify()
        self.bubble.lift()
        self.bubble.update_idletasks()
        self.show_highlight(region)

    def _transparent_window(self, x, y, w, h):
        if sys.platform != "win32":
            return None
        window = tk.Toplevel(self.parent)
        window.withdraw()
        window.overrideredirect(True)
        window.attributes("-topmost", True)
        window.configure(bg=KEY)
        try:
            window.attributes("-transparentcolor", KEY)
        except tk.TclError:
            window.destroy()
            return None
        window.geometry(f"{w}x{h}+{x}+{y}")
        window.update_idletasks()
        if not click_through(window):
            window.destroy()
            return None
        return window

    def show_highlight(self, region):
        self.hide_highlight()
        if not isinstance(region, list) or len(region) != 4:
            return
        l,t,r,b = region
        if not (0 <= l < r <= 1000 and 0 <= t < b <= 1000):
            return
        sw, sh = self.parent.winfo_screenwidth(), self.parent.winfo_screenheight()
        x,y = round(l*sw/1000), round(t*sh/1000)
        w,h = max(12,round((r-l)*sw/1000)),max(12,round((b-t)*sh/1000))
        window = self._transparent_window(x,y,w,h)
        if window:
            canvas = tk.Canvas(window, width=w, height=h, bg=KEY, highlightthickness=0)
            canvas.pack()
            canvas.create_rectangle(2,2,w-3,h-3,outline="#df9b47",width=3)
            window.deiconify()
            window.update_idletasks()
            self.highlight = window

    def show_cursor(self, x, y):
        """Blue marker for a direct control action. Never moves the real OS pointer."""
        self.hide_cursor()
        window = self._transparent_window(x,y,33,40)
        if window:
            canvas = tk.Canvas(window,width=33,height=40,bg=KEY,highlightthickness=0)
            canvas.pack()
            canvas.create_polygon(3,2,3,32,11,23,17,37,23,34,16,20,29,20,
                                  fill=BLUE,outline="#063b83",width=2)
            window.deiconify()
            window.update_idletasks()
            self.cursor = window

    def hide_cursor(self):
        if self.cursor:
            self.cursor.destroy()
            self.cursor = None

    def hide_highlight(self):
        if self.highlight:
            self.highlight.destroy()
            self.highlight = None

    def dismiss(self):
        self.bubble.withdraw()
        self.hide_highlight()

    def close(self):
        self.hide_cursor()
        self.hide_highlight()
        self.voice_pill.destroy()
        self.bubble.destroy()
