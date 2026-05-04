#!/usr/bin/env python3
import sys
import h5py
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from sensor_msgs.msg import Image, Range
from geometry_msgs.msg import Twist
from robomaster_msgs.action import GripperControl, MoveArm
from std_msgs.msg import Bool
from cv_bridge import CvBridge
import cv2
import geometry_msgs.msg
from pathlib import Path
from datetime import datetime
from ultralytics import YOLO
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QGroupBox,
                             QSizePolicy)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap

STYLESHEET = """
QMainWindow, QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
}
QGroupBox {
    border: 1px solid #45475a;
    border-radius: 6px;
    margin-top: 10px;
    padding: 8px;
    font-weight: bold;
    color: #89b4fa;
}
QPushButton {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 5px;
    padding: 6px 12px;
    min-width: 80px;
}
QPushButton:hover { background-color: #45475a; }
QPushButton:pressed { background-color: #89b4fa; color: #1e1e2e; }
QPushButton#stop { background-color: #f38ba8; color: #1e1e2e; }
QPushButton#open { background-color: #a6e3a1; color: #1e1e2e; }
QPushButton#close { background-color: #fab387; color: #1e1e2e; }
QPushButton#record { background-color: #f38ba8; color: #1e1e2e; font-weight: bold; }
QLabel#tof {
    background-color: #181825;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 4px 8px;
    font-family: monospace;
}
QLabel#status {
    background-color: #181825;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 4px 8px;
    color: #a6e3a1;
    font-family: monospace;
}
QLabel#camera {
    background-color: #11111b;
    border: 2px solid #45475a;
    border-radius: 6px;
}
"""

KEY_BINDINGS = (
    "Click on detected object to set goal  |  "
    "W/S Forward/Back  A/D Strafe  Q/E Rotate  Space Stop  "
    "I/K Arm Z±2cm  J/L Arm X±2cm  O Open  C Close  R Record"
)


class GoalTeleopGUI(QMainWindow):
    update_image_signal = pyqtSignal(object)
    update_tof_signal = pyqtSignal(list)

    def __init__(self, node):
        super().__init__()
        self.node = node
        self._pressed_keys = set()
        self._arm_keys_handled = set()
        
        # YOLO detection
        self.yolo_model = None
        self.detections = []
        self.selected_object = None
        
        # Smooth velocity control
        self._current_vx = 0.0
        self._current_vy = 0.0
        self._current_wz = 0.0
        self._target_vx = 0.0
        self._target_vy = 0.0
        self._target_wz = 0.0
        self._accel_rate = 0.15
        
        self.setWindowTitle("Robomaster EP — Goal-Conditioned Teleop")
        self.setMinimumSize(1000, 700)
        self.setStyleSheet(STYLESHEET)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        content = QHBoxLayout()
        root.addLayout(content, 1)

        # Left: camera
        left = QVBoxLayout()
        self.camera_label = QLabel(alignment=Qt.AlignCenter)
        self.camera_label.setObjectName("camera")
        self.camera_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.camera_label.setText("Loading YOLO...")
        self.camera_label.mousePressEvent = self._on_camera_click
        left.addWidget(self.camera_label, 1)

        self.tof_label = QLabel("ToF: waiting…")
        self.tof_label.setObjectName("tof")
        left.addWidget(self.tof_label)
        content.addLayout(left, 3)

        # Right: controls
        right = QVBoxLayout()
        
        # Goal status
        goal_group = QGroupBox("Goal Status")
        goal_layout = QVBoxLayout()
        self.goal_label = QLabel("Loading YOLO...")
        self.goal_label.setObjectName("status")
        goal_layout.addWidget(self.goal_label)
        goal_group.setLayout(goal_layout)
        right.addWidget(goal_group)

        # Chassis controls
        chassis_group = QGroupBox("Chassis Control")
        cg_layout = QVBoxLayout()
        
        def nav_btn(label, press_cb):
            b = QPushButton(label)
            b.pressed.connect(press_cb)
            b.released.connect(self.stop_robot)
            return b

        row1 = QHBoxLayout()
        row1.addWidget(nav_btn("▲ Forward [W]", lambda: self.move_robot(0.3, 0.0, 0.0)))
        
        row2 = QHBoxLayout()
        row2.addWidget(nav_btn("◀ Left [A]", lambda: self.move_robot(0.0, 0.3, 0.0)))
        stop_btn = QPushButton("⊗ Stop [Space]")
        stop_btn.setObjectName("stop")
        stop_btn.clicked.connect(self.stop_robot)
        row2.addWidget(stop_btn)
        row2.addWidget(nav_btn("▶ Right [D]", lambda: self.move_robot(0.0, -0.3, 0.0)))

        row3 = QHBoxLayout()
        row3.addWidget(nav_btn("▼ Backward [S]", lambda: self.move_robot(-0.3, 0.0, 0.0)))
        
        row4 = QHBoxLayout()
        row4.addWidget(nav_btn("⟲ Rotate Left [Q]", lambda: self.move_robot(0.0, 0.0, 0.5)))
        row4.addWidget(nav_btn("⟳ Rotate Right [E]", lambda: self.move_robot(0.0, 0.0, -0.5)))

        for row in (row1, row2, row3, row4):
            cg_layout.addLayout(row)
        chassis_group.setLayout(cg_layout)
        right.addWidget(chassis_group)

        # Gripper
        gripper_group = QGroupBox("Gripper Control")
        gg_layout = QVBoxLayout()
        btn_row = QHBoxLayout()
        
        open_btn = QPushButton("Open [O]")
        open_btn.setObjectName("open")
        open_btn.clicked.connect(lambda: self.node.send_gripper_goal(True))
        
        close_btn = QPushButton("Close [C]")
        close_btn.setObjectName("close")
        close_btn.clicked.connect(lambda: self.node.send_gripper_goal(False))

        btn_row.addWidget(open_btn)
        btn_row.addWidget(close_btn)
        gg_layout.addLayout(btn_row)
        gripper_group.setLayout(gg_layout)
        right.addWidget(gripper_group)

        right.addStretch()
        content.addLayout(right, 1)

        # Status bar
        status_row = QHBoxLayout()
        self.status_label = QLabel(KEY_BINDINGS)
        self.status_label.setObjectName("status")
        self.status_label.setWordWrap(True)
        status_row.addWidget(self.status_label, 1)
        
        self.record_btn = QPushButton("⏺ Record [R]")
        self.record_btn.setObjectName("record")
        self.record_btn.setEnabled(False)
        self.record_btn.clicked.connect(self._toggle_recording)
        status_row.addWidget(self.record_btn)
        
        root.addLayout(status_row)

        self.update_image_signal.connect(self._display_image)
        self.update_tof_signal.connect(self._display_tof)
        
        # Initialize YOLO
        self._init_yolo()

    def _init_yolo(self):
        """Initialize YOLO model."""
        try:
            self.yolo_model = YOLO('yolo11n.pt')  # YOLOv11 nano model
            self.goal_label.setText("YOLOv11 loaded - click on detected object")
        except Exception as e:
            self.goal_label.setText(f"YOLO failed: {str(e)[:50]}")
            self.yolo_model = None
    def _on_camera_click(self, event):
        """Handle click on camera feed to select detected object."""
        if not self.detections:
            return
        
        # Get click position
        label_size = self.camera_label.size()
        pixmap = self.camera_label.pixmap()
        if pixmap is None:
            return
        
        x_offset = (label_size.width() - pixmap.size().width()) // 2
        y_offset = (label_size.height() - pixmap.size().height()) // 2
        
        click_x = event.x() - x_offset
        click_y = event.y() - y_offset
        
        # Scale to original image coordinates
        img_h, img_w = self.node.latest_image.shape[:2]
        scale_x = img_w / pixmap.size().width()
        scale_y = img_h / pixmap.size().height()
        
        img_x = int(click_x * scale_x)
        img_y = int(click_y * scale_y)
        
        # Find clicked detection
        for detection in self.detections:
            x1, y1, x2, y2, conf, cls = detection
            if x1 <= img_x <= x2 and y1 <= img_y <= y2:
                self.selected_object = detection
                class_name = self.yolo_model.names[int(cls)]
                self.goal_label.setText(f"Selected: {class_name}")
                self.node.set_goal(img_x, img_y)
                self.record_btn.setEnabled(True)
                break

    def keyPressEvent(self, event):
        if event.isAutoRepeat():
            return
        key = event.key()
        self._pressed_keys.add(key)
        self._apply_keys()

    def keyReleaseEvent(self, event):
        if event.isAutoRepeat():
            return
        key = event.key()
        self._pressed_keys.discard(key)
        self._arm_keys_handled.discard(key)
        self._apply_keys()

    def _apply_keys(self):
        k = self._pressed_keys
        self._target_vx = self._target_vy = self._target_wz = 0.0
        if Qt.Key_W in k:    self._target_vx += 0.3
        if Qt.Key_S in k:    self._target_vx -= 0.3
        if Qt.Key_A in k:    self._target_vy += 0.3
        if Qt.Key_D in k:    self._target_vy -= 0.3
        if Qt.Key_Q in k:    self._target_wz += 0.5
        if Qt.Key_E in k:    self._target_wz -= 0.5
        if Qt.Key_Space in k:
            self._target_vx = self._target_vy = self._target_wz = 0.0
        
        if Qt.Key_O in k:
            self.node.send_gripper_goal(True)
        if Qt.Key_C in k:
            self.node.send_gripper_goal(False)
        
        # Arm controls
        if Qt.Key_I in k and Qt.Key_I not in self._arm_keys_handled:
            self.node.move_arm_relative(0.0, 0.02)
            self._arm_keys_handled.add(Qt.Key_I)
        if Qt.Key_K in k and Qt.Key_K not in self._arm_keys_handled:
            self.node.move_arm_relative(0.0, -0.02)
            self._arm_keys_handled.add(Qt.Key_K)
        if Qt.Key_J in k and Qt.Key_J not in self._arm_keys_handled:
            self.node.move_arm_relative(-0.02, 0.0)
            self._arm_keys_handled.add(Qt.Key_J)
        if Qt.Key_L in k and Qt.Key_L not in self._arm_keys_handled:
            self.node.move_arm_relative(0.02, 0.0)
            self._arm_keys_handled.add(Qt.Key_L)
        
        if Qt.Key_R in k and Qt.Key_R not in self._arm_keys_handled:
            self._toggle_recording()
            self._arm_keys_handled.add(Qt.Key_R)
    
    def _update_smooth_velocity(self):
        def smooth_step(current, target, rate):
            diff = target - current
            if abs(diff) < rate:
                return target
            return current + rate if diff > 0 else current - rate
        
        self._current_vx = smooth_step(self._current_vx, self._target_vx, self._accel_rate)
        self._current_vy = smooth_step(self._current_vy, self._target_vy, self._accel_rate)
        self._current_wz = smooth_step(self._current_wz, self._target_wz, self._accel_rate * 0.8)
        
        self.move_robot(self._current_vx, self._current_vy, self._current_wz)

    def move_robot(self, x, y, theta):
        msg = Twist()
        msg.linear.x = float(x)
        msg.linear.y = float(y)
        msg.angular.z = float(theta)
        self.node.cmd_vel_pub.publish(msg)
        self.node.current_vel = [x, y, theta]
        if self.node.recording:
            self.node.record_frame()

    def stop_robot(self):
        self.move_robot(0.0, 0.0, 0.0)

    def _display_image(self, cv_image):
        # Run YOLO detection
        if self.yolo_model is not None:
            self._update_detections(cv_image)
            cv_image = self._draw_detections(cv_image)
        
        # Draw goal marker
        if self.node.goal_click is not None:
            cv_image = cv_image.copy()
            cx, cy = self.node.goal_click
            cv2.circle(cv_image, (cx, cy), 32, (0, 255, 0), 2)
            cv2.circle(cv_image, (cx, cy), 3, (0, 255, 0), -1)
        
        h, w, ch = cv_image.shape
        qt_img = QImage(cv_image.data, w, h, ch * w, QImage.Format_RGB888)
        self.camera_label.setPixmap(
            QPixmap.fromImage(qt_img).scaled(
                self.camera_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _update_detections(self, image):
        """Run YOLO detection."""
        try:
            results = self.yolo_model(image, verbose=False)
            if results and len(results) > 0:
                boxes = results[0].boxes
                if boxes is not None:
                    self.detections = []
                    for box in boxes:
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        conf = box.conf[0].cpu().numpy()
                        cls = box.cls[0].cpu().numpy()
                        self.detections.append([x1, y1, x2, y2, conf, cls])
        except Exception as e:
            self.goal_label.setText(f"YOLO error: {str(e)[:30]}")

    def _draw_detections(self, image):
        """Draw detection boxes."""
        if not self.detections:
            return image
        
        image = image.copy()
        for detection in self.detections:
            x1, y1, x2, y2, conf, cls = detection
            x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
            
            # Green for selected, red for others
            if (self.selected_object is not None and 
                np.array_equal(detection, self.selected_object)):
                color = (0, 255, 0)
                thickness = 3
            else:
                color = (255, 0, 0)
                thickness = 2
            
            cv2.rectangle(image, (x1, y1), (x2, y2), color, thickness)
            
            # Draw label
            class_name = self.yolo_model.names[int(cls)]
            label = f"{class_name} {conf:.2f}"
            cv2.putText(image, label, (x1, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        
        return image

    def _display_tof(self, ranges):
        parts = [f"S{i}: {r:.2f} m" for i, r in enumerate(ranges)]
        self.tof_label.setText("ToF — " + "   |   ".join(parts))
    
    def _toggle_recording(self):
        if self.node.goal_crop is None:
            return
        self.node.recording = not self.node.recording
        if self.node.recording:
            self.record_btn.setText("⏹ Stop [R]")
            self.status_label.setText("🔴 RECORDING")
        else:
            self.node._save_trajectory()
            self.record_btn.setText("⏺ Record [R]")
            self.status_label.setText(KEY_BINDINGS)


class GoalTeleopNode(Node):
    def __init__(self):
        super().__init__('goal_teleop_node')
        self.bridge = CvBridge()
        self.latest_image = None
        self.tof_ranges = []
        self.current_arm_x = None
        self.current_arm_z = None
        
        # Goal conditioning
        self.goal_click = None
        self.goal_crop = None
        
        # Recording
        self.recording = False
        self.images = []
        self.image_timestamps = []
        self.actions_vel = []
        self.actions_arm = []
        self.actions_gripper = []
        self.action_timestamps = []
        
        self.current_vel = [0.0, 0.0, 0.0]
        self.current_arm = [0.0, 0.0]
        self.current_gripper = 0
        
        # Output directory
        self.declare_parameter('output_dir', str(Path.home() / 'robomaster_data_goal'))
        output_dir_str = self.get_parameter('output_dir').value
        self.output_dir = Path(output_dir_str).expanduser()
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.cmd_vel_pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(Image, '/camera/image_color', self._image_cb, 10)
        self.create_subscription(geometry_msgs.msg.PointStamped, '/arm_position', self._arm_position_cb, 10)
        for i in range(4):
            self.create_subscription(
                Range, f'/range_{i}',
                lambda msg, idx=i: self._tof_cb(msg, idx), 10)

        self.gripper_client = ActionClient(self, GripperControl, '/gripper')
        self.arm_client = ActionClient(self, MoveArm, '/move_arm')
        
        self.get_logger().info(f'Goal Teleop Node initialized. Data: {self.output_dir}')

    def _image_cb(self, msg):
        try:
            img = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
            self.latest_image = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        except Exception as e:
            self.get_logger().error(f'Image error: {e}')

    def _tof_cb(self, msg, idx):
        while len(self.tof_ranges) <= idx:
            self.tof_ranges.append(0.0)
        self.tof_ranges[idx] = msg.range

    def _arm_position_cb(self, msg):
        self.current_arm_x = msg.point.x
        self.current_arm_z = msg.point.z
        self.current_arm = [msg.point.x, msg.point.z]
    
    def set_goal(self, x, y):
        """Set goal from click coordinates."""
        if self.latest_image is None:
            return
        
        h, w = self.latest_image.shape[:2]
        half_size = 32
        
        x1 = max(0, x - half_size)
        y1 = max(0, y - half_size)
        x2 = min(w, x + half_size)
        y2 = min(h, y + half_size)
        
        crop = self.latest_image[y1:y2, x1:x2]
        self.goal_crop = cv2.resize(crop, (64, 64))
        self.goal_click = (x, y)

    def send_gripper_goal(self, open_gripper):
        if not self.gripper_client.wait_for_server(timeout_sec=1.0):
            return
        goal = GripperControl.Goal()
        goal.target_state = GripperControl.Goal.OPEN if open_gripper else GripperControl.Goal.CLOSE
        goal.power = 0.5
        self.gripper_client.send_goal_async(goal)
        self.current_gripper = 1 if open_gripper else 2
        if self.recording:
            self.record_frame()

    def send_arm_goal(self, x, z):
        if not self.arm_client.wait_for_server(timeout_sec=1.0):
            return
        goal = MoveArm.Goal()
        goal.x = float(x)
        goal.z = float(z)
        self.arm_client.send_goal_async(goal)
        self.current_arm_x = x
        self.current_arm_z = z

    def move_arm_relative(self, dx, dz):
        if self.current_arm_x is None or self.current_arm_z is None:
            return
        target_x = self.current_arm_x + dx
        target_z = self.current_arm_z + dz
        self.send_arm_goal(target_x, target_z)
    
    def record_frame(self):
        if not self.recording or self.latest_image is None:
            return
        
        self.images.append(self.latest_image.copy())
        self.image_timestamps.append(self.get_clock().now().nanoseconds / 1e9)
        
        self.actions_vel.append(self.current_vel.copy())
        self.actions_arm.append(self.current_arm.copy())
        self.actions_gripper.append(self.current_gripper)
        self.action_timestamps.append(self.get_clock().now().nanoseconds / 1e9)
        
        self.current_gripper = 0
    
    def _save_trajectory(self):
        if len(self.images) == 0:
            return
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = self.output_dir / f'goal_trajectory_{timestamp}.h5'
        
        with h5py.File(filename, 'w') as f:
            obs_grp = f.create_group('observations')
            obs_grp.create_dataset('images', data=np.array(self.images, dtype=np.uint8))
            obs_grp.create_dataset('timestamps', data=np.array(self.image_timestamps))
            
            goal_grp = f.create_group('goal')
            goal_grp.create_dataset('crop', data=self.goal_crop)
            goal_grp.create_dataset('click', data=np.array(self.goal_click))
            
            act_grp = f.create_group('actions')
            act_grp.create_dataset('cmd_vel', data=np.array(self.actions_vel))
            act_grp.create_dataset('arm_position', data=np.array(self.actions_arm))
            act_grp.create_dataset('gripper', data=np.array(self.actions_gripper))
            act_grp.create_dataset('timestamps', data=np.array(self.action_timestamps))
        
        self.get_logger().info(f'Saved {len(self.images)} frames to {filename}')
        
        # Reset
        self.images = []
        self.image_timestamps = []
        self.actions_vel = []
        self.actions_arm = []
        self.actions_gripper = []
        self.action_timestamps = []


def main(args=None):
    rclpy.init(args=args)
    node = GoalTeleopNode()
    app = QApplication(sys.argv)
    gui = GoalTeleopGUI(node)
    gui.show()

    timer = QTimer()
    timer.timeout.connect(lambda: rclpy.spin_once(node, timeout_sec=0))
    timer.start(10)

    update_timer = QTimer()
    def update_display():
        if node.latest_image is not None:
            gui.update_image_signal.emit(node.latest_image)
        if node.tof_ranges:
            gui.update_tof_signal.emit(node.tof_ranges)
    update_timer.timeout.connect(update_display)
    update_timer.start(50)
    
    velocity_timer = QTimer()
    velocity_timer.timeout.connect(gui._update_smooth_velocity)
    velocity_timer.start(50)

    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
