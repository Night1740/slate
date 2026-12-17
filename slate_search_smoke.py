import os
import shutil
import sys
import time

base = r"C:\Users\91958\AppData\Local\Temp\opencode\slate_search_appdata"
shutil.rmtree(base, ignore_errors=True)
os.environ["APPDATA"] = base
sys.path.insert(0, r"C:\Users\91958\projects\slate")

import tkinter as tk
from slate_app.app import SlateApp

root = tk.Tk()
root.withdraw()
app = SlateApp(root)
root.update()

# --- Ctrl+Backspace ---
t = app.new_tab(content="hello world  meta", label="word.txt")
t.text.mark_set("insert", "1.18")  # right after "meta"
t._delete_prev_word()
root.update()
assert t.content() == "hello world  ", repr(t.content())
t.text.mark_set("insert", "1.11")  # right after "world"
t._delete_prev_word()
root.update()
assert t.content() == "hello   ", repr(t.content())

# newline join at column 0
t.text.delete("1.0", "end")
t.text.insert("1.0", "abc\ndef")
t.text.mark_set("insert", "2.0")
t._delete_prev_word()
root.update()
assert t.content() == "abcdef", repr(t.content())
print("ctrl-backspace OK")

# --- open-files search ---
app.new_tab(content="alpha meta one\nbeta two", label="a.txt", select=False)
app.new_tab(content="nothing here\nnope", label="b.txt", select=False)
app.show_search()
root.update()
assert app.sidebar_view == "search"
app.search.query_var.set("meta")
app.search.case_var.set(False)
app.search.search()
root.update()
print("open results:", [(r["label"], r["line"], r["col"]) for r in app.search.results])
assert len(app.search.results) >= 1
assert any(r["label"] == "a.txt" for r in app.search.results)

# case sensitivity check
app.search.query_var.set("META")
app.search.case_var.set(True)
app.search.search()
root.update()
assert len(app.search.results) == 0, app.search.results
print("case sensitive OK")

# --- folder search ---
folder = r"C:\Users\91958\AppData\Local\Temp\opencode\slate_search_folder"
shutil.rmtree(folder, ignore_errors=True)
os.makedirs(folder, exist_ok=True)
with open(os.path.join(folder, "one.txt"), "w", encoding="utf-8") as f:
    f.write("first meta line\nsecond none\n")
with open(os.path.join(folder, "two.md"), "w", encoding="utf-8") as f:
    f.write("meta again here\n")
with open(os.path.join(folder, "skip.bin"), "wb") as f:
    f.write(b"meta\x00binary")

app.search.query_var.set("meta")
app.search.case_var.set(False)
app.state["search_folder"] = folder
app.search.set_scope("folder")
app.search.search()
deadline = time.time() + 10
while time.time() < deadline:
    root.update()
    if len(app.search.results) >= 3 or "match" in app.search.count_var.get().lower():
        break
    time.sleep(0.02)
for _ in range(10):
    root.update()
    time.sleep(0.02)
print("folder count:", app.search.count_var.get())
print("folder results:", [(r["label"], r["line"], r["col"]) for r in app.search.results])
assert len(app.search.results) == 2, app.search.results
assert all(r["label"] != "skip.bin" for r in app.search.results)

# jump to a folder result opens the file
app.search._jump(app.search.results[0])
root.update()
assert app.active_tab is not None
print("jump OK:", app.active_tab.label)

# --- view switching + theme ---
app.set_sidebar_view("bookmarks")
root.update()
assert app.sidebar_view == "bookmarks"
app.toggle_theme()
root.update()
app.toggle_theme()
root.update()
app.toggle_sidebar()
root.update()
app.toggle_sidebar()
root.update()

app.on_exit()
print("SEARCH SMOKE OK")
