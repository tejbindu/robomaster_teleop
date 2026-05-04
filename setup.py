import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'ep_core_teleop'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Yash Pathak',
    maintainer_email='yypathak35@gmail.com',
    description='Teleop GUI for Robomaster EP robot control',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'teleop_gui = ep_core_teleop.teleop_gui:main',
            'data_recorder = ep_core_teleop.data_recorder:main',
            'trajectory_viewer = ep_core_teleop.trajectory_viewer:main',
            'autonomous_control = ep_core_teleop.autonomous_control:main',
            'goal_teleop_gui = ep_core_teleop.goal_teleop_gui:main',
        ],
    },
)
