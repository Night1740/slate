import os
import shutil
import sys
from pathlib import Path

base = r"C:\Users\91958\AppData\Local\Temp\opencode\slate_appdata2"
shutil.rmtree(base, ignore_errors=True)
os.environ["APPDATA"] = base
sys.path.insert(0, r"C:\Users\91958\projects\slate")

import tkinter as tk
from slate_app.app import SlateApp

sample = Path(base) / "sample.txt"
sample.parent.mkdir(parents=True, exist_ok=True)

# ---- first session ----
root = tk.Tk()
root.withdraw()
app = SlateApp(root)
root.update()

tab = app.new_tab(content="alpha\nbeta\ngamma", label="scratch.txt", select=True)
tab.text.mark_set("insert", "2.3")
app.update_statusbar()
app.sidebar.add_current()
print("bookmark line:", app.state["bookmarks"][0]["line"])

app._write_file(str(sample), tab)
opened = app.open_file(str(sample), select=True)
print("reopened content:", repr(opened.content()[:20]), "encoding:", opened.encoding)
print("has BOM:", sample.read_bytes().startswith(b"\xef\xbb\xbf"))

app.sidebar.set_mode("reel")
root.update()
app.on_exit()

# ---- second session ----
root2 = tk.Tk()
root2.withdraw()
app2 = SlateApp(root2)
root2.update()
print("restored tabs:", len(app2.tabs))
print("restored bookmarks:", len(app2.state["bookmarks"]))
print("restored mode:", app2.sidebar.mode)

scratch = next(t for t in app2.tabs if t.label == "scratch.txt")
print("restored scratch:", repr(scratch.content()))

bm = app2.state["bookmarks"][0]
app2.sidebar.activate(bm)
root2.update()
print("activated cursor:", app2.active_tab.cursor())
app2.on_exit()
print("PERSISTENCE OK")
