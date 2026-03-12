from dataclasses import dataclass, asdict
from typing import Dict, List, Optional


@dataclass
class RackUnit:
    """Единица серверной стойки (U)"""
    number: int
    device_name: str = ""
    device_type: str = ""
    ports: List[str] = None
    connections: Dict[str, str] = None
    ip_address: str = ""
    description: str = ""

    def __post_init__(self):
        if self.ports is None:
            self.ports = []
        if self.connections is None:
            self.connections = {}

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class ServerRack:
    """Серверная стойка"""
    id: str
    name: str
    location: str = ""
    height_u: int = 42
    units: Dict[int, RackUnit] = None
    connections: List[str] = None

    def __post_init__(self):
        if self.units is None:
            self.units = {}
        if self.connections is None:
            self.connections = []

    def add_device(self, unit_number: int, device_name: str,
                   device_type: str, ports: List[str] = None) -> bool:
        if unit_number in self.units or not (1 <= unit_number <= self.height_u):
            return False
        self.units[unit_number] = RackUnit(
            number=unit_number,
            device_name=device_name,
            device_type=device_type,
            ports=ports or []
        )
        return True

    def remove_device(self, unit_number: int) -> bool:
        if unit_number in self.units:
            del self.units[unit_number]
            return True
        return False

    def add_connection(self, from_unit: int, from_port: str,
                       to_rack_id: str, to_unit: int, to_port: str) -> bool:
        if from_unit in self.units:
            self.units[from_unit].connections[from_port] = f"{to_rack_id}:{to_unit}:{to_port}"
            return True
        return False

    def to_dict(self):
        data = asdict(self)
        data['units'] = {str(k): v.to_dict() for k, v in self.units.items()}
        return data

    @classmethod
    def from_dict(cls, data):
        units_data = data.pop('units', {})
        rack = cls(**data)
        rack.units = {int(k): RackUnit.from_dict(v) for k, v in units_data.items()}
        return rack


@dataclass
class FiberLine:
    """Линия ВОЛС"""
    id: str
    name: str
    type: str = "single_mode"
    length: float = 0.0
    attenuation: float = 0.0
    connectors: List[str] = None
    status: str = "active"
    connected_to: List[str] = None

    def __post_init__(self):
        if self.connectors is None:
            self.connectors = ["LC/LC"]
        if self.connected_to is None:
            self.connected_to = []

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class FiberStrand:
    """Отдельное волокно в кабеле ВОЛС"""
    strand_number: int  # Номер волокна (1-12 для стандартного кабеля)
    color: str = ""  # Цветовая маркировка
    status: str = "active"  # active, reserved, broken, testing
    from_port: str = ""  # Порт источника (стойка:юнит:порт)
    to_port: str = ""  # Порт назначения (стойка:юнит:порт)
    length: float = 0.0  # Длина сегмента в метрах

    # Стандартная цветовая схема для 12-волоконного кабеля (TIA-598)
    COLOR_CODE = {
        1: ("blue", "синий"),
        2: ("orange", "оранжевый"),
        3: ("green", "зелёный"),
        4: ("brown", "коричневый"),
        5: ("gray", "серый"),
        6: ("white", "белый"),
        7: ("red", "красный"),
        8: ("black", "чёрный"),
        9: ("yellow", "жёлтый"),
        10: ("violet", "фиолетовый"),
        11: ("pink", "розовый"),
        12: ("aqua", "бирюзовый")
    }

    @classmethod
    def get_color_by_number(cls, strand_number: int) -> tuple:
        """Получить цвет волокна по номеру"""
        # Поддержка кабелей с >12 волокон (циклическое повторение цветов)
        color_index = ((strand_number - 1) % 12) + 1
        return cls.COLOR_CODE.get(color_index, ("gray", "серый"))