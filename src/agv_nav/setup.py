from glob import glob

from setuptools import setup

package_name = 'agv_nav'

setup(
    name=package_name,
    version='0.2.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', [f'resource/{package_name}']),
        (f'share/{package_name}', ['package.xml']),
        (f'share/{package_name}/launch', glob('launch/*.launch.py')),
        (f'share/{package_name}/config', glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='AGV Team',
    maintainer_email='dev@example.com',
    description='Nav2 orchestration around nav2_bringup.',
    license='Proprietary',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'nav_orchestrator_node = agv_nav.nav_orchestrator_node:main',
            'nav_diagnostics_node = agv_nav.nav_diagnostics_node:main',
            'depth_nav_avoidance_node = agv_nav.depth_nav_avoidance_node:main',
            'nav_speed_tuner_node = agv_nav.nav_speed_tuner_node:main',
        ],
    },
)
