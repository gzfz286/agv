from glob import glob

from setuptools import setup

package_name = "agv_api"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", [f"resource/{package_name}"]),
        (f"share/{package_name}", ["package.xml"]),
        (f"share/{package_name}/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="AGV Team",
    maintainer_email="dev@example.com",
    description="Denso AGV external REST API compatible with AGV Control System API V1.4.",
    license="Proprietary",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "api_node = agv_api.api_node:main",
            "mqtt_bridge_node = agv_api.mqtt_bridge_node:main",
        ],
    },
)
