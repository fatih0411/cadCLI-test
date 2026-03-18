from setuptools import setup, find_packages

setup(
    name="cli-anything-freecad",
    version="1.0.0",
    packages=find_packages(),
    install_requires=["click>=8.0", "ezdxf"],
    entry_points={
        "console_scripts": [
            "cli-anything-freecad=cli_anything.freecad.cli:main",
        ],
    },
    python_requires=">=3.10",
)
