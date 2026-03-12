import json
from typing import Dict, Optional
from rack_manager import RackManager
from fiber_manager import FiberManager


class ConfigManager:
    """Управление сохранением и загрузкой конфигурации"""

    @staticmethod
    def save_configuration(filename: str, rack_manager: RackManager, fiber_manager: FiberManager) -> bool:
        try:
            config = {
                "racks": rack_manager.to_dict(),
                "fiber_lines": fiber_manager.to_dict()
            }

            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    @staticmethod
    def load_configuration(filename: str) -> Optional[Dict]:
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                config = json.load(f)

            rack_manager = RackManager.from_dict(config.get("racks", {}))
            fiber_manager = FiberManager.from_dict(config.get("fiber_lines", {}))

            return {
                "rack_manager": rack_manager,
                "fiber_manager": fiber_manager
            }
        except Exception:
            return None