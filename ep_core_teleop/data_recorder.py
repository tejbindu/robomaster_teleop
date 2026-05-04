#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from geometry_msgs.msg import Twist, Vector3
from std_msgs.msg import Bool
from cv_bridge import CvBridge
import numpy as np
import h5py
from pathlib import Path
from datetime import datetime


class DataRecorder(Node):
    def __init__(self):
        super().__init__('data_recorder')
        
        # Parameters
        self.declare_parameter('output_dir', str(Path.home() / 'robomaster_data'))
        output_dir_str = self.get_parameter('output_dir').value
        self.output_dir = Path(output_dir_str).expanduser()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # State
        self.bridge = CvBridge()
        self.recording = False
        self.latest_image = None
        self.latest_image_time = None
        
        # Buffers for current recording
        self.images = []
        self.image_timestamps = []
        self.actions_vel = []
        self.actions_arm = []
        self.actions_gripper = []
        self.action_timestamps = []
        
        self.current_vel = [0.0, 0.0, 0.0]
        self.current_arm = [0.0, 0.0]
        self.current_gripper = 0  # 0=none, 1=open, 2=close
        
        # Subscribers
        self.create_subscription(Image, '/camera/image_color', self._image_cb, 10)
        self.create_subscription(Twist, '/cmd_vel', self._cmd_vel_cb, 10)
        self.create_subscription(Vector3, '/cmd_arm', self._cmd_arm_cb, 10)
        self.create_subscription(Bool, '/gripper_open', self._gripper_open_cb, 10)
        self.create_subscription(Bool, '/gripper_close', self._gripper_close_cb, 10)
        self.create_subscription(Bool, '/recording_control', self._recording_control_cb, 10)
        
        self.get_logger().info(f'Data recorder initialized. Output: {self.output_dir}')
        self.get_logger().info('Publish to /recording_control (Bool) to start/stop recording')
    
    def _image_cb(self, msg):
        try:
            img = self.bridge.imgmsg_to_cv2(msg, 'rgb8')
            self.latest_image = img
            self.latest_image_time = self.get_clock().now().nanoseconds / 1e9
            if self.recording and len(self.images) < 5:  # Log first few
                self.get_logger().info(f'Image received: {img.shape}')
        except Exception as e:
            self.get_logger().error(f'Image conversion error: {e}')
    
    def _record_frame(self):
        """Record current state-action pair."""
        if not self.recording or self.latest_image is None:
            return
        
        self.images.append(self.latest_image.copy())
        self.image_timestamps.append(self.latest_image_time)
        
        self.actions_vel.append(self.current_vel.copy())
        self.actions_arm.append(self.current_arm.copy())
        self.actions_gripper.append(self.current_gripper)
        self.action_timestamps.append(self.get_clock().now().nanoseconds / 1e9)
        
        if len(self.images) % 50 == 0:
            self.get_logger().info(f'Recorded {len(self.images)} frames')
        
        # Reset gripper action after recording
        self.current_gripper = 0
    
    def _cmd_vel_cb(self, msg):
        self.current_vel = [msg.linear.x, msg.linear.y, msg.angular.z]
        self._record_frame()
    
    def _cmd_arm_cb(self, msg):
        self.current_arm = [msg.x, msg.z]
        self._record_frame()
    
    def _gripper_open_cb(self, msg):
        if msg.data:
            self.current_gripper = 1
            self._record_frame()
    
    def _gripper_close_cb(self, msg):
        if msg.data:
            self.current_gripper = 2
            self._record_frame()
    
    def _recording_control_cb(self, msg):
        if msg.data and not self.recording:
            self._start_recording()
        elif not msg.data and self.recording:
            self._stop_recording()
    
    def _start_recording(self):
        self.recording = True
        self.images = []
        self.image_timestamps = []
        self.actions_vel = []
        self.actions_arm = []
        self.actions_gripper = []
        self.action_timestamps = []
        self.get_logger().info('🔴 Recording STARTED')
    
    def _stop_recording(self):
        self.recording = False
        self.get_logger().info('⏹️  Recording STOPPED')
        
        if len(self.images) == 0:
            self.get_logger().warn('No data recorded')
            return
        
        self._save_trajectory()
    
    def _save_trajectory(self):
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filepath = self.output_dir / f'trajectory_{timestamp}.h5'
        
        try:
            with h5py.File(filepath, 'w') as f:
                # Observations
                obs_group = f.create_group('observations')
                images_array = np.array(self.images, dtype=np.uint8)
                obs_group.create_dataset('images', data=images_array, compression='gzip', compression_opts=4)
                obs_group.create_dataset('timestamps', data=np.array(self.image_timestamps, dtype=np.float64))
                
                # Actions
                act_group = f.create_group('actions')
                act_group.create_dataset('cmd_vel', data=np.array(self.actions_vel, dtype=np.float32))
                act_group.create_dataset('arm_position', data=np.array(self.actions_arm, dtype=np.float32))
                act_group.create_dataset('gripper', data=np.array(self.actions_gripper, dtype=np.int8))
                act_group.create_dataset('timestamps', data=np.array(self.action_timestamps, dtype=np.float64))
                
                # Metadata
                f.attrs['num_samples'] = len(self.images)
                f.attrs['duration'] = self.action_timestamps[-1] - self.action_timestamps[0]
                f.attrs['image_shape'] = images_array.shape[1:]
                
            self.get_logger().info(f'✅ Saved {len(self.images)} samples to {filepath}')
        except Exception as e:
            self.get_logger().error(f'Failed to save trajectory: {e}')


def main(args=None):
    rclpy.init(args=args)
    node = DataRecorder()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
