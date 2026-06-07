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
            'motion_policy_node = agv_nav.motion_policy_node:main',
            'turn_speed_limiter_node = agv_nav.turn_speed_limiter_node:main',
            'tof_safety_guard_node = agv_nav.tof_safety_guard_node:main',
            'safety_velocity_arbiter_node = agv_nav.safety_velocity_arbiter_node:main',
            'hardware_health_node = agv_nav.hardware_health_node:main',
            'route_manager_node = agv_nav.route_manager_node:main',
            'nav_speed_tuner_node = agv_nav.nav_speed_tuner_node:main',
            'phone_remote_node = agv_nav.phone_remote_node:main',
            'dock_alignment_mode_node = agv_nav.dock_alignment_mode_node:main',
            'visual_docking_node = agv_nav.visual_docking_node:main',
        ],
    },
)
