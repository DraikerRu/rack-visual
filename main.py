import tkinter as tk
from tkinter import ttk, messagebox, Canvas, Scrollbar, Frame
import json
import networkx as nx
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib

matplotlib.use('TkAgg')
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
import math
import os
      

@dataclass
class RackUnit:
    """Единица серверной стойки (U)"""
    number: int
    device_name: str = ""
    device_type: str = ""  # server, switch, router, patch_panel, etc.
    ports: List[str] = None  # список портов
    connections: Dict[str, str] = None  # порт -> соединение  # FIXED: Added missing #
    ip_address: str = ""
    description: str = ""

    def __post_init__(self):
        if self.ports is None:
            self.ports = []
        if self.connections is None:
            self.connections = {}


@dataclass
class ServerRack:
    """Серверная стойка"""
    id: str
    name: str
    location: str = ""
    height_u: int = 42  # стандартная высота
    units: Dict[int, RackUnit] = None
    connections: List[str] = None  # ID других стоек

    def __post_init__(self):
        if self.units is None:
            self.units = {}
        if self.connections is None:
            self.connections = []

    def add_device(self, unit_number: int, device_name: str,
                   device_type: str, ports: List[str] = None):
        """Добавить устройство в стойку"""
        if unit_number in self.units:
            return False  # Юнит уже занят
        if 1 <= unit_number <= self.height_u:
            self.units[unit_number] = RackUnit(
                number=unit_number,
                device_name=device_name,
                device_type=device_type,
                ports=ports or []
            )
            return True
        return False

    def remove_device(self, unit_number: int):
        """Удалить устройство из стойки"""
        if unit_number in self.units:
            del self.units[unit_number]
            return True
        return False

    def add_connection(self, from_unit: int, from_port: str,
                       to_rack_id: str, to_unit: int, to_port: str):
        """Добавить соединение"""
        if from_unit in self.units:
            key = f"{from_port}"
            value = f"{to_rack_id}:{to_unit}:{to_port}"
            self.units[from_unit].connections[key] = value
            return True
        return False


@dataclass
class FiberLine:
    """Линия ВОЛС"""
    id: str
    name: str
    type: str = "single_mode"  # single_mode, multi_mode
    length: float = 0.0  # в метрах
    attenuation: float = 0.0  # затухание дБ
    connectors: List[str] = None  # типы коннекторов
    status: str = "active"  # active, reserved, broken
    connected_to: List[str] = None  # ID стоек

    def __post_init__(self):
        if self.connectors is None:
            self.connectors = ["LC/LC"]
        if self.connected_to is None:
            self.connected_to = []


