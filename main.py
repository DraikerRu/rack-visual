import tkinter as tk
import sys
import os

# Добавляем корневую директорию в путь поиска модулей
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ui.main_window import RackVisualizerApp

if __name__ == "__main__":
    root = tk.Tk()
    app = RackVisualizerApp(root)
    root.mainloop()