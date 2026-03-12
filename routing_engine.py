import networkx as nx
from typing import List, Tuple, Optional, Dict
from rack_manager import RackManager
from fiber_manager import FiberManager


class RoutingEngine:
    """Расчет маршрутов между стойками"""

    def __init__(self, rack_manager: RackManager, fiber_manager: FiberManager):
        self.rack_manager = rack_manager
        self.fiber_manager = fiber_manager

    def build_topology_graph(self) -> nx.Graph:
        G = nx.Graph()

        for rack_id in self.rack_manager.racks.keys():
            G.add_node(rack_id)

        for conn in self.rack_manager.connections:
            from_info = conn[0].split(':')
            to_info = conn[1].split(':')
            from_rack_id = from_info[0]
            to_rack_id = to_info[0]
            fiber_id = conn[2]

            fiber = self.fiber_manager.get_fiber(fiber_id)
            weight = fiber.length if fiber else 1.0

            G.add_edge(from_rack_id, to_rack_id, weight=weight, fiber=fiber_id)

        return G

    def find_shortest_path(self, from_rack: str, to_rack: str) -> Optional[Dict]:
        if from_rack == to_rack:
            return {
                "path": [from_rack],
                "length": 0.0,
                "hops": 0,
                "details": []
            }

        G = self.build_topology_graph()

        try:
            path = nx.shortest_path(G, source=from_rack, target=to_rack, weight='weight')
            path_length = nx.shortest_path_length(G, source=from_rack, target=to_rack, weight='weight')

            details = []
            for i in range(len(path) - 1):
                edge_data = G.get_edge_data(path[i], path[i + 1])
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