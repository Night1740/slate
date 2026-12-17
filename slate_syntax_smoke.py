import os
import shutil
import sys

base = r"P:\OpenCode Projects\slate\slate_appdata_syntax"
shutil.rmtree(base, ignore_errors=True)
os.environ["APPDATA"] = base
sys.path.insert(0, r"P:\OpenCode Projects\slate")

import tkinter as tk
from slate_app.app import SlateApp

root = tk.Tk()
root.withdraw()
app = SlateApp(root)
root.update()

# Test Python highlighting
t = app.new_tab(content="def hello():\n    print('world')\n    x = 42\n    # comment\n", path=r"C:\test.py")
root.update()
print("Python language:", t.language)
print("Python icon repr:", repr(t.file_icon))
assert t.language == "python"
assert t.file_icon == "󰌠"

# Test JavaScript highlighting
app.new_tab(content="const x = 42;\nfunction foo() {\n  return x;\n}\n// comment\n", path=r"C:\test.js", select=False)
root.update()
t2 = app.tabs[-1]
print("JS language:", t2.language)
print("JS icon repr:", repr(t2.file_icon))
assert t2.language == "javascript"

# Test HTML highlighting
app.new_tab(content="<div class='test'>Hello</div>\n<!-- comment -->\n", path=r"C:\test.html", select=False)
root.update()
t3 = app.tabs[-1]
print("HTML language:", t3.language)
print("HTML icon repr:", repr(t3.file_icon))
assert t3.language == "html"

# Test theme toggle preserves highlighting
app.toggle_theme()
root.update()
app.toggle_theme()
root.update()

# Test mark_clean updates language
t.mark_clean(path=r"C:\Users\test\renamed.js")
root.update()
print("After rename to .js:", t.language, repr(t.file_icon))
assert t.language == "javascript"

app.on_exit()
print("SYNTAX SMOKE OK")
