import os
import shutil
import sys

base = r"P:\OpenCode Projects\slate\slate_appdata_multi"
shutil.rmtree(base, ignore_errors=True)
os.environ["APPDATA"] = base
sys.path.insert(0, r"P:\OpenCode Projects\slate")

import tkinter as tk
from slate_app.app import SlateApp

root = tk.Tk()
root.withdraw()
app = SlateApp(root)
root.update()

t = app.new_tab(content="hello world\nhello universe\nhello galaxy", label="test.txt")
root.update()

# Move main cursor to start of file first
t.text.mark_set("insert", "1.0")
root.update()

# Test Alt+Click simulation (add cursor at specific position)
t._add_cursor("2.0")  # Add cursor at start of line 2
root.update()
print("Cursors after add:", t.cursors)
print("Main insert:", t.text.index("insert"))
assert t._multi_cursor_active
assert len(t.cursors) == 2
print("Alt+Click (add cursor): OK")

# Test typing at multi-cursor
print("Cursors before insert:", t.cursors)
print("Main insert before:", t.text.index("insert"))
t._multi_cursor_insert("X")  # Insert at both cursors
root.update()
print("Cursors after insert:", t.cursors)
content = t.content()
print("After insert:", repr(content))
# Should have X at both positions (inserted before "hello")
assert content.startswith("Xhello world")
assert "\nXhello universe" in content
print("Multi-cursor insert: OK")

# Clear multi-cursor
t._clear_multi_cursor()
root.update()
assert not t._multi_cursor_active
assert t.cursors == []
print("Clear multi-cursor: OK")

# Test Ctrl+D (select next occurrence)
t.text.tag_remove("sel", "1.0", "end")
t.text.mark_set("insert", "1.0")
t.text.tag_add("sel", "1.0", "1.5")  # Select "hello"
root.update()
print("Before Ctrl+D, selection:", t.text.tag_ranges("sel"))
t._select_next_occurrence()
root.update()
print("After Ctrl+D, selection:", t.text.tag_ranges("sel"))
print("After Ctrl+D, cursors:", t.cursors, "multi:", t._multi_cursor_active)
# Should have selected next "hello" and entered multi-cursor mode
sel_ranges = t.text.tag_ranges("sel")
assert len(sel_ranges) == 4  # Two selections = 4 range endpoints
assert t._multi_cursor_active
print("Ctrl+D select next: OK")

# Test multi-cursor with Ctrl+D
print("Before Ctrl+D, multi_cursor:", t._multi_cursor_active, "cursors:", t.cursors)
t._select_next_occurrence()  # Add another cursor
root.update()
print("After Ctrl+D, multi_cursor:", t._multi_cursor_active, "cursors:", t.cursors)
assert t._multi_cursor_active
assert len(t.cursors) == 2
print("Ctrl+D add cursor: OK")

# Type at multi-cursor
t._multi_cursor_insert("!")
root.update()
content = t.content()
print("After multi-cursor insert:", repr(content))
print("MULTI-CURSOR SMOKE OK")

app.on_exit()
