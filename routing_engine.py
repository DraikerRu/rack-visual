import networkx as nx
from typing import List, Tuple, Optional, Dict
from rack_manager import RackManager
from fiber_manager import FiberManager


class RoutingEngine:
    """Расчет маршрутов между стойками (оптимизированная версия)"""

    def __init__(self, rack_manager: RackManager, fiber_manager: FiberManager):
        self.rack_manager = rack_manager
        self.fiber_manager = fiber_manager
        self._graph_cache = None  # Кэш для графа топологии
        self._cache_valid = False

    def _invalidate_cache(self):
        """Сброс кэша при изменении данных"""
        self._cache_valid = False
        self._graph_cache = None

    def build_topology_graph(self, use_cache: bool = True) -> nx.Graph:
        """Построение графа топологии с опциональным кэшированием"""
        if use_cache and self._cache_valid and self._graph_cache is not None:
            return self._graph_cache

        G = nx.Graph()

        # Предварительное выделение памяти для узлов
        rack_ids = list(self.rack_manager.racks.keys())
        G.add_nodes_from(rack_ids)

        # Оптимизированное добавление рёбер
        edges = []
        for conn in self.rack_manager.connections:
            from_info = conn[0].split(':')
            to_info = conn[1].split(':')
            from_rack_id = from_info[0]
            to_rack_id = to_info[0]
            fiber_id = conn[2]

            fiber = self.fiber_manager.get_fiber(fiber_id)
            weight = fiber.length if fiber and fiber.length > 0 else 1.0

            edges.append((from_rack_id, to_rack_id, {'weight': weight, 'fiber': fiber_id}))

        G.add_edges_from(edges)

        self._graph_cache = G
        self._cache_valid = True
        return G

    def find_shortest_path(self, from_rack: str, to_rack: str, use_cache: bool = True) -> Optional[Dict]:
        """Поиск кратчайшего пути с использованием кэширования графа"""
        if from_rack == to_rack:
            return {
                "path": [from_rack],
                "length": 0.0,
                "hops": 0,
                "details": []
            }

        G = self.build_topology_graph(use_cache=use_cache)

        # Проверка существования узлов в графе
        if from_rack not in G or to_rack not in G:
            return None

        try:
            path = nx.shortest_path(G, source=from_rack, target=to_rack, weight='weight')
            path_length = nx.shortest_path_length(G, source=from_rack, target=to_rack, weight='weight')

            # Оптимизированное построение деталей маршрута
            details = []
            for i in range(len(path) - 1):
                edge_data = G[path[i]][path[i + 1]]
                fiber_id = edge_data.get('fiber', 'N/A')
                fiber = self.fiber_manager.get_fiber(fiber_id)
                details.append({
                    "from": path[i],
                    "to": path[i + 1],
                    "fiber_id": fiber_id,
                    "fiber_name": fiber.name if fiber else fiber_id,
                    "length": fiber.length if fiber else 0.0
                })

            return {
                "path": path,
                "length": path_length,
                "hops": len(path) - 1,
                "details": details
            }
        except (nx.NetworkXNoPath, Exception):
            return None

    def find_all_paths(self, from_rack: str, to_rack: str, cutoff: int = 10) -> List[Dict]:
        """Поиск всех возможных путей между стойками (до ограничения cutoff)"""
        if from_rack == to_rack:
            return []

        G = self.build_topology_graph()

        if from_rack not in G or to_rack not in G:
            return []

        all_paths = []
        try:
            paths = nx.all_simple_paths(G, source=from_rack, target=to_rack, cutoff=cutoff)
            for path in paths:
                path_length = sum(
                    G[path[i]][path[i + 1]].get('weight', 1.0)
                    for i in range(len(path) - 1)
                )
                all_paths.append({
                    "path": path,
                    "length": path_length,
                    "hops": len(path) - 1
                })

            # Сортировка по длине пути
            all_paths.sort(key=lambda x: x["length"])
        except (nx.NetworkXNoPath, Exception):
            pass

        return all_paths

    def get_connected_components(self) -> List[List[str]]:
        """Получение списка связных компонентов топологии"""
        G = self.build_topology_graph()
        return [list(component) for component in nx.connected_components(G)]

    def is_path_available(self, from_rack: str, to_rack: str) -> bool:
        """Быстрая проверка доступности пути без построения деталей"""
        if from_rack == to_rack:
            return True

        G = self.build_topology_graph()

        if from_rack not in G or to_rack not in G:
            return False

        return nx.has_path(G, source=from_rack, target=to_rack)