from typing import Dict, List, Tuple, Optional, Set
from models import ServerRack, RackUnit


class RackManager:
    """Управление серверными стойками и устройствами (оптимизированная версия)"""

    def __init__(self):
        self.racks: Dict[str, ServerRack] = {}
        self.rack_positions: Dict[str, Tuple[int, int]] = {}
        self.connections: List[Tuple[str, str, str]] = []
        self._connections_by_rack: Dict[str, Set[int]] = {}  # Индекс для быстрого поиска
        self._cache_valid = True

    def _invalidate_cache(self):
        """Сброс кэша при изменении данных"""
        self._cache_valid = False

    def _rebuild_connection_index(self):
        """Перестроение индекса соединений по стойкам"""
        self._connections_by_rack = {}
        for idx, conn in enumerate(self.connections):
            from_rack = conn[0].split(':')[0]
            to_rack = conn[1].split(':')[0]
            if from_rack not in self._connections_by_rack:
                self._connections_by_rack[from_rack] = set()
            if to_rack not in self._connections_by_rack:
                self._connections_by_rack[to_rack] = set()
            self._connections_by_rack[from_rack].add(idx)
            self._connections_by_rack[to_rack].add(idx)

    def add_rack(self, rack_id: str, name: str, location: str = "", height_u: int = 42) -> bool:
        if rack_id in self.racks:
            return False
        self.racks[rack_id] = ServerRack(id=rack_id, name=name, location=location, height_u=height_u)
        self._invalidate_cache()
        return True

    def remove_rack(self, rack_id: str) -> bool:
        if rack_id not in self.racks:
            return False
        del self.racks[rack_id]
        self.rack_positions.pop(rack_id, None)
        
        # Оптимизированное удаление соединений через индекс
        if rack_id in self._connections_by_rack:
            indices_to_remove = sorted(self._connections_by_rack[rack_id], reverse=True)
            for idx in indices_to_remove:
                if 0 <= idx < len(self.connections):
                    self.connections.pop(idx)
            del self._connections_by_rack[rack_id]
        else:
            # Резервный метод если индекс не построен
            self.connections = [
                conn for conn in self.connections
                if rack_id not in conn[0] and rack_id not in conn[1]
            ]
        
        self._rebuild_connection_index()
        self._invalidate_cache()
        return True

    def get_rack(self, rack_id: str) -> Optional[ServerRack]:
        return self.racks.get(rack_id)

    def add_device(self, rack_id: str, unit_number: int, device_name: str,
                   device_type: str, ports: List[str] = None) -> bool:
        rack = self.get_rack(rack_id)
        result = rack.add_device(unit_number, device_name, device_type, ports) if rack else False
        if result:
            self._invalidate_cache()
        return result

    def remove_device(self, rack_id: str, unit_number: int) -> bool:
        rack = self.get_rack(rack_id)
        if not rack or unit_number not in rack.units:
            return False

        prefix = f"{rack_id}:{unit_number}:"
        
        # Оптимизированное удаление соединений
        if rack_id in self._connections_by_rack:
            indices_to_remove = []
            for idx in self._connections_by_rack.get(rack_id, set()):
                if 0 <= idx < len(self.connections):
                    conn = self.connections[idx]
                    if conn[0].startswith(prefix) or conn[1].startswith(prefix):
                        indices_to_remove.append(idx)
            
            for idx in sorted(indices_to_remove, reverse=True):
                self.connections.pop(idx)
            self._rebuild_connection_index()
        else:
            self.connections = [
                conn for conn in self.connections
                if not (conn[0].startswith(prefix) or conn[1].startswith(prefix))
            ]

        self._invalidate_cache()
        return rack.remove_device(unit_number)

    def clear_rack(self, rack_id: str) -> bool:
        rack = self.get_rack(rack_id)
        if not rack:
            return False
        
        # Оптимизированное удаление всех соединений стойки
        if rack_id in self._connections_by_rack:
            indices_to_remove = sorted(self._connections_by_rack[rack_id], reverse=True)
            for idx in indices_to_remove:
                if 0 <= idx < len(self.connections):
                    self.connections.pop(idx)
            del self._connections_by_rack[rack_id]
        else:
            self.connections = [
                conn for conn in self.connections
                if rack_id not in conn[0] and rack_id not in conn[1]
            ]
        
        rack.units = {}
        self._rebuild_connection_index()
        self._invalidate_cache()
        return True

    def add_connection(self, from_rack: str, from_unit: int, from_port: str,
                       to_rack: str, to_unit: int, to_port: str, fiber_id: str) -> bool:
        rack = self.get_rack(from_rack)
        if not rack:
            return False

        if not rack.add_connection(from_unit, from_port, to_rack, to_unit, to_port):
            return False

        conn_id = f"{from_rack}:{from_unit}:{from_port}"
        conn_tuple = (conn_id, f"{to_rack}:{to_unit}:{to_port}", fiber_id)
        self.connections.append(conn_tuple)
        
        # Обновление индекса
        if from_rack not in self._connections_by_rack:
            self._connections_by_rack[from_rack] = set()
        if to_rack not in self._connections_by_rack:
            self._connections_by_rack[to_rack] = set()
        self._connections_by_rack[from_rack].add(len(self.connections) - 1)
        self._connections_by_rack[to_rack].add(len(self.connections) - 1)
        
        self._invalidate_cache()
        return True

    def get_connections_for_rack(self, rack_id: str) -> List[Tuple[str, str, str]]:
        """Быстрое получение всех соединений для стойки"""
        if rack_id not in self._connections_by_rack:
            return []
        
        result = []
        for idx in self._connections_by_rack[rack_id]:
            if 0 <= idx < len(self.connections):
                result.append(self.connections[idx])
        return result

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
        manager._rebuild_connection_index()
        return manager