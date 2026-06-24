from glob import glob

from setuptools import setup

package_name = 'agv_tof_hllas'

setup(
    name=package_name,
    version='0.1.0',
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
    description='HL-LAS1-4M Modbus TOF distance sensors for chassis safety.',
    license='Proprietary',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'tof_modbus_node = agv_tof_hllas.tof_modbus_node:main',
        ],
    },
)
