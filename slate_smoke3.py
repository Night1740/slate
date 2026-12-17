import os
import shutil
import sys

base = r"C:\Users\91958\AppData\Local\Temp\opencode\slate_appdata4"
shutil.rmtree(base, ignore_errors=True)
os.environ["APPDATA"] = base
sys.path.insert(0, r"C:\Users\91958\projects\slate")

import tkinter as tk
from slate_app.app import SlateApp

root = tk.Tk()
root.withdraw()
app = SlateApp(root)
root.update()

tab = app.new_tab(content="one\ntwo\nthree", label="motion.txt")
app.sidebar.add_current()
root.update()

app.show_settings()
root.update()
d = app.settings_dialog
d.blink_var.set("expand")
d.caret_var.set(True)
d.editor_scroll_var.set(True)
d.list_scroll_var.set(True)
d.motion_var.set(True)
d.speed_var.set(1.4)
d._ok()
root.update()
print("settings:", app.state["cursor_blinking"], app.state["animation_speed"])

app.sidebar.set_mode("reel")
root.update()
app.sidebar.set_mode("list")
root.update()
app.toggle_theme()
root.update()
app.toggle_theme()
root.update()

tab.text.mark_set("insert", "3.2")
tab._on_cursor_change()
root.update()
print("gutter items:", len(tab.gutter.find_all()))
print("caret placed:", tab.caret.placed)

app.on_exit()
print("MOTION OK")
