from setuptools import setup, find_packages

setup(
    name="rack-visualization",
    version="1.0.0",
    description="A system for visualizing server racks and fiber optic communication lines (ВОЛС)",
    author="AI Assistant",
    author_email="ai@example.com",
    packages=find_packages(),
    install_requires=[
        "networkx>=2.5",
        "matplotlib>=3.3.0",
        "Pillow>=8.0.0",
    ],
    entry_points={
        'console_scripts': [
            'rack-viz=main:main',
        ],
    },
    python_requires='>=3.7',
)