import os
import shutil
import sys

base = r"P:\OpenCode Projects\slate\slate_appdata_cmd"
shutil.rmtree(base, ignore_errors=True)
os.environ["APPDATA"] = base
sys.path.insert(0, r"P:\OpenCode Projects\slate")

import tkinter as tk
from slate_app.app import SlateApp

root = tk.Tk()
root.withdraw()
app = SlateApp(root)
root.update()

# Test command palette opens
app.show_command_palette()
root.update()
assert app.command_palette is not None
assert app.command_palette.top is not None
assert app.command_palette.top.winfo_exists()

# Test filtering
app.command_palette.entry.insert(0, "dark")
app.command_palette._filter()
root.update()
assert len(app.command_palette.filtered) > 0
# Should find "Toggle Dark Mode"
titles = [c.title for c in app.command_palette.filtered]
print("Filtered for 'dark':", titles)
assert "Toggle Dark Mode" in titles

# Test execute command
app.command_palette.entry.delete(0, tk.END)
app.command_palette.entry.insert(0, "new tab")
app.command_palette._filter()
root.update()
assert len(app.command_palette.filtered) > 0
# Select and execute
app.command_palette.listbox.selection_set(0)
app.command_palette._execute_selected()
root.update()
# Should have created a new tab
assert len(app.tabs) >= 2

# Close palette
app.command_palette.close()
root.update()
assert not (app.command_palette.top and app.command_palette.top.winfo_exists())

# Test shortcut binding
app.show_command_palette()
root.update()
# Press Escape to close
app.command_palette.top.event_generate("<Escape>")
root.update()
assert not (app.command_palette.top and app.command_palette.top.winfo_exists())

app.on_exit()
print("COMMAND PALETTE SMOKE OK")
