import tkinter as tk
from tkinter import Canvas
from typing import Tuple, Dict
from models import ServerRack
from rack_manager import RackManager
from fiber_manager import FiberManager


class RackVisualizer:
    """Визуализация серверных стоек на Canvas (оптимизированная версия)"""

    DEVICE_ICONS = {
        "server": "🔲", "switch": "⬛", "router": "⬜",
        "patch_panel": "🟦", "firewall": "🟥",
        "storage": "🟧", "ups": "🟨", "blank": "⬜"
    }

    DEVICE_COLORS = {
        "server": "#a0d0ff",
        "switch": "#a0ffa0",
        "router": "#ffa0a0",
        "patch_panel": "#ffd0a0",
        "firewall": "#ffb0b0",
        "storage": "#e0a0ff",
        "ups": "#ffffa0",
        "blank": "#d0d0d0"
    }

    FIBER_COLORS = {
        "single_mode": "#0000ff",
        "multi_mode": "#ff0000",
        "default": "#888888"
    }

    def __init__(self, canvas: Canvas, rack_manager: RackManager, fiber_manager: FiberManager):
        self.canvas = canvas
        self.rack_manager = rack_manager
        self.fiber_manager = fiber_manager
        self.drag_data = {"x": 0, "y": 0, "rack_id": None}
        self._rack_elements = {}  # Кэш элементов для быстрого доступа
        self.setup_canvas_events()

    def setup_canvas_events(self):
        self.canvas.bind("<ButtonPress-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        self.canvas.bind("<Button-4>", self.on_mouse_wheel_linux)
        self.canvas.bind("<Button-5>", self.on_mouse_wheel_linux)

    def draw_racks(self):
        """Оптимизированная отрисовка с использованием кэширования элементов"""
        # Удаляем только динамические элементы
        self.canvas.delete("device")
        self.canvas.delete("connection")
        self.canvas.delete("fiber_label")
        
        RACK_WIDTH = 120
        RACK_HEIGHT_PER_U = 15
        
        for rack_id, (x, y) in self.rack_manager.rack_positions.items():
            rack = self.rack_manager.get_rack(rack_id)
            if not rack:
                continue
            
            rack_height_px = rack.height_u * RACK_HEIGHT_PER_U
            
            # Инициализируем кэш для стойки если нужно
            if rack_id not in self._rack_elements:
                self._rack_elements[rack_id] = {}
            
            rack_cache = self._rack_elements[rack_id]
            
            # Отрисовка корпуса стойки
            if 'body' not in rack_cache:
                rack_cache['body'] = self.canvas.create_rectangle(
                    x, y, x + RACK_WIDTH, y + rack_height_px,
                    fill="#e0e0e0", outline="#333", width=2, tags=f"rack_{rack_id}"
                )
            else:
                self.canvas.coords(rack_cache['body'], x, y, x + RACK_WIDTH, y + rack_height_px)
            
            # Отрисовка заголовка
            if 'title' not in rack_cache:
                rack_cache['title'] = self.canvas.create_text(
                    x + RACK_WIDTH / 2, y - 15,
                    text=f"{rack.name}\n({rack_id})",
                    font=('Arial', 9, 'bold'),
                    fill="#0066cc", tags="rack_label"
                )
            else:
                self.canvas.coords(rack_cache['title'], x + RACK_WIDTH / 2, y - 15)
            
            # Отрисовка локации
            if 'location' not in rack_cache:
                rack_cache['location'] = self.canvas.create_text(
                    x + RACK_WIDTH / 2, y + rack_height_px + 15,
                    text=rack.location,
                    font=('Arial', 8),
                    fill="#666", tags="rack_location"
                )
            else:
                self.canvas.coords(rack_cache['location'], x + RACK_WIDTH / 2, y + rack_height_px + 15)
            
            # Отрисовка устройств
            for unit_num, unit in rack.units.items():
                unit_y = y + rack_height_px - (unit_num * RACK_HEIGHT_PER_U)
                unit_height = RACK_HEIGHT_PER_U
                
                fill_color = self.DEVICE_COLORS.get(unit.device_type, "#f0f0f0")
                
                self.canvas.create_rectangle(
                    x + 5, unit_y + 2,
                    x + RACK_WIDTH - 5, unit_y + unit_height - 2,
                    fill=fill_color, outline="#555", width=1,
                    tags="device"
                )
                
                self.canvas.create_text(
                    x + 12, unit_y + unit_height / 2,
                    text=f"U{unit_num}",
                    font=('Arial', 7),
                    fill="#333", tags="device"
                )
                
                icon = self.DEVICE_ICONS.get(unit.device_type, "❓")
                self.canvas.create_text(
                    x + RACK_WIDTH / 2, unit_y + unit_height / 2,
                    text=f"{icon} {unit.device_name}",
                    font=('Arial', 8),
                    fill="#000", tags="device"
                )
                
                if unit.ports:
                    self.canvas.create_text(
                        x + RACK_WIDTH - 15, unit_y + unit_height / 2,
                        text=f"{len(unit.ports)}p",
                        font=('Arial', 7),
                        fill="#555", tags="device"
                    )
            
            # Маркер перетаскивания
            if 'drag' not in rack_cache:
                rack_cache['drag'] = self.canvas.create_oval(
                    x - 8, y - 8, x + 8, y + 8,
                    fill="red", outline="darkred", tags=f"drag_{rack_id}"
                )
                self.canvas.tag_bind(f"drag_{rack_id}", "<ButtonPress-1>",
                                     lambda e, rid=rack_id: self.start_drag(e, rid))
            else:
                self.canvas.coords(rack_cache['drag'], x - 8, y - 8, x + 8, y + 8)
        
        # Отрисовка соединений
        for conn in self.rack_manager.connections:
            self._draw_connection(conn, RACK_WIDTH, RACK_HEIGHT_PER_U)
        
        self.canvas.config(scrollregion=self.canvas.bbox("all"))

    def _draw_connection(self, conn: Tuple[str, str, str], rack_width: int, unit_height: int):
        from_info = conn[0].split(':')
        to_info = conn[1].split(':')
        fiber_id = conn[2]
        from_rack_id = from_info[0]
        from_unit = int(from_info[1])
        to_rack_id = to_info[0]
        to_unit = int(to_info[1])

        if (from_rack_id not in self.rack_manager.rack_positions or
                to_rack_id not in self.rack_manager.rack_positions):
            return

        x1, y1 = self.rack_manager.rack_positions[from_rack_id]
        x2, y2 = self.rack_manager.rack_positions[to_rack_id]

        rack1 = self.rack_manager.get_rack(from_rack_id)
        rack2 = self.rack_manager.get_rack(to_rack_id)
        if not rack1 or not rack2:
            return

        rack1_height_px = rack1.height_u * unit_height
        rack2_height_px = rack2.height_u * unit_height

        px1 = x1 + rack_width
        py1 = y1 + rack1_height_px - (from_unit * unit_height) + unit_height / 2
        px2 = x2
        py2 = y2 + rack2_height_px - (to_unit * unit_height) + unit_height / 2

        fiber = self.fiber_manager.get_fiber(fiber_id)
        line_color = self.FIBER_COLORS.get(fiber.type, self.FIBER_COLORS["default"]) if fiber else self.FIBER_COLORS[
            "default"]

        mid_x = (px1 + px2) / 2
        self.canvas.create_line(
            px1, py1, mid_x, py1, mid_x, py2, px2, py2,
            fill=line_color, width=2, smooth=True,
            arrow=tk.LAST, arrowshape=(8, 10, 3),
            tags="connection"
        )

        if fiber:
            self.canvas.create_text(
                mid_x, (py1 + py2) / 2 - 15,
                text=f"{fiber.name} ({fiber.length}m)",
                font=('Arial', 8),
                fill=line_color,
                tags="fiber_label"
            )

    def start_drag(self, event, rack_id):
        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y
        self.drag_data["rack_id"] = rack_id

    def on_canvas_drag(self, event):
        if not self.drag_data["rack_id"]:
            return

        dx = event.x - self.drag_data["x"]
        dy = event.y - self.drag_data["y"]

        rack_id = self.drag_data["rack_id"]
        if rack_id in self.rack_manager.rack_positions:
            x, y = self.rack_manager.rack_positions[rack_id]
            self.rack_manager.rack_positions[rack_id] = (x + dx, y + dy)

        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y
        self.draw_racks()

    def on_canvas_click(self, event):
        pass

    def on_mouse_wheel(self, event):
        pass

    def on_mouse_wheel_linux(self, event):
        pass
