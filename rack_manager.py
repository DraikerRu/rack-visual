from typing import Dict, List, Tuple, Optional
from models import ServerRack, RackUnit


class RackManager:
    """Управление серверными стойками и устройствами"""

    def __init__(self):
        self.racks: Dict[str, ServerRack] = {}
        self.rack_positions: Dict[str, Tuple[int, int]] = {}
        self.connections: List[Tuple[str, str, str]] = []

    def add_rack(self, rack_id: str, name: str, location: str = "", height_u: int = 42) -> bool:
        if rack_id in self.racks:
            return False
        self.racks[rack_id] = ServerRack(id=rack_id, name=name, location=location, height_u=height_u)
        return True

    def remove_rack(self, rack_id: str) -> bool:
        if rack_id not in self.racks:
            return False
        del self.racks[rack_id]
        self.rack_positions.pop(rack_id, None)
        self.connections = [
            conn for conn in self.connections
            if rack_id not in conn[0] and rack_id not in conn[1]
        ]
        return True

    def get_rack(self, rack_id: str) -> Optional[ServerRack]:
        return self.racks.get(rack_id)

    def add_device(self, rack_id: str, unit_number: int, device_name: str,
                   device_type: str, ports: List[str] = None) -> bool:
        rack = self.get_rack(rack_id)
        return rack.add_device(unit_number, device_name, device_type, ports) if rack else False

    def remove_device(self, rack_id: str, unit_number: int) -> bool:
        rack = self.get_rack(rack_id)
        if not rack or unit_number not in rack.units:
            return False

        self.connections = [
            conn for conn in self.connections
            if not (conn[0].startswith(f"{rack_id}:{unit_number}:") or
                    conn[1].startswith(f"{rack_id}:{unit_number}:"))
        ]

        return rack.remove_device(unit_number)

    def clear_rack(self, rack_id: str) -> bool:
        rack = self.get_rack(rack_id)
        if not rack:
            return False
        rack.units = {}
        self.connections = [
            conn for conn in self.connections
            if rack_id not in conn[0] and rack_id not in conn[1]
        ]
        return True

    def add_connection(self, from_rack: str, from_unit: int, from_port: str,
                       to_rack: str, to_unit: int, to_port: str, fiber_id: str) -> bool:
        rack = self.get_rack(from_rack)
        if not rack:
            return False

        if not rack.add_connection(from_unit, from_port, to_rack, to_unit, to_port):
            return False

        conn_id = f"{from_rack}:{from_unit}:{from_port}"
        self.connections.append((conn_id, f"{to_rack}:{to_unit}:{to_port}", fiber_id))
        return True

    def get_statistics(self) -> Dict:
        total_racks = len(self.racks)
        total_devices = sum(len(rack.units) for rack in self.racks.values())
        total_units = sum(rack.height_u for rack in self.racks.values())
        used_units = sum(len(rack.units) for rack in self.racks.values())
        utilization = (used_units / total_units * 100) if total_units > 0 else 0

        return {
            "total_racks": total_racks,
            "total_devices": total_devices,
            "total_units": total_units,
            "used_units": used_units,
            "utilization": utilization,
            "total_connections": len(self.connections)
        }

    def to_dict(self) -> Dict:
        return {
            "racks": {rid: rack.to_dict() for rid, rack in self.racks.items()},
            "rack_positions": self.rack_positions,
            "connections": self.connections
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'RackManager':
        manager = cls()
        manager.racks = {
            rid: ServerRack.from_dict(rack_data)
            for rid, rack_data in data.get("racks", {}).items()
        }
        manager.rack_positions = data.get("rack_positions", {})
        manager.connections = data.get("connections", [])
        return manager