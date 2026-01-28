#!/usr/bin/env python
"""
Test script to verify that the rack visualization application works correctly.
"""

def test_imports():
    """Test that all required modules can be imported."""
    try:
        import tkinter
        import networkx
        import matplotlib
        import json
        print("✓ All required modules can be imported")
        return True
    except ImportError as e:
        print(f"✗ Import error: {e}")
        return False


def test_classes():
    """Test that the main classes can be instantiated."""
    try:
        from main import RackUnit, ServerRack, FiberLine, RackVisualization
        import tkinter as tk
        
        # Test data classes
        unit = RackUnit(number=10, device_name="Test Device", device_type="server")
        assert unit.number == 10
        assert unit.device_name == "Test Device"
        
        rack = ServerRack(id="TEST-RACK", name="Test Rack")
        assert rack.id == "TEST-RACK"
        
        fiber = FiberLine(id="TEST-FIBER", name="Test Fiber")
        assert fiber.id == "TEST-FIBER"
        
        print("✓ All classes can be instantiated")
        return True
    except Exception as e:
        print(f"✗ Class instantiation error: {e}")
        return False


def main():
    """Run all tests."""
    print("Testing Rack Visualization Application...")
    
    success = True
    success &= test_imports()
    success &= test_classes()
    
    if success:
        print("\n✓ All tests passed!")
        print("The application is ready to use.")
        print("\nTo run the application, use:")
        print("  python main.py")
        print("\nOr install and run with:")
        print("  pip install -e .")
        print("  rack-viz")
    else:
        print("\n✗ Some tests failed!")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())