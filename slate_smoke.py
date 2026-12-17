import os
import sys

os.environ["APPDATA"] = r"C:\Users\91958\AppData\Local\Temp\opencode\slate_appdata"
sys.path.insert(0, r"C:\Users\91958\projects\slate")

import tkinter as tk
from slate_app.app import SlateApp

root = tk.Tk()
root.withdraw()
app = SlateApp(root)
root.update()

t1 = app.new_tab(label="A", content="hello\nworld", select=False)
t2 = app.new_tab(label="B", content="second file", select=False)
app.select_tab(t1)
app.sidebar.add_current()
app.select_tab(t2)
app.sidebar.add_current()
print("bookmarks:", len(app.state["bookmarks"]))

app.sidebar.set_mode("reel")
root.update()
app.sidebar.flip(1)
root.update()
app.sidebar.set_mode("list")
root.update()

app.show_find(False)
root.update()
app.find_dialog.find_var.set("world")
root.update()
app.find_dialog.find_next()
app.find_dialog.close()

app.toggle_theme()
root.update()
app.toggle_sidebar()
root.update()
app.toggle_sidebar()
root.update()
app.set_font("Consolas", 12, False, False)
app.zoom(1)
app.close_tab(t2)
root.update()
app._capture_state()
print("tabs:", len(app.tabs), "sidebar:", app.state["show_sidebar"], "mode:", app.sidebar.mode)
app.on_exit()
print("SMOKE OK")
