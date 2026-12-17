import os
import shutil
import sys

base = r"P:\OpenCode Projects\slate\slate_appdata_bracket"
shutil.rmtree(base, ignore_errors=True)
os.environ["APPDATA"] = base
sys.path.insert(0, r"P:\OpenCode Projects\slate")

import tkinter as tk
from slate_app.app import SlateApp

root = tk.Tk()
root.withdraw()
app = SlateApp(root)
root.update()

t = app.new_tab(content="def foo():\n    return 42\n", label="test.py")
root.update()

# Test auto-close parentheses
t.text.mark_set("insert", "1.8")  # After "def foo"
t._on_key_for_brackets(type('Event', (), {'char': '('})())
root.update()
content = t.content()
print("After auto-close (:", repr(content))
assert content.startswith("def foo():\n")

# Test auto-close brackets
t.text.mark_set("insert", "1.10")  # After "def foo():"
t._on_key_for_brackets(type('Event', (), {'char': '['})())
root.update()
content = t.content()
print("After auto-close [:", repr(content))
assert "[]\n" in content

# Test auto-close quotes
t.text.mark_set("insert", "2.4")  # Inside return
t._on_key_for_brackets(type('Event', (), {'char': '"'})())
root.update()
content = t.content()
print("After auto-close \":", repr(content))
assert '""' in content

# Test skip over closing bracket
t.text.mark_set("insert", "1.8")  # At opening (
t._on_key_for_brackets(type('Event', (), {'char': '('})())
root.update()
# Should skip over the closing )
pos = t.text.index("insert")
print("After skip over ):", pos)

# Test wrap selection
t.text.tag_remove("sel", "1.0", "end")
t.text.tag_add("sel", "1.4", "1.7")  # Select "foo"
t._wrap_selection_with_brackets('(')
root.update()
content = t.content()
print("After wrap selection:", repr(content))
assert "(foo)" in content

# Test bracket matching highlight
t.text.tag_remove("sel", "1.0", "end")
t.text.mark_set("insert", "1.5")  # At 'o' in foo
t._highlight_matching_bracket()
root.update()
# Should highlight matching brackets

print("BRACKET SMOKE OK")
app.on_exit()
