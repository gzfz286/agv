from glob import glob

from setuptools import setup

package_name = 'agv_lidar_s3'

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
    description='Dual Slamtec RPLIDAR S3 bringup with scan merger.',
    license='Proprietary',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'scan_merger_node = agv_lidar_s3.scan_merger_node:main',
        ],
    },
)
