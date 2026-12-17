"""Launch Slate."""

import tkinter as tk

from slate_app.app import SlateApp


def main():
    root = tk.Tk()
    SlateApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