class RackVisualization:
    """Визуализация серверных стоек и ВОЛС"""

    def __init__(self, master):
        self.master = master
        self.master.title("Визуализация серверных стоек и ВОЛС")
        self.master.geometry("1400x800")

        # Инициализация данных
        self.racks = {}
        self.fiber_lines = {}
        self.rack_positions = {}  # позиции для визуализации
        self.connections = []

        # Создание интерфейса
        self.create_widgets()
        self.create_canvas()

        # Загрузка иконок устройств
        self.device_icons = {
            "server": "🔲", "switch": "⬛", "router": "⬜",
            "patch_panel": "🟦", "firewall": "🟥",
            "storage": "🟧", "ups": "🟨", "blank": "⬜"
        }

        # Тестовые данные
        self.load_sample_data()

    def create_widgets(self):
        """Создание элементов интерфейса"""
        # Основной фрейм
        main_frame = ttk.Frame(self.master)
        main_frame.pack(fill='both', expand=True, padx=5, pady=5)

        # Левая панель - управление
        left_panel = ttk.Frame(main_frame, width=300)
        left_panel.pack(side='left', fill='y', padx=(0, 5))
        left_panel.pack_propagate(False)

        # Правая панель - визуализация
        right_panel = ttk.Frame(main_frame)
        right_panel.pack(side='right', fill='both', expand=True)

        # Создание вкладок в левой панели
        notebook = ttk.Notebook(left_panel)
        notebook.pack(fill='both', expand=True)

        # Вкладка управления стойками
        self.create_rack_tab(notebook)

        # Вкладка управления устройствами
        self.create_device_tab(notebook)

        # Вкладка ВОЛС
        self.create_fiber_tab(notebook)

        # Вкладка маршрутизации
        self.create_routing_tab(notebook)

        # Кнопки управления в правой панели
        control_frame = ttk.Frame(right_panel)
        control_frame.pack(fill='x', pady=(0, 5))

        ttk.Button(control_frame, text="Обновить визуализацию",
                   command=self.draw_racks).pack(side='left', padx=2)
        ttk.Button(control_frame, text="Показать схему ВОЛС",
                   command=self.show_fiber_scheme).pack(side='left', padx=2)
        ttk.Button(control_frame, text="Экспорт в PNG",
                   command=self.export_to_png).pack(side='left', padx=2)
        ttk.Button(control_frame, text="Сохранить конфигурацию",
                   command=self.save_configuration).pack(side='left', padx=2)
        ttk.Button(control_frame, text="Загрузить конфигурацию",
                   command=self.load_configuration).pack(side='left', padx=2)

        # Область для графа сети
        self.graph_frame = ttk.Frame(right_panel)
        self.graph_frame.pack(fill='both', expand=True)

    def create_canvas(self):
        """Создание канваса для отрисовки стоек"""
        # Фрейм с прокруткой для канваса
        canvas_frame = ttk.Frame(self.graph_frame)
        canvas_frame.pack(fill='both', expand=True)

        # Горизонтальная прокрутка
        h_scrollbar = ttk.Scrollbar(canvas_frame, orient='horizontal')
        h_scrollbar.pack(side='bottom', fill='x')

        # Вертикальная прокрутка
        v_scrollbar = ttk.Scrollbar(canvas_frame, orient='vertical')
        v_scrollbar.pack(side='right', fill='y')

        # Канвас для отрисовки
        self.canvas = Canvas(canvas_frame,
                             bg='white',
                             xscrollcommand=h_scrollbar.set,
                             yscrollcommand=v_scrollbar.set)
        self.canvas.pack(side='left', fill='both', expand=True)

        h_scrollbar.config(command=self.canvas.xview)
        v_scrollbar.config(command=self.canvas.yview)

        # Область канваса
        self.canvas.config(scrollregion=(0, 0, 2000, 1200))

        # Привязка событий мыши
        self.canvas.bind("<ButtonPress-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        self.canvas.bind("<Button-4>", self.on_mouse_wheel_linux)
        self.canvas.bind("<Button-5>", self.on_mouse_wheel_linux)

        # Переменные для перетаскивания
        self.drag_data = {"x": 0, "y": 0, "item": None, "rack_id": None}

    def create_rack_tab(self, notebook):
        """Вкладка управления стойками"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Стойки")

        # Добавление стойки
        ttk.Label(frame, text="Добавить серверную стойку",
                  font=('Arial', 10, 'bold')).pack(pady=(5, 10))

        ttk.Label(frame, text="ID стойки:").pack(anchor='w', padx=5)
        self.rack_id_entry = ttk.Entry(frame, width=25)
        self.rack_id_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Название:").pack(anchor='w', padx=5)
        self.rack_name_entry = ttk.Entry(frame, width=25)
        self.rack_name_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Расположение:").pack(anchor='w', padx=5)
        self.rack_location_entry = ttk.Entry(frame, width=25)
        self.rack_location_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Высота (U):").pack(anchor='w', padx=5)
        self.rack_height_entry = ttk.Combobox(frame, values=['42', '36', '27', '22', '18'])
        self.rack_height_entry.set('42')
        self.rack_height_entry.pack(fill='x', padx=5, pady=(0, 10))

        ttk.Button(frame, text="Добавить стойку",
                   command=self.add_rack).pack(pady=5)

        # Список стоек
        ttk.Separator(frame, orient='horizontal').pack(fill='x', pady=10)
        ttk.Label(frame, text="Список стоек",
                  font=('Arial', 10, 'bold')).pack(pady=(5, 10))

        # Treeview для отображения стоек
        columns = ('ID', 'Название', 'Расположение', 'Устройств')
        self.rack_tree = ttk.Treeview(frame, columns=columns, show='headings', height=8)

        for col in columns:
            self.rack_tree.heading(col, text=col)
            self.rack_tree.column(col, width=70)

        self.rack_tree.pack(fill='both', expand=True, padx=5, pady=(0, 5))

        # Кнопки управления стойками
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill='x', pady=5)

        ttk.Button(btn_frame, text="Удалить",
                   command=self.delete_rack).pack(side='left', padx=2)
        ttk.Button(btn_frame, text="Редактировать",
                   command=self.edit_rack).pack(side='left', padx=2)
        ttk.Button(btn_frame, text="Очистить",
                   command=self.clear_rack).pack(side='left', padx=2)

    def create_device_tab(self, notebook):
        """Вкладка управления устройствами"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Устройства")

        # Выбор стойки
        ttk.Label(frame, text="Выберите стойку:").pack(anchor='w', padx=5, pady=(5, 0))
        self.device_rack_var = tk.StringVar()
        self.device_rack_combo = ttk.Combobox(frame, textvariable=self.device_rack_var, width=25)
        self.device_rack_combo.pack(fill='x', padx=5, pady=(0, 10))
        self.device_rack_combo.bind('<<ComboboxSelected>>', self.on_rack_selected)

        # Добавление устройства
        ttk.Label(frame, text="Добавить устройство",
                  font=('Arial', 10, 'bold')).pack(pady=(5, 10))

        ttk.Label(frame, text="Юнит (U):").pack(anchor='w', padx=5)
        self.unit_entry = ttk.Entry(frame, width=25)
        self.unit_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Название устройства:").pack(anchor='w', padx=5)
        self.device_name_entry = ttk.Entry(frame, width=25)
        self.device_name_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Тип устройства:").pack(anchor='w', padx=5)
        self.device_type_combo = ttk.Combobox(frame,
                                              values=['server', 'switch', 'router', 'patch_panel',
                                                      'firewall', 'storage', 'ups', 'blank'])
        self.device_type_combo.set('server')
        self.device_type_combo.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Порты (через запятую):").pack(anchor='w', padx=5)
        self.ports_entry = ttk.Entry(frame, width=25)
        self.ports_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Button(frame, text="Добавить устройство",
                   command=self.add_device).pack(pady=5)

        # Просмотр устройств в стойке
        ttk.Separator(frame, orient='horizontal').pack(fill='x', pady=10)
        ttk.Label(frame, text="Устройства в стойке",
                  font=('Arial', 10, 'bold')).pack(pady=(5, 10))

        self.device_text = tk.Text(frame, height=10, width=30)
        self.device_text.pack(fill='both', expand=True, padx=5, pady=(0, 5))

    def create_fiber_tab(self, notebook):
        """Вкладка управления ВОЛС"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="ВОЛС")

        # Добавление линии ВОЛС
        ttk.Label(frame, text="Добавить линию ВОЛС",
                  font=('Arial', 10, 'bold')).pack(pady=(5, 10))

        ttk.Label(frame, text="ID линии:").pack(anchor='w', padx=5)
        self.fiber_id_entry = ttk.Entry(frame, width=25)
        self.fiber_id_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Название:").pack(anchor='w', padx=5)
        self.fiber_name_entry = ttk.Entry(frame, width=25)
        self.fiber_name_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Тип волокна:").pack(anchor='w', padx=5)
        self.fiber_type_combo = ttk.Combobox(frame,
                                             values=['single_mode', 'multi_mode', 'G.652.D', 'G.657.A1'])
        self.fiber_type_combo.set('single_mode')
        self.fiber_type_combo.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Длина (м):").pack(anchor='w', padx=5)
        self.fiber_length_entry = ttk.Entry(frame, width=25)
        self.fiber_length_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Подключить к стойкам (через запятую):").pack(anchor='w', padx=5)
        self.fiber_racks_entry = ttk.Entry(frame, width=25)
        self.fiber_racks_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Button(frame, text="Добавить линию",
                   command=self.add_fiber_line).pack(pady=5)

        # Создание соединения
        ttk.Separator(frame, orient='horizontal').pack(fill='x', pady=10)
        ttk.Label(frame, text="Создать соединение",
                  font=('Arial', 10, 'bold')).pack(pady=(5, 10))

        ttk.Label(frame, text="От стойки:").pack(anchor='w', padx=5)
        self.from_rack_combo = ttk.Combobox(frame, width=25)
        self.from_rack_combo.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Юнит/Порт:").pack(anchor='w', padx=5)
        self.from_port_entry = ttk.Entry(frame, width=25)
        self.from_port_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="К стойке:").pack(anchor='w', padx=5)
        self.to_rack_combo = ttk.Combobox(frame, width=25)
        self.to_rack_combo.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Юнит/Порт:").pack(anchor='w', padx=5)
        self.to_port_entry = ttk.Entry(frame, width=25)
        self.to_port_entry.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="Через линию ВОЛС:").pack(anchor='w', padx=5)
        self.via_fiber_combo = ttk.Combobox(frame, width=25)
        self.via_fiber_combo.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Button(frame, text="Создать соединение",
                   command=self.create_connection).pack(pady=10)

        # Список линий ВОЛС
        ttk.Separator(frame, orient='horizontal').pack(fill='x', pady=10)
        ttk.Label(frame, text="Линии ВОЛС",
                  font=('Arial', 10, 'bold')).pack(pady=(5, 10))

        self.fiber_text = tk.Text(frame, height=8, width=30)
        self.fiber_text.pack(fill='both', expand=True, padx=5, pady=(0, 5))

    def create_routing_tab(self, notebook):
        """Вкладка маршрутизации"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Маршрутизация")

        # Расчет маршрута
        ttk.Label(frame, text="Расчет маршрута",
                  font=('Arial', 10, 'bold')).pack(pady=(5, 10))

        ttk.Label(frame, text="От стойки:").pack(anchor='w', padx=5)
        self.route_from_combo = ttk.Combobox(frame, width=25)
        self.route_from_combo.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Label(frame, text="К стойке:").pack(anchor='w', padx=5)
        self.route_to_combo = ttk.Combobox(frame, width=25)
        self.route_to_combo.pack(fill='x', padx=5, pady=(0, 5))

        ttk.Button(frame, text="Найти маршрут",
                   command=self.calculate_route).pack(pady=5)

        # Результаты маршрутизации
        ttk.Separator(frame, orient='horizontal').pack(fill='x', pady=10)
        ttk.Label(frame, text="Результат",
                  font=('Arial', 10, 'bold')).pack(pady=(5, 10))

        self.route_text = tk.Text(frame, height=12, width=30)
        self.route_text.pack(fill='both', expand=True, padx=5, pady=(0, 5))

        # Статистика
        ttk.Separator(frame, orient='horizontal').pack(fill='x', pady=10)
        ttk.Label(frame, text="Статистика",
                  font=('Arial', 10, 'bold')).pack(pady=(5, 10))

        self.stats_text = tk.Text(frame, height=6, width=30)
        self.stats_text.pack(fill='both', expand=True, padx=5, pady=(0, 5))

    def load_sample_data(self):
        """Загрузка тестовых данных"""
        # Создаем тестовые стойки
        rack1 = ServerRack(id="RACK-01", name="Основная стойка", location="ЦОД-1", height_u=42)
        rack1.add_device(10, "Core-Switch-01", "switch", ["Gi1/0/1", "Gi1/0/2", "Gi1/0/3", "Gi1/0/4"])
        rack1.add_device(11, "Router-01", "router", ["Gi0/0", "Gi0/1"])
        rack1.add_device(20, "Server-01", "server", ["eth0", "eth1"])
        rack1.add_device(21, "Server-02", "server", ["eth0", "eth1"])
        rack1.add_device(40, "Patch-Panel-01", "patch_panel", ["1", "2", "3", "4"])

        rack2 = ServerRack(id="RACK-02", name="Коммутационная", location="ЦОД-1", height_u=42)
        rack2.add_device(10, "Access-Switch-01", "switch", ["Gi1/0/1", "Gi1/0/2"])
        rack2.add_device(11, "Access-Switch-02", "switch", ["Gi1/0/1", "Gi1/0/2"])
        rack2.add_device(40, "Patch-Panel-02", "patch_panel", ["1", "2"])

        rack3 = ServerRack(id="RACK-03", name="Хранилище", location="ЦОД-2", height_u=36)
        rack3.add_device(10, "SAN-Switch-01", "switch", ["1", "2"])
        rack3.add_device(12, "Storage-01", "storage", ["fc0", "fc1"])
        rack3.add_device(13, "Storage-02", "storage", ["fc0", "fc1"])

        self.racks = {
            "RACK-01": rack1,
            "RACK-02": rack2,
            "RACK-03": rack3
        }

        # Создаем тестовые линии ВОЛС
        fiber1 = FiberLine(id="FIBER-01", name="Магистраль ЦОД1-ЦОД2",
                           type="single_mode", length=150.5,
                           connected_to=["RACK-01", "RACK-03"])

        fiber2 = FiberLine(id="FIBER-02", name="Внутренняя коммутация",
                           type="multi_mode", length=25.0,
                           connected_to=["RACK-01", "RACK-02"])

        self.fiber_lines = {
            "FIBER-01": fiber1,
            "FIBER-02": fiber2
        }

        # Тестовые соединения
        self.connections = [
            ("RACK-01:40:1", "RACK-02:40:1", "FIBER-02"),
            ("RACK-01:40:2", "RACK-03:40:1", "FIBER-01")
        ]

        # Позиции для визуализации
        self.rack_positions = {
            "RACK-01": (100, 100),
            "RACK-02": (400, 100),
            "RACK-03": (700, 300)
        }

        # Обновляем интерфейс
        self.update_rack_list()
        self.update_device_rack_combo()
        self.update_fiber_list()
        self.update_connection_combos()
        self.update_stats()
        self.draw_racks()

    def add_rack(self):
        """Добавить серверную стойку"""
        rack_id = self.rack_id_entry.get().strip()
        name = self.rack_name_entry.get().strip() or f"Стойка {rack_id}"
        location = self.rack_location_entry.get().strip() or "Не указано"
        try:
            height = int(self.rack_height_entry.get())
        except ValueError:
            height = 42

        if not rack_id:
            messagebox.showerror("Ошибка", "Введите ID стойки")
            return

        if rack_id in self.racks:
            messagebox.showerror("Ошибка", "Стойка с таким ID уже существует")
            return

        # Создаем новую стойку
        rack = ServerRack(id=rack_id, name=name, location=location, height_u=height)
        self.racks[rack_id] = rack

        # Автоматически размещаем на канвасе
        x = 100 + (len(self.racks) - 1) * 350
        y = 100 + ((len(self.racks) - 1) % 3) * 250
        self.rack_positions[rack_id] = (x, y)

        # Очищаем поля
        self.rack_id_entry.delete(0, 'end')
        self.rack_name_entry.delete(0, 'end')
        self.rack_location_entry.delete(0, 'end')
        self.rack_height_entry.set('42')

        # Обновляем интерфейс
        self.update_rack_list()
        self.update_device_rack_combo()
        self.update_connection_combos()
        self.draw_racks()
        messagebox.showinfo("Успех", f"Стойка {rack_id} добавлена")

    def delete_rack(self):
        """Удалить выбранную стойку"""
        selection = self.rack_tree.selection()
        if not selection:
            messagebox.showerror("Ошибка", "Выберите стойку для удаления")
            return

        item = selection[0]
        rack_id = self.rack_tree.item(item, 'values')[0]

        if messagebox.askyesno("Подтверждение", f"Удалить стойку {rack_id}?"):
            del self.racks[rack_id]
            if rack_id in self.rack_positions:
                del self.rack_positions[rack_id]

            # Удаляем связанные соединения
            self.connections = [conn for conn in self.connections
                                if rack_id not in conn[0] and rack_id not in conn[1]]

            # Удаляем из линий ВОЛС
            for fiber in self.fiber_lines.values():
                if rack_id in fiber.connected_to:
                    fiber.connected_to.remove(rack_id)

            self.update_rack_list()
            self.update_device_rack_combo()
            self.update_connection_combos()
            self.update_fiber_list()
            self.draw_racks()
            messagebox.showinfo("Успех", f"Стойка {rack_id} удалена")

    def edit_rack(self):
        """Редактировать стойку"""
        selection = self.rack_tree.selection()
        if not selection:
            messagebox.showerror("Ошибка", "Выберите стойку для редактирования")
            return

        item = selection[0]
        rack_id = self.rack_tree.item(item, 'values')[0]

        # Открываем окно редактирования
        self.open_rack_editor(rack_id)

    def open_rack_editor(self, rack_id):
        """Окно редактирования стойки"""
        if rack_id not in self.racks:
            return

        rack = self.racks[rack_id]
        editor = tk.Toplevel(self.master)
        editor.title(f"Редактирование стойки {rack_id}")
        editor.geometry("500x600")

        # Заголовок
        ttk.Label(editor, text=f"Стойка: {rack.name}",
                  font=('Arial', 12, 'bold')).pack(pady=10)

        # Форма редактирования
        frame = ttk.Frame(editor)
        frame.pack(fill='both', expand=True, padx=20, pady=10)

        ttk.Label(frame, text="Название:").grid(row=0, column=0, sticky='w', pady=5)
        name_entry = ttk.Entry(frame, width=30)
        name_entry.insert(0, rack.name)
        name_entry.grid(row=0, column=1, pady=5)

        ttk.Label(frame, text="Расположение:").grid(row=1, column=0, sticky='w', pady=5)
        location_entry = ttk.Entry(frame, width=30)
        location_entry.insert(0, rack.location)
        location_entry.grid(row=1, column=1, pady=5)

        ttk.Label(frame, text="Высота (U):").grid(row=2, column=0, sticky='w', pady=5)
        height_combo = ttk.Combobox(frame, values=['42', '36', '27', '22', '18'])
        height_combo.set(str(rack.height_u))
        height_combo.grid(row=2, column=1, pady=5)

        # Список устройств в стойке
        ttk.Label(frame, text="Устройства:",
                  font=('Arial', 10, 'bold')).grid(row=3, column=0, columnspan=2, pady=10)

        # Treeview для устройств
        columns = ('Юнит', 'Устройство', 'Тип', 'Порты')
        device_tree = ttk.Treeview(frame, columns=columns, show='headings', height=10)

        for col in columns:
            device_tree.heading(col, text=col)
            device_tree.column(col, width=80)

        device_tree.grid(row=4, column=0, columnspan=2, sticky='nsew', pady=5)

        # Заполняем устройства
        for unit_num, unit in sorted(rack.units.items()):
            ports = ', '.join(unit.ports[:3]) + ('...' if len(unit.ports) > 3 else '')
            device_tree.insert('', 'end', values=(unit_num, unit.device_name,
                                                  unit.device_type, ports))

        # Кнопки
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=10)

        def save_changes():
            rack.name = name_entry.get()
            rack.location = location_entry.get()
            try:
                new_height = int(height_combo.get())
                if new_height < rack.height_u:
                    # Удаляем устройства вне новой высоты
                    units_to_remove = [u for u in rack.units.keys() if u > new_height]
                    for u in units_to_remove:
                        del rack.units[u]
                rack.height_u = new_height
            except ValueError:
                pass

            self.update_rack_list()
            self.draw_racks()
            editor.destroy()
            messagebox.showinfo("Успех", "Изменения сохранены")

        ttk.Button(btn_frame, text="Сохранить", command=save_changes).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Отмена", command=editor.destroy).pack(side='left', padx=5)

    def clear_rack(self):
        """Очистить стойку (удалить все устройства)"""
        selection = self.rack_tree.selection()
        if not selection:
            messagebox.showerror("Ошибка", "Выберите стойку")
            return

        item = selection[0]
        rack_id = self.rack_tree.item(item, 'values')[0]

        if messagebox.askyesno("Подтверждение", f"Очистить стойку {rack_id}? Все устройства будут удалены!"):
            self.racks[rack_id].units = {}
            self.draw_racks()
            self.show_devices_in_rack(rack_id)
            messagebox.showinfo("Успех", f"Стойка {rack_id} очищена")

    def on_rack_selected(self, event):
        """При выборе стойки обновляем список устройств"""
        rack_id = self.device_rack_var.get()
        if rack_id in self.racks:
            self.show_devices_in_rack(rack_id)

    def show_devices_in_rack(self, rack_id):
        """Показать устройства в выбранной стойке"""
        if rack_id not in self.racks:
            return

        rack = self.racks[rack_id]
        self.device_text.delete(1.0, 'end')

        text = f"Стойка: {rack.name} ({rack_id})\n"
        text += f"Расположение: {rack.location}\n"
        text += f"Высота: {rack.height_u}U\n"
        text += "-" * 40 + "\n\n"

        # Сортируем юниты по номеру
        for unit_num in sorted(rack.units.keys()):
            unit = rack.units[unit_num]
            icon = self.device_icons.get(unit.device_type, "❓")
            text += f"U{unit_num:2d}: {icon} {unit.device_name} ({unit.device_type})\n"
            if unit.ports:
                text += f"     Порты: {', '.join(unit.ports)}\n"
            if unit.connections:
                text += f"     Соединения:\n"
                for port, conn in unit.connections.items():
                    text += f"        {port} -> {conn}\n"
            text += "\n"

        # Показываем свободные юниты
        occupied = set(rack.units.keys())
        free_units = [u for u in range(1, rack.height_u + 1) if u not in occupied]
        if free_units:
            text += f"\nСвободные юниты: {', '.join(map(str, free_units))}\n"

        self.device_text.insert(1.0, text)

    def add_device(self):
        """Добавить устройство в стойку"""
        rack_id = self.device_rack_var.get()
        if not rack_id or rack_id not in self.racks:
            messagebox.showerror("Ошибка", "Выберите стойку")
            return

        try:
            unit_num = int(self.unit_entry.get().strip())
        except ValueError:
            messagebox.showerror("Ошибка", "Введите корректный номер юнита")
            return

        device_name = self.device_name_entry.get().strip()
        device_type = self.device_type_combo.get()

        if not device_name:
            messagebox.showerror("Ошибка", "Введите название устройства")
            return

        # Получаем список портов
        ports_text = self.ports_entry.get().strip()
        ports = [p.strip() for p in ports_text.split(',')] if ports_text else []

        # Добавляем устройство
        rack = self.racks[rack_id]
        success = rack.add_device(unit_num, device_name, device_type, ports)

        if success:
            # Очищаем поля
            self.unit_entry.delete(0, 'end')
            self.device_name_entry.delete(0, 'end')
            self.ports_entry.delete(0, 'end')
            self.device_type_combo.set('server')
            # Обновляем отображение устройств
            self.show_devices_in_rack(rack_id)
            self.draw_racks()
            messagebox.showinfo("Успех", f"Устройство добавлено в U{unit_num}")
        else:
            messagebox.showerror("Ошибка",
                                 f"Невозможно добавить устройство в U{unit_num}. Юнит занят или вне диапазона стойки.")

    def add_fiber_line(self):
        """Добавить линию ВОЛС"""
        fiber_id = self.fiber_id_entry.get().strip()
        name = self.fiber_name_entry.get().strip() or f"Линия {fiber_id}"
        fiber_type = self.fiber_type_combo.get()

        try:
            length = float(self.fiber_length_entry.get().strip() or 0.0)
        except ValueError:
            length = 0.0

        racks_text = self.fiber_racks_entry.get().strip()
        connected_racks = [r.strip() for r in racks_text.split(',')] if racks_text else []

        if not fiber_id:
            messagebox.showerror("Ошибка", "Введите ID линии ВОЛС")
            return

        if fiber_id in self.fiber_lines:
            messagebox.showerror("Ошибка", "Линия ВОЛС с таким ID уже существует")
            return

        # Создаем новую линию
        fiber = FiberLine(
            id=fiber_id,
            name=name,
            type=fiber_type,
            length=length,
            connected_to=connected_racks
        )
        self.fiber_lines[fiber_id] = fiber

        # Обновляем интерфейс
        self.fiber_id_entry.delete(0, 'end')
        self.fiber_name_entry.delete(0, 'end')
        self.fiber_length_entry.delete(0, 'end')
        self.fiber_racks_entry.delete(0, 'end')

        self.update_fiber_list()
        self.update_connection_combos()
        messagebox.showinfo("Успех", f"Линия ВОЛС {fiber_id} добавлена")

    def create_connection(self):
        """Создать соединение между устройствами через ВОЛС"""
        from_rack = self.from_rack_combo.get().strip()
        from_port = self.from_port_entry.get().strip()
        to_rack = self.to_rack_combo.get().strip()
        to_port = self.to_port_entry.get().strip()
        via_fiber = self.via_fiber_combo.get().strip()

        if not all([from_rack, from_port, to_rack, to_port, via_fiber]):
            messagebox.showerror("Ошибка", "Заполните все поля для создания соединения")
            return

        if from_rack not in self.racks or to_rack not in self.racks:
            messagebox.showerror("Ошибка", "Выбраны некорректные стойки")
            return

        if via_fiber not in self.fiber_lines:
            messagebox.showerror("Ошибка", "Выбрана некорректная линия ВОЛС")
            return

        # Парсим юнит и порт для источника
        try:
            from_unit_str, from_port_name = from_port.split(':')
            from_unit = int(from_unit_str)
        except ValueError:
            messagebox.showerror("Ошибка", "Неверный формат 'Юнит/Порт' для источника (должно быть: 10:Gi1/0/1)")
            return

        # Парсим юнит и порт для назначения
        try:
            to_unit_str, to_port_name = to_port.split(':')
            to_unit = int(to_unit_str)
        except ValueError:
            messagebox.showerror("Ошибка", "Неверный формат 'Юнит/Порт' для назначения (должно быть: 10:Gi1/0/1)")
            return

        # Проверяем существование устройств и портов
        if from_unit not in self.racks[from_rack].units:
            messagebox.showerror("Ошибка", f"В стойке {from_rack} нет устройства в юните {from_unit}")
            return

        if to_unit not in self.racks[to_rack].units:
            messagebox.showerror("Ошибка", f"В стойке {to_rack} нет устройства в юните {to_unit}")
            return

        # Добавляем соединение
        self.racks[from_rack].add_connection(from_unit, from_port_name, to_rack, to_unit, to_port_name)

        # Добавляем в общий список соединений
        conn_id = f"{from_rack}:{from_unit}:{from_port_name}"
        self.connections.append((conn_id, f"{to_rack}:{to_unit}:{to_port_name}", via_fiber))

        # Обновляем интерфейс
        self.update_connection_combos()
        self.draw_racks()
        messagebox.showinfo("Успех", f"Соединение создано через {via_fiber}")

    def calculate_route(self):
        """Рассчитать маршрут между стойками"""
        from_rack = self.route_from_combo.get().strip()
        to_rack = self.route_to_combo.get().strip()

        if not from_rack or not to_rack:
            messagebox.showerror("Ошибка", "Выберите стойки для маршрутизации")
            return

        if from_rack == to_rack:
            self.route_text.delete(1.0, 'end')
            self.route_text.insert(1.0, f"Стойки совпадают. Маршрут не требуется.\n")
            return

        # Создаем граф топологии
        G = nx.Graph()

        # Добавляем стойки как узлы
        for rack_id in self.racks.keys():
            G.add_node(rack_id)

        # Добавляем соединения через ВОЛС как ребра
        for conn in self.connections:
            from_info = conn[0].split(':')
            to_info = conn[1].split(':')
            from_rack_id = from_info[0]
            to_rack_id = to_info[0]
            fiber_id = conn[2]

            # Используем длину ВОЛС как вес ребра
            weight = self.fiber_lines[fiber_id].length if fiber_id in self.fiber_lines else 1.0
            G.add_edge(from_rack_id, to_rack_id, weight=weight, fiber=fiber_id)

        try:
            # Находим кратчайший путь
            path = nx.shortest_path(G, source=from_rack, target=to_rack, weight='weight')
            path_length = nx.shortest_path_length(G, source=from_rack, target=to_rack, weight='weight')

            # Формируем результат
            result = f"Маршрут от {from_rack} до {to_rack}:\n\n"
            result += " -> ".join(path) + "\n\n"
            result += f"Длина маршрута: {path_length:.1f} м\n"
            result += f"Количество переходов: {len(path) - 1}\n\n"
            result += "Детали маршрута:\n"

            for i in range(len(path) - 1):
                edge_data = G.get_edge_data(path[i], path[i + 1])
                fiber_id = edge_data.get('fiber', 'N/A')
                fiber_name = self.fiber_lines[fiber_id].name if fiber_id in self.fiber_lines else fiber_id
                result += f"{path[i]} --[{fiber_name}]--> {path[i + 1]}\n"

            self.route_text.delete(1.0, 'end')
            self.route_text.insert(1.0, result)

        except nx.NetworkXNoPath:
            self.route_text.delete(1.0, 'end')
            self.route_text.insert(1.0, f"Маршрут между {from_rack} и {to_rack} не найден.\nПроверьте соединения ВОЛС.")
        except Exception as e:
            self.route_text.delete(1.0, 'end')
            self.route_text.insert(1.0, f"Ошибка при расчете маршрута: {str(e)}")

    def draw_racks(self):
        """Отрисовать серверные стойки на канвасе"""
        self.canvas.delete("all")

        # Масштаб и размеры
        RACK_WIDTH = 120
        RACK_HEIGHT_PER_U = 15
        RACK_PADDING = 20

        # Отрисовка каждой стойки
        for rack_id, (x, y) in self.rack_positions.items():
            if rack_id not in self.racks:
                continue

            rack = self.racks[rack_id]
            rack_height_px = rack.height_u * RACK_HEIGHT_PER_U

            # Основной прямоугольник стойки
            self.canvas.create_rectangle(
                x, y,
                x + RACK_WIDTH, y + rack_height_px,
                fill="#e0e0e0", outline="#333", width=2
            )

            # Заголовок стойки
            self.canvas.create_text(
                x + RACK_WIDTH / 2, y - 15,
                text=f"{rack.name}\n({rack_id})",
                font=('Arial', 9, 'bold'),
                fill="#0066cc"
            )

            # Расположение
            self.canvas.create_text(
                x + RACK_WIDTH / 2, y + rack_height_px + 15,
                text=rack.location,
                font=('Arial', 8),
                fill="#666"
            )

            # Отрисовка устройств в стойке
            for unit_num, unit in rack.units.items():
                # Позиция юнита (снизу вверх, т.к. стойки обычно нумеруются снизу)
                unit_y = y + rack_height_px - (unit_num * RACK_HEIGHT_PER_U)
                unit_height = RACK_HEIGHT_PER_U

                # Цвет в зависимости от типа устройства
                color_map = {
                    "server": "#a0d0ff",
                    "switch": "#a0ffa0",
                    "router": "#ffa0a0",
                    "patch_panel": "#ffd0a0",
                    "firewall": "#ffb0b0",
                    "storage": "#e0a0ff",
                    "ups": "#ffffa0",
                    "blank": "#d0d0d0"
                }
                fill_color = color_map.get(unit.device_type, "#f0f0f0")

                # Прямоугольник устройства
                self.canvas.create_rectangle(
                    x + 5, unit_y + 2,
                    x + RACK_WIDTH - 5, unit_y + unit_height - 2,
                    fill=fill_color, outline="#555", width=1
                )

                # Номер юнита
                self.canvas.create_text(
                    x + 12, unit_y + unit_height / 2,
                    text=f"U{unit_num}",
                    font=('Arial', 7),
                    fill="#333"
                )

                # Название устройства (с иконкой)
                icon = self.device_icons.get(unit.device_type, "❓")
                device_text = f"{icon} {unit.device_name}"
                self.canvas.create_text(
                    x + RACK_WIDTH / 2, unit_y + unit_height / 2,
                    text=device_text,
                    font=('Arial', 8),
                    fill="#000"
                )

                # Количество портов
                if unit.ports:
                    port_text = f"{len(unit.ports)}p"
                    self.canvas.create_text(
                        x + RACK_WIDTH - 15, unit_y + unit_height / 2,
                        text=port_text,
                        font=('Arial', 7),
                        fill="#555"
                    )

            # Добавляем хендлер для перетаскивания стойки
            self.canvas.create_oval(
                x - 8, y - 8, x + 8, y + 8,
                fill="red", outline="darkred", tags=(f"drag_{rack_id}",)
            )
            self.canvas.tag_bind(f"drag_{rack_id}", "<ButtonPress-1>",
                                 lambda e, rid=rack_id: self.start_drag(e, rid))

        # Отрисовка соединений между стойками
        for conn in self.connections:
            from_info = conn[0].split(':')
            to_info = conn[1].split(':')
            fiber_id = conn[2]

            from_rack_id = from_info[0]
            from_unit = int(from_info[1])
            to_rack_id = to_info[0]
            to_unit = int(to_info[1])

            if from_rack_id not in self.rack_positions or to_rack_id not in self.rack_positions:
                continue

            # Получаем позиции стоек
            x1, y1 = self.rack_positions[from_rack_id]
            x2, y2 = self.rack_positions[to_rack_id]

            # Рассчитываем точки подключения (середина стойки по горизонтали, высота юнита)
            rack1 = self.racks[from_rack_id]
            rack2 = self.racks[to_rack_id]
            rack1_height_px = rack1.height_u * RACK_HEIGHT_PER_U
            rack2_height_px = rack2.height_u * RACK_HEIGHT_PER_U

            # Позиция порта на стойке 1 (справа)
            px1 = x1 + RACK_WIDTH
            py1 = y1 + rack1_height_px - (from_unit * RACK_HEIGHT_PER_U) + RACK_HEIGHT_PER_U / 2

            # Позиция порта на стойке 2 (слева)
            px2 = x2
            py2 = y2 + rack2_height_px - (to_unit * RACK_HEIGHT_PER_U) + RACK_HEIGHT_PER_U / 2

            # Цвет линии в зависимости от типа ВОЛС
            fiber = self.fiber_lines.get(fiber_id)
            if fiber:
                if fiber.type == "single_mode":
                    line_color = "#0000ff"  # Синий для одномодового
                elif fiber.type == "multi_mode":
                    line_color = "#ff0000"  # Красный для многомодового
                else:
                    line_color = "#00aa00"  # Зеленый для других типов
            else:
                line_color = "#888888"

            # Рисуем соединение с изгибом для лучшей видимости
            mid_x = (px1 + px2) / 2
            self.canvas.create_line(
                px1, py1,
                mid_x, py1,
                mid_x, py2,
                px2, py2,
                fill=line_color, width=2, smooth=True,
                arrow=tk.LAST, arrowshape=(8, 10, 3)
            )

            # Подпись линии ВОЛС
            if fiber:
                label = f"{fiber.name} ({fiber.length}m)"
                self.canvas.create_text(
                    mid_x, (py1 + py2) / 2 - 15,
                    text=label,
                    font=('Arial', 8),
                    fill=line_color,
                    tags=("fiber_label",)
                )

        # Обновляем размеры скролла
        self.canvas.config(scrollregion=self.canvas.bbox("all"))

    def show_fiber_scheme(self):
        """Показать схему ВОЛС в отдельном окне"""
        # Создаем новое окно
        fiber_window = tk.Toplevel(self.master)
        fiber_window.title("Схема ВОЛС")
        fiber_window.geometry("800x600")

        # Создаем фигуру matplotlib
        fig, ax = plt.subplots(figsize=(10, 8))

        # Создаем граф для ВОЛС
        G = nx.Graph()

        # Добавляем стойки как узлы
        for rack_id, rack in self.racks.items():
            G.add_node(rack_id, label=f"{rack.name}\n({rack_id})", type='rack')

        # Добавляем линии ВОЛС как ребра
        for fiber_id, fiber in self.fiber_lines.items():
            if len(fiber.connected_to) >= 2:
                # Соединяем первые две стойки в списке
                G.add_edge(
                    fiber.connected_to[0],
                    fiber.connected_to[1],
                    label=fiber.name,
                    length=fiber.length,
                    type=fiber.type
                )

        # Расположение узлов
        pos = nx.spring_layout(G, seed=42)

        # Рисуем узлы
        rack_nodes = [n for n, attr in G.nodes(data=True) if attr.get('type') == 'rack']
        nx.draw_networkx_nodes(G, pos, nodelist=rack_nodes, node_size=1500, node_color='#90c0ff', ax=ax)

        # Рисуем метки узлов
        node_labels = {n: attr['label'] for n, attr in G.nodes(data=True)}
        nx.draw_networkx_labels(G, pos, labels=node_labels, font_size=9, ax=ax)

        # Рисуем ребра
        edge_colors = []
        edge_styles = []
        for u, v, attr in G.edges(data=True):
            if attr.get('type') == 'single_mode':
                edge_colors.append('#0000ff')
                edge_styles.append('solid')
            elif attr.get('type') == 'multi_mode':
                edge_colors.append('#ff0000')
                edge_styles.append('dashed')
            else:
                edge_colors.append('#00aa00')
                edge_styles.append('dotted')

        nx.draw_networkx_edges(G, pos, edge_color=edge_colors, style=edge_styles, width=2, ax=ax)

        # Рисуем метки ребер
        edge_labels = {(u, v): f"{attr['label']}\n({attr['length']}m)"
                       for u, v, attr in G.edges(data=True)}
        nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels, font_size=8, ax=ax)

        ax.set_title("Топология ВОЛС", fontsize=16, pad=20)
        ax.axis('off')

        # Встраиваем в окно Tkinter
        canvas = FigureCanvasTkAgg(fig, master=fiber_window)
        canvas.draw()
        canvas.get_tk_widget().pack(fill='both', expand=True)

        # Кнопка закрытия
        ttk.Button(fiber_window, text="Закрыть",
                   command=fiber_window.destroy).pack(pady=10)

    def export_to_png(self):
        """Экспорт визуализации в PNG файл"""
        try:
            from PIL import ImageGrab
        except ImportError:
            messagebox.showerror("Ошибка", "Для экспорта требуется библиотека Pillow (pip install Pillow)")
            return

        # Создаем временную фигуру для экспорта
        fig, ax = plt.subplots(figsize=(20, 15))
        ax.set_xlim(0, 2000)
        ax.set_ylim(0, 1200)
        ax.invert_yaxis()
        ax.set_aspect('equal')
        ax.axis('off')

        # Рисуем стойки
        RACK_WIDTH = 120
        RACK_HEIGHT_PER_U = 15

        for rack_id, (x, y) in self.rack_positions.items():
            if rack_id not in self.racks:
                continue

            rack = self.racks[rack_id]
            rack_height_px = rack.height_u * RACK_HEIGHT_PER_U

            # Основной прямоугольник стойки
            rect = plt.Rectangle((x, y), RACK_WIDTH, rack_height_px,
                                 facecolor='#e0e0e0', edgecolor='#333', linewidth=2)
            ax.add_patch(rect)

            # Заголовок стойки
            ax.text(x + RACK_WIDTH / 2, y - 20,
                    f"{rack.name} ({rack_id})",
                    ha='center', va='bottom', fontsize=10, fontweight='bold', color='#0066cc')

            # Расположение
            ax.text(x + RACK_WIDTH / 2, y + rack_height_px + 10,
                    rack.location,
                    ha='center', va='top', fontsize=8, color='#666')

            # Устройства
            for unit_num, unit in rack.units.items():
                unit_y = y + rack_height_px - (unit_num * RACK_HEIGHT_PER_U)
                unit_height = RACK_HEIGHT_PER_U

                color_map = {
                    "server": "#a0d0ff",
                    "switch": "#a0ffa0",
                    "router": "#ffa0a0",
                    "patch_panel": "#ffd0a0",
                    "firewall": "#ffb0b0",
                    "storage": "#e0a0ff",
                    "ups": "#ffffa0",
                    "blank": "#d0d0d0"
                }
                fill_color = color_map.get(unit.device_type, "#f0f0f0")

                # Прямоугольник устройства
                dev_rect = plt.Rectangle((x + 5, unit_y + 2),
                                         RACK_WIDTH - 10, unit_height - 4,
                                         facecolor=fill_color, edgecolor='#555', linewidth=0.5)
                ax.add_patch(dev_rect)

                # Номер юнита
                ax.text(x + 12, unit_y + unit_height / 2,
                        f"U{unit_num}",
                        ha='center', va='center', fontsize=6, color='#333')

                # Название устройства
                icon = self.device_icons.get(unit.device_type, "?")
                ax.text(x + RACK_WIDTH / 2, unit_y + unit_height / 2,
                        f"{icon} {unit.device_name}",
                        ha='center', va='center', fontsize=7)

        # Соединения
        for conn in self.connections:
            from_info = conn[0].split(':')
            to_info = conn[1].split(':')
            fiber_id = conn[2]

            from_rack_id = from_info[0]
            from_unit = int(from_info[1])
            to_rack_id = to_info[0]
            to_unit = int(to_info[1])

            if from_rack_id not in self.rack_positions or to_rack_id not in self.rack_positions:
                continue

            x1, y1 = self.rack_positions[from_rack_id]
            x2, y2 = self.rack_positions[to_rack_id]

            rack1 = self.racks[from_rack_id]
            rack2 = self.racks[to_rack_id]
            rack1_height_px = rack1.height_u * RACK_HEIGHT_PER_U
            rack2_height_px = rack2.height_u * RACK_HEIGHT_PER_U

            px1 = x1 + RACK_WIDTH
            py1 = y1 + rack1_height_px - (from_unit * RACK_HEIGHT_PER_U) + RACK_HEIGHT_PER_U / 2
            px2 = x2
            py2 = y2 + rack2_height_px - (to_unit * RACK_HEIGHT_PER_U) + RACK_HEIGHT_PER_U / 2

            fiber = self.fiber_lines.get(fiber_id)
            if fiber:
                if fiber.type == "single_mode":
                    line_color = "#0000ff"
                elif fiber.type == "multi_mode":
                    line_color = "#ff0000"
                else:
                    line_color = "#00aa00"
            else:
                line_color = "#888888"

            # Линия с изгибом
            mid_x = (px1 + px2) / 2
            ax.plot([px1, mid_x, mid_x, px2], [py1, py1, py2, py2],
                    color=line_color, linewidth=2, linestyle='-')

            if fiber:
                ax.text(mid_x, (py1 + py2) / 2 - 15,
                        f"{fiber.name} ({fiber.length}m)",
                        ha='center', fontsize=7, color=line_color)

        # Сохраняем в файл
        filename = f"rack_visualization_{int(time.time())}.png"
        fig.savefig(filename, dpi=150, bbox_inches='tight', facecolor='white')
        plt.close(fig)

        messagebox.showinfo("Экспорт завершен", f"Визуализация сохранена в файл:\n{os.path.abspath(filename)}")

    def save_configuration(self):
        """Сохранить конфигурацию в JSON файл"""
        # Подготовка данных для сохранения
        config = {
            "racks": {},
            "fiber_lines": {},
            "connections": self.connections,
            "rack_positions": self.rack_positions
        }

        # Сохраняем стойки
        for rack_id, rack in self.racks.items():
            rack_dict = asdict(rack)
            # Преобразуем units в serializable формат
            rack_dict['units'] = {
                str(k): asdict(v) for k, v in rack.units.items()
            }
            config['racks'][rack_id] = rack_dict

        # Сохраняем линии ВОЛС
        for fiber_id, fiber in self.fiber_lines.items():
            config['fiber_lines'][fiber_id] = asdict(fiber)

        # Диалог сохранения файла
        filename = tk.filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Сохранить конфигурацию"
        )

        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(config, f, ensure_ascii=False, indent=2)
                messagebox.showinfo("Успех", f"Конфигурация сохранена в:\n{filename}")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось сохранить файл:\n{str(e)}")

    def load_configuration(self):
        """Загрузить конфигурацию из JSON файла"""
        # Диалог выбора файла
        filename = tk.filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Загрузить конфигурацию"
        )

        if not filename:
            return

        try:
            with open(filename, 'r', encoding='utf-8') as f:
                config = json.load(f)

            # Загружаем стойки
            self.racks = {}
            for rack_id, rack_data in config.get('racks', {}).items():
                # Восстанавливаем units
                units_data = rack_data.pop('units', {})
                rack = ServerRack(**rack_data)
                rack.units = {
                    int(k): RackUnit(**v) for k, v in units_data.items()
                }
                self.racks[rack_id] = rack

            # Загружаем линии ВОЛС
            self.fiber_lines = {}
            for fiber_id, fiber_data in config.get('fiber_lines', {}).items():
                self.fiber_lines[fiber_id] = FiberLine(**fiber_data)

            # Загружаем соединения и позиции
            self.connections = config.get('connections', [])
            self.rack_positions = config.get('rack_positions', {})

            # Обновляем интерфейс
            self.update_rack_list()
            self.update_device_rack_combo()
            self.update_fiber_list()
            self.update_connection_combos()
            self.update_stats()
            self.draw_racks()

            messagebox.showinfo("Успех", f"Конфигурация загружена из:\n{filename}")

        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить файл:\n{str(e)}")

    def update_rack_list(self):
        """Обновить список стоек в Treeview"""
        # Очищаем текущий список
        for item in self.rack_tree.get_children():
            self.rack_tree.delete(item)

        # Заполняем данными
        for rack_id, rack in self.racks.items():
            device_count = len(rack.units)
            self.rack_tree.insert('', 'end', values=(
                rack_id,
                rack.name,
                rack.location,
                device_count
            ))

    def update_device_rack_combo(self):
        """Обновить комбобокс выбора стойки для устройств"""
        rack_ids = list(self.racks.keys())
        self.device_rack_combo['values'] = rack_ids
        if rack_ids and not self.device_rack_var.get():
            self.device_rack_var.set(rack_ids[0])
            self.show_devices_in_rack(rack_ids[0])

    def update_fiber_list(self):
        """Обновить список линий ВОЛС"""
        self.fiber_text.delete(1.0, 'end')

        if not self.fiber_lines:
            self.fiber_text.insert(1.0, "Нет линий ВОЛС")
            return

        text = "Линии ВОЛС:\n" + "=" * 40 + "\n\n"
        for fiber_id, fiber in self.fiber_lines.items():
            text += f"ID: {fiber_id}\n"
            text += f"Название: {fiber.name}\n"
            text += f"Тип: {fiber.type}\n"
            text += f"Длина: {fiber.length} м\n"
            text += f"Статус: {fiber.status}\n"
            text += f"Подключено к: {', '.join(fiber.connected_to) if fiber.connected_to else 'нет'}\n"
            text += "-" * 40 + "\n\n"

        self.fiber_text.insert(1.0, text)

    def update_connection_combos(self):
        """Обновить комбобоксы для создания соединений"""
        rack_ids = list(self.racks.keys())
        fiber_ids = list(self.fiber_lines.keys())

        self.from_rack_combo['values'] = rack_ids
        self.to_rack_combo['values'] = rack_ids
        self.via_fiber_combo['values'] = fiber_ids
        self.route_from_combo['values'] = rack_ids
        self.route_to_combo['values'] = rack_ids

        if rack_ids:
            if not self.from_rack_combo.get():
                self.from_rack_combo.set(rack_ids[0] if rack_ids else "")
            if not self.to_rack_combo.get():
                self.to_rack_combo.set(rack_ids[-1] if len(rack_ids) > 1 else rack_ids[0])

        if fiber_ids and not self.via_fiber_combo.get():
            self.via_fiber_combo.set(fiber_ids[0])

    def update_stats(self):
        """Обновить статистику"""
        total_racks = len(self.racks)
        total_devices = sum(len(rack.units) for rack in self.racks.values())
        total_fibers = len(self.fiber_lines)
        total_connections = len(self.connections)

        # Расчет использования юнитов
        total_units = sum(rack.height_u for rack in self.racks.values())
        used_units = sum(len(rack.units) for rack in self.racks.values())
        utilization = (used_units / total_units * 100) if total_units > 0 else 0

        stats = f"Всего стоек: {total_racks}\n"
        stats += f"Всего устройств: {total_devices}\n"
        stats += f"Использование юнитов: {used_units}/{total_units} ({utilization:.1f}%)\n"
        stats += f"Линий ВОЛС: {total_fibers}\n"
        stats += f"Соединений: {total_connections}\n"

        self.stats_text.delete(1.0, 'end')
        self.stats_text.insert(1.0, stats)

    # Обработчики событий канваса
    def start_drag(self, event, rack_id):
        """Начало перетаскивания стойки"""
        self.drag_data["item"] = self.canvas.find_closest(event.x, event.y)[0]
        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y
        self.drag_data["rack_id"] = rack_id

    def on_canvas_click(self, event):
        """Обработка клика на канвасе"""
        # Для будущей реализации выбора объектов
        pass

    def on_canvas_drag(self, event):
        """Перетаскивание объекта на канвасе"""
        if self.drag_data["rack_id"] is None:
            return

        # Рассчитываем смещение
        dx = event.x - self.drag_data["x"]
        dy = event.y - self.drag_data["y"]

        # Обновляем позицию стойки
        rack_id = self.drag_data["rack_id"]
        if rack_id in self.rack_positions:
            x, y = self.rack_positions[rack_id]
            self.rack_positions[rack_id] = (x + dx, y + dy)

            # Обновляем начальные координаты для следующего перемещения
            self.drag_data["x"] = event.x
            self.drag_data["y"] = event.y

            # Перерисовываем
            self.draw_racks()

    def on_mouse_wheel(self, event):
        """Обработка колеса мыши для масштабирования (Windows/macOS)"""
        scale = 1.1 if event.delta > 0 else 0.9
        self._scale_canvas(scale, event.x, event.y)

    def on_mouse_wheel_linux(self, event):
        """Обработка колеса мыши для Linux"""
        scale = 1.1 if event.num == 4 else 0.9
        self._scale_canvas(scale, event.x, event.y)

    def _scale_canvas(self, scale_factor, x, y):
        """Масштабирование содержимого канваса"""
        # Простая реализация - изменяем размеры объектов
        # В реальном приложении лучше использовать трансформации
        self.canvas.scale("all", x, y, scale_factor, scale_factor)

        # Обновляем scrollregion
        bbox = self.canvas.bbox("all")
        if bbox:
            self.canvas.config(scrollregion=bbox)


def main():
    """Main function to run the Rack Visualization application."""
    root = tk.Tk()
    app = RackVisualization(root)
    root.mainloop()


if __name__ == "__main__":
    main()
