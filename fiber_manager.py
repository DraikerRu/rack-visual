from typing import Dict, List, Optional
from models import FiberLine, FiberStrand


class FiberManager:
    """Управление линиями ВОЛС и отдельными волокнами"""

    def __init__(self):
        self.fiber_lines: Dict[str, FiberLine] = {}
        self.fiber_strands: Dict[str, List[FiberStrand]] = {}  # fiber_id -> список волокон

    def add_fiber_line(self, fiber_id: str, name: str, fiber_type: str = "single_mode",
                       length: float = 0.0, connected_to: List[str] = None,
                       strand_count: int = 12) -> bool:
        if fiber_id in self.fiber_lines:
            return False

        self.fiber_lines[fiber_id] = FiberLine(
            id=fiber_id,
            name=name,
            type=fiber_type,
            length=length,
            connected_to=connected_to or []
        )

        # Инициализируем волокна в кабеле
        self.fiber_strands[fiber_id] = [
            FiberStrand(
                strand_number=i,
                color=FiberStrand.get_color_by_number(i)[0],
                status="active" if i <= 4 else "reserved"  # Первые 4 активны по умолчанию
            )
            for i in range(1, strand_count + 1)
        ]

        return True

    def add_fiber_strand_connection(self, fiber_id: str, strand_number: int,
                                    from_rack: str, from_unit: int, from_port: str,
                                    to_rack: str, to_unit: int, to_port: str,
                                    length: float = 0.0) -> bool:
        """Добавить соединение для конкретного волокна"""
        if fiber_id not in self.fiber_strands:
            return False

        strands = self.fiber_strands[fiber_id]
        for strand in strands:
            if strand.strand_number == strand_number:
                strand.from_port = f"{from_rack}:{from_unit}:{from_port}"
                strand.to_port = f"{to_rack}:{to_unit}:{to_port}"
                strand.status = "active"
                strand.length = length or self.fiber_lines[fiber_id].length
                return True
        return False

    def remove_fiber_strand_connection(self, fiber_id: str, strand_number: int) -> bool:
        """Удалить соединение для конкретного волокна"""
        if fiber_id not in self.fiber_strands:
            return False

        strands = self.fiber_strands[fiber_id]
        for strand in strands:
            if strand.strand_number == strand_number:
                strand.from_port = ""
                strand.to_port = ""
                strand.status = "reserved"
                return True
        return False

    def get_fiber(self, fiber_id: str) -> Optional[FiberLine]:
        return self.fiber_lines.get(fiber_id)

    def get_fiber_strands(self, fiber_id: str) -> List[FiberStrand]:
        return self.fiber_strands.get(fiber_id, [])

    def get_all_fibers(self) -> Dict[str, FiberLine]:
        return self.fiber_lines.copy()

    def get_active_strands_count(self, fiber_id: str) -> int:
        """Получить количество активных волокон в кабеле"""
        strands = self.fiber_strands.get(fiber_id, [])
        return sum(1 for s in strands if s.status == "active" and s.from_port)

    def to_dict(self) -> Dict:
        return {
            "fiber_lines": {fid: fiber.to_dict() for fid, fiber in self.fiber_lines.items()},
            "fiber_strands": {
                fid: [strand.__dict__ for strand in strands]
                for fid, strands in self.fiber_strands.items()
            }
        }

    @classmethod
    def from_dict(cls, Dict) -> 'FiberManager':
        manager = cls()

        # Загрузка линий
        fiber_lines_data = data.get("fiber_lines", {})
        manager.fiber_lines = {
            fid: FiberLine.from_dict(fiber_data)
            for fid, fiber_data in fiber_lines_data.items()
        }

        # Загрузка волокон
        fiber_strands_data = data.get("fiber_strands", {})
        for fid, strands_data in fiber_strands_data.items():
            manager.fiber_strands[fid] = [
                FiberStrand(**strand_data) for strand_data in strands_data
            ]

        return manager