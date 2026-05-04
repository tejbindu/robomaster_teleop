#!/usr/bin/env python3
import sys
import torch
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
import std_msgs.msg
import torchvision.transforms as T
from PIL import Image as PILImage
from collections import deque
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QSlider, QGroupBox,
                             QSizePolicy, QFrame)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap, QFont, QKeySequence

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
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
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
QPushButton#stop:hover { background-color: #eba0ac; }
QPushButton#open { background-color: #a6e3a1; color: #1e1e2e; }
QPushButton#open:hover { background-color: #94e2d5; }
QPushButton#close { background-color: #fab387; color: #1e1e2e; }
QPushButton#close:hover { background-color: #f9e2af; }
QPushButton#autonomous { background-color: #a6e3a1; color: #1e1e2e; font-weight: bold; }
QPushButton#autonomous:hover { background-color: #94e2d5; }
QPushButton#autonomous_stop { background-color: #f38ba8; color: #1e1e2e; font-weight: bold; }
QPushButton#autonomous_stop:hover { background-color: #eba0ac; }
QSlider::groove:horizontal {
    height: 6px;
    background: #45475a;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #89b4fa;
    width: 14px;
    height: 14px;
    margin: -4px 0;
    border-radius: 7px;
}
QSlider::sub-page:horizontal { background: #89b4fa; border-radius: 3px; }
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
    "Keyboard:  W/↑ Forward  S/↓ Backward  A/← Strafe Left  D/→ Strafe Right"
    "  Q Rotate Left  E Rotate Right  Space Stop  O Open Gripper  C Close Gripper  P Pause Gripper"
    "  I/K Arm Z±2cm  J/L Arm X±2cm"
)


class TeleopGUI(QMainWindow):
    update_image_signal = pyqtSignal(object)
    update_tof_signal = pyqtSignal(list)

    def __init__(self, node):
        super().__init__()
        self.node = node
        self._pressed_keys = set()
        self._arm_keys_handled = set()  # Track which arm keys were already handled
        
        # Smooth velocity control
        self._current_vx = 0.0
        self._current_vy = 0.0
        self._current_wz = 0.0
        self._target_vx = 0.0
        self._target_vy = 0.0
        self._target_wz = 0.0
        self._accel_rate = 0.15  # Acceleration per update cycle
        
        # Recording control
        self._recording = False
        
        self.setWindowTitle("Robomaster EP — Teleop Control")
        self.setMinimumSize(1280, 720)
        self.setStyleSheet(STYLESHEET)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 4)
        root.setSpacing(6)

        content = QHBoxLayout()
        content.setSpacing(10)
        root.addLayout(content, 1)

        # ── Left: camera ──────────────────────────────────────────────────────
        left = QVBoxLayout()
        left.setSpacing(6)

        self.camera_label = QLabel(alignment=Qt.AlignCenter)
        self.camera_label.setObjectName("camera")
        self.camera_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.camera_label.setText("No camera feed")
        left.addWidget(self.camera_label, 1)

        self.tof_label = QLabel("ToF: waiting…")
        self.tof_label.setObjectName("tof")
        left.addWidget(self.tof_label)

        content.addLayout(left, 3)

        # ── Right: controls ───────────────────────────────────────────────────
        right = QVBoxLayout()
        right.setSpacing(8)

        # Autonomous Control
        auto_group = QGroupBox("Autonomous Control")
        auto_layout = QVBoxLayout()
        
        self.start_auto_btn = QPushButton("▶ Start Autonomous")
        self.start_auto_btn.setObjectName("autonomous")
        self.start_auto_btn.setFixedHeight(45)
        self.start_auto_btn.clicked.connect(self._start_autonomous)
        
        self.stop_auto_btn = QPushButton("⏹ Stop Autonomous")
        self.stop_auto_btn.setObjectName("autonomous_stop")
        self.stop_auto_btn.setFixedHeight(45)
        self.stop_auto_btn.setEnabled(False)
        self.stop_auto_btn.clicked.connect(self._stop_autonomous)
        
        # Control frequency slider
        freq_layout = QHBoxLayout()
        freq_layout.addWidget(QLabel("Control Freq:"))
        self.freq_slider = QSlider(Qt.Horizontal)
        self.freq_slider.setRange(5, 30)
        self.freq_slider.setValue(10)
        self.freq_slider.valueChanged.connect(self._update_control_freq)
        freq_layout.addWidget(self.freq_slider)
        self.freq_label = QLabel("10 Hz")
        freq_layout.addWidget(self.freq_label)
        
        # Action display
        self.action_label = QLabel("Actions: vx=0.00, vy=0.00, wz=0.00")
        self.action_label.setObjectName("status")
        
        auto_layout.addWidget(self.start_auto_btn)
        auto_layout.addWidget(self.stop_auto_btn)
        auto_layout.addLayout(freq_layout)
        auto_layout.addWidget(self.action_label)
        auto_group.setLayout(auto_layout)
        right.addWidget(auto_group)

        # Chassis
        chassis_group = QGroupBox("Chassis Control")
        cg_layout = QVBoxLayout()
        cg_layout.setSpacing(4)

        def nav_btn(label, press_cb):
            b = QPushButton(label)
            b.pressed.connect(press_cb)
            b.released.connect(self.stop_robot)
            b.setFixedHeight(38)
            return b

        row1 = QHBoxLayout()
        row1.addStretch()
        row1.addWidget(nav_btn("▲  Forward  [W]", lambda: self.move_robot(0.3, 0.0, 0.0)))
        row1.addStretch()

        row2 = QHBoxLayout()
        row2.addWidget(nav_btn("◀  Left  [A]", lambda: self.move_robot(0.0, 0.3, 0.0)))
        stop_btn = QPushButton("⊗  Stop  [Space]")
        stop_btn.setObjectName("stop")
        stop_btn.setFixedHeight(38)
        stop_btn.clicked.connect(self.stop_robot)
        row2.addWidget(stop_btn)
        row2.addWidget(nav_btn("▶  Right  [D]", lambda: self.move_robot(0.0, -0.3, 0.0)))

        row3 = QHBoxLayout()
        row3.addStretch()
        row3.addWidget(nav_btn("▼  Backward  [S]", lambda: self.move_robot(-0.3, 0.0, 0.0)))
        row3.addStretch()

        row4 = QHBoxLayout()
        row4.addWidget(nav_btn("⟲  Rotate Left  [Q]", lambda: self.move_robot(0.0, 0.0, 0.5)))
        row4.addWidget(nav_btn("⟳  Rotate Right  [E]", lambda: self.move_robot(0.0, 0.0, -0.5)))

        for row in (row1, row2, row3, row4):
            cg_layout.addLayout(row)
        chassis_group.setLayout(cg_layout)
        right.addWidget(chassis_group)

        # Arm
        arm_group = QGroupBox("Arm Control")
        ag_layout = QVBoxLayout()
        ag_layout.setSpacing(4)

        self.arm_x_label = QLabel("X: 0.150 m")
        self.arm_x_slider = QSlider(Qt.Horizontal)
        self.arm_x_slider.setRange(50, 250)
        self.arm_x_slider.setValue(150)
        self.arm_x_slider.valueChanged.connect(self._update_arm_labels)

        self.arm_z_label = QLabel("Z: 0.100 m")
        self.arm_z_slider = QSlider(Qt.Horizontal)
        self.arm_z_slider.setRange(-50, 200)
        self.arm_z_slider.setValue(100)
        self.arm_z_slider.valueChanged.connect(self._update_arm_labels)

        move_arm_btn = QPushButton("Send Arm Position")
        move_arm_btn.setFixedHeight(34)
        move_arm_btn.clicked.connect(self._move_arm)

        # Relative movement controls
        rel_label = QLabel("Relative: I/K (±2cm Z)  J/L (±2cm X)")
        rel_label.setStyleSheet("color: #89b4fa; font-size: 11px;")

        for w in (self.arm_x_label, self.arm_x_slider,
                  self.arm_z_label, self.arm_z_slider, move_arm_btn, rel_label):
            ag_layout.addWidget(w)
        arm_group.setLayout(ag_layout)
        right.addWidget(arm_group)

        # Gripper
        gripper_group = QGroupBox("Gripper Control")
        gg_layout = QVBoxLayout()

        btn_row = QHBoxLayout()
        open_btn = QPushButton("Open  [O]")
        open_btn.setObjectName("open")
        open_btn.setFixedHeight(36)
        open_btn.clicked.connect(lambda: self.node.send_gripper_goal(True))

        close_btn = QPushButton("Close  [C]")
        close_btn.setObjectName("close")
        close_btn.setFixedHeight(36)
        close_btn.clicked.connect(lambda: self.node.send_gripper_goal(False))

        pause_btn = QPushButton("Pause  [P]")
        pause_btn.setFixedHeight(36)
        pause_btn.clicked.connect(self.node.pause_gripper)

        btn_row.addWidget(open_btn)
        btn_row.addWidget(close_btn)
        btn_row.addWidget(pause_btn)
        gg_layout.addLayout(btn_row)
        gripper_group.setLayout(gg_layout)
        right.addWidget(gripper_group)

        right.addStretch()
        content.addLayout(right, 1)

        # ── Status bar ────────────────────────────────────────────────────────
        status_row = QHBoxLayout()
        
        self.status_label = QLabel(KEY_BINDINGS)
        self.status_label.setObjectName("status")
        self.status_label.setWordWrap(True)
        status_row.addWidget(self.status_label, 1)
        
        self.record_btn = QPushButton("⏺ Record [R]")
        self.record_btn.setFixedWidth(120)
        self.record_btn.setCheckable(True)
        self.record_btn.clicked.connect(self._toggle_recording)
        status_row.addWidget(self.record_btn)
        
        root.addLayout(status_row)

        self.update_image_signal.connect(self._display_image)
        self.update_tof_signal.connect(self._display_tof)

    # ── Keyboard ──────────────────────────────────────────────────────────────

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
        self._arm_keys_handled.discard(key)  # Reset arm key tracking
        self._apply_keys()

    def _apply_keys(self):
        if self.node.autonomous_active:
            return  # Disable manual control during autonomous
        
        k = self._pressed_keys
        self._target_vx = self._target_vy = self._target_wz = 0.0
        if Qt.Key_W in k or Qt.Key_Up in k:    self._target_vx += 0.3
        if Qt.Key_S in k or Qt.Key_Down in k:  self._target_vx -= 0.3
        if Qt.Key_A in k or Qt.Key_Left in k:  self._target_vy += 0.3
        if Qt.Key_D in k or Qt.Key_Right in k: self._target_vy -= 0.3
        if Qt.Key_Q in k:                       self._target_wz += 0.5
        if Qt.Key_E in k:                       self._target_wz -= 0.5
        if Qt.Key_Space in k:
            self._target_vx = self._target_vy = self._target_wz = 0.0
        if Qt.Key_O in k:
            self.node.send_gripper_goal(True)
        if Qt.Key_C in k:
            self.node.send_gripper_goal(False)
        if Qt.Key_P in k:
            self.node.pause_gripper()
        
        # Arm controls - only trigger once per key press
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
        
        # Recording toggle
        if Qt.Key_R in k and Qt.Key_R not in self._arm_keys_handled:
            self._toggle_recording()
            self._arm_keys_handled.add(Qt.Key_R)
    
    def _update_smooth_velocity(self):
        """Smoothly interpolate current velocity toward target velocity."""
        def smooth_step(current, target, rate):
            diff = target - current
            if abs(diff) < rate:
                return target
            return current + rate if diff > 0 else current - rate
        
        self._current_vx = smooth_step(self._current_vx, self._target_vx, self._accel_rate)
        self._current_vy = smooth_step(self._current_vy, self._target_vy, self._accel_rate)
        self._current_wz = smooth_step(self._current_wz, self._target_wz, self._accel_rate * 0.8)
        
        self.move_robot(self._current_vx, self._current_vy, self._current_wz)

    # ── Robot commands ────────────────────────────────────────────────────────

    def move_robot(self, x, y, theta):
        msg = Twist()
        msg.linear.x = float(x)
        msg.linear.y = float(y)
        msg.angular.z = float(theta)
        self.node.cmd_vel_pub.publish(msg)

    def stop_robot(self):
        self._target_vx = self._target_vy = self._target_wz = 0.0

    # ── Arm ───────────────────────────────────────────────────────────────────

    def _update_arm_labels(self):
        self.arm_x_label.setText(f"X: {self.arm_x_slider.value() / 1000.0:.3f} m")
        self.arm_z_label.setText(f"Z: {self.arm_z_slider.value() / 1000.0:.3f} m")

    def _move_arm(self):
        self.node.send_arm_goal(
            self.arm_x_slider.value() / 1000.0,
            self.arm_z_slider.value() / 1000.0)

    # ── Display ───────────────────────────────────────────────────────────────

    def _display_image(self, cv_image):
        h, w, ch = cv_image.shape
        qt_img = QImage(cv_image.data, w, h, ch * w, QImage.Format_RGB888)
        self.camera_label.setPixmap(
            QPixmap.fromImage(qt_img).scaled(
                self.camera_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _display_tof(self, ranges):
        parts = [f"S{i}: {r:.2f} m" for i, r in enumerate(ranges)]
        self.tof_label.setText("ToF — " + "   |   ".join(parts))
    
    def _start_autonomous(self):
        if not self.node.model_loaded:
            self.status_label.setText("❌ Cannot start - model not loaded")
            return
        self.node.start_autonomous()
        self.start_auto_btn.setEnabled(False)
        self.stop_auto_btn.setEnabled(True)
        self.status_label.setText("🟢 AUTONOMOUS MODE ACTIVE")
    
    def _stop_autonomous(self):
        self.node.stop_autonomous()
        self.start_auto_btn.setEnabled(True)
        self.stop_auto_btn.setEnabled(False)
        self.status_label.setText(KEY_BINDINGS)
        self.action_label.setText("Actions: vx=0.00, vy=0.00, wz=0.00")
    
    def _update_control_freq(self, value):
        self.freq_label.setText(f"{value} Hz")
        self.node.control_freq = value
    
    def update_action_display(self, action):
        self.action_label.setText(f"Actions: vx={action[0]:.2f}, vy={action[1]:.2f}, wz={action[2]:.2f}")
    
    def _toggle_recording(self):
        self._recording = not self._recording
        self.node.set_recording(self._recording)
        if self._recording:
            self.record_btn.setText("⏹ Stop [R]")
            self.record_btn.setStyleSheet("background-color: #f38ba8;")
        else:
            self.record_btn.setText("⏺ Record [R]")
            self.record_btn.setStyleSheet("")
        self.record_btn.setChecked(self._recording)


class TeleopNode(Node):
    def __init__(self, model_path=None, model_type='resnet18', frame_stack=1):
        super().__init__('teleop_gui_node')
        self.bridge = CvBridge()
        self.latest_image = None
        self.tof_ranges = []
        self.current_arm_x = None
        self.current_arm_z = None
        
        # Autonomous mode
        self.autonomous_active = False
        self.model_loaded = False
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.frame_stack = frame_stack
        self.frame_buffer = deque(maxlen=frame_stack)
        self.control_freq = 10
        self.last_action = np.array([0.0, 0.0, 0.0])
        self.last_control_time = 0
        
        # Load model if provided
        if model_path:
            self._load_model(model_path, model_type)
        
        # Image preprocessing for autonomous mode
        self.transform = T.Compose([
            T.Resize((224, 224)),
            T.ToTensor(),
            T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
        ])
        self.action_std = np.array([0.3, 0.3, 0.5], dtype=np.float32)
        self.action_mean = np.array([0.0, 0.0, 0.0], dtype=np.float32)

        self.cmd_vel_pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.cmd_arm_pub = self.create_publisher(geometry_msgs.msg.Vector3, '/cmd_arm', 10)
        self.create_subscription(Image, '/camera/image_color', self._image_cb, 10)
        self.create_subscription(geometry_msgs.msg.PointStamped, '/arm_position', self._arm_position_cb, 10)
        for i in range(4):
            self.create_subscription(
                Range, f'/range_{i}',
                lambda msg, idx=i: self._tof_cb(msg, idx), 10)

        self.gripper_client = ActionClient(self, GripperControl, '/gripper')
        self.arm_client = ActionClient(self, MoveArm, '/move_arm')
        
        # Recording control publisher
        self.recording_pub = self.create_publisher(Bool, '/recording_control', 10)
        self.gripper_open_pub = self.create_publisher(Bool, '/gripper_open', 10)
        self.gripper_close_pub = self.create_publisher(Bool, '/gripper_close', 10)
        
        self.get_logger().info('Teleop GUI Node initialized')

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

    def send_gripper_goal(self, open_gripper):
        if not self.gripper_client.wait_for_server(timeout_sec=1.0):
            self.get_logger().warn('Gripper action server not available')
            return
        goal = GripperControl.Goal()
        goal.target_state = GripperControl.Goal.OPEN if open_gripper else GripperControl.Goal.CLOSE
        goal.power = 0.5
        self.gripper_client.send_goal_async(goal)
        
        # Publish for recorder
        msg = Bool()
        msg.data = True
        if open_gripper:
            self.gripper_open_pub.publish(msg)
        else:
            self.gripper_close_pub.publish(msg)

    def pause_gripper(self):
        """Pause gripper movement at current position."""
        pause_pub = self.create_publisher(std_msgs.msg.Empty, '/gripper_pause', 10)
        pause_pub.publish(std_msgs.msg.Empty())
        self.get_logger().info('Gripper pause requested')

    def send_arm_goal(self, x, z):
        if not self.arm_client.wait_for_server(timeout_sec=1.0):
            self.get_logger().warn('Arm action server not available')
            return
        
        goal = MoveArm.Goal()
        goal.x = float(x)
        goal.z = float(z)
        self.arm_client.send_goal_async(goal)
        self.current_arm_x = x
        self.current_arm_z = z

    def move_arm_relative(self, dx: float, dz: float):
        """Move arm relative to current position."""
        if self.current_arm_x is None or self.current_arm_z is None:
            self.get_logger().warn('Arm position unknown')
            return
        target_x = self.current_arm_x + dx
        target_z = self.current_arm_z + dz
        self.get_logger().info(f'Relative move: target=({target_x:.3f}, {target_z:.3f})')
        self.send_arm_goal(target_x, target_z)
    
    def set_recording(self, recording: bool):
        """Control recording state."""
        msg = Bool()
        msg.data = recording
        self.recording_pub.publish(msg)
        self.get_logger().info(f'Recording {"started" if recording else "stopped"}')
    
    def _load_model(self, model_path, model_type):
        try:
            from pathlib import Path
            model_path = Path(model_path).expanduser()
            
            import torch.nn as nn
            import torchvision.models as models
            
            # Load checkpoint first to detect model type
            checkpoint = torch.load(model_path, map_location=self.device)
            
            # Check model type
            if 'action_map' in checkpoint and isinstance(list(checkpoint['action_map'].values())[0], tuple):
                # Single-action classification (new format)
                self.model_type = 'single_action'
                self.action_map = checkpoint['action_map']
                num_classes = len(self.action_map)
                
                class SingleActionPolicy(nn.Module):
                    def __init__(self, backbone, frame_stack, num_classes):
                        super().__init__()
                        if backbone == 'resnet18':
                            self.backbone = models.resnet18(pretrained=False)
                            feature_dim = 512
                        elif backbone == 'resnet34':
                            self.backbone = models.resnet34(pretrained=False)
                            feature_dim = 512
                        elif backbone == 'mobilenet_v2':
                            self.backbone = models.mobilenet_v2(pretrained=False)
                            feature_dim = 1280
                        
                        if backbone.startswith('resnet'):
                            self.backbone.fc = nn.Identity()
                        else:
                            self.backbone.classifier = nn.Identity()
                        
                        self.classifier = nn.Sequential(
                            nn.Linear(feature_dim, 256),
                            nn.ReLU(),
                            nn.Dropout(0.3),
                            nn.Linear(256, 128),
                            nn.ReLU(),
                            nn.Dropout(0.3),
                            nn.Linear(128, num_classes)
                        )
                    
                    def forward(self, x):
                        if x.dim() == 5:
                            B, T, C, H, W = x.shape
                            x = x.view(B, T * C, H, W)
                        features = self.backbone(x)
                        return self.classifier(features)
                
                self.model = SingleActionPolicy(model_type, self.frame_stack, num_classes)
                self.get_logger().info(f'✓ Detected single-action classification model ({num_classes} classes)')
                
            elif 'chassis_map' in checkpoint:
                # Multi-head classification
                self.model_type = 'multihead'
                self.chassis_map = checkpoint['chassis_map']
                self.arm_map = checkpoint['arm_map']
                self.gripper_map = checkpoint['gripper_map']
                
                class MultiHeadPolicy(nn.Module):
                    def __init__(self, backbone, frame_stack, num_chassis, num_arm, num_gripper):
                        super().__init__()
                        if backbone == 'resnet18':
                            self.backbone = models.resnet18(pretrained=False)
                            feature_dim = 512
                        elif backbone == 'resnet34':
                            self.backbone = models.resnet34(pretrained=False)
                            feature_dim = 512
                        elif backbone == 'mobilenet_v2':
                            self.backbone = models.mobilenet_v2(pretrained=False)
                            feature_dim = 1280
                        
                        if backbone.startswith('resnet'):
                            self.backbone.fc = nn.Identity()
                        else:
                            self.backbone.classifier = nn.Identity()
                        
                        self.shared = nn.Sequential(
                            nn.Linear(feature_dim, 256),
                            nn.ReLU(),
                            nn.Dropout(0.3)
                        )
                        
                        self.chassis_head = nn.Sequential(
                            nn.Linear(256, 128),
                            nn.ReLU(),
                            nn.Dropout(0.3),
                            nn.Linear(128, num_chassis)
                        )
                        
                        self.arm_head = nn.Sequential(
                            nn.Linear(256, 128),
                            nn.ReLU(),
                            nn.Dropout(0.3),
                            nn.Linear(128, num_arm)
                        )
                        
                        self.gripper_head = nn.Sequential(
                            nn.Linear(256, 64),
                            nn.ReLU(),
                            nn.Dropout(0.3),
                            nn.Linear(64, num_gripper)
                        )
                    
                    def forward(self, x):
                        if x.dim() == 5:
                            B, T, C, H, W = x.shape
                            x = x.view(B, T * C, H, W)
                        features = self.backbone(x)
                        shared = self.shared(features)
                        return self.chassis_head(shared), self.arm_head(shared), self.gripper_head(shared)
                
                num_chassis = len(self.chassis_map)
                num_arm = len(self.arm_map)
                num_gripper = len(self.gripper_map)
                self.model = MultiHeadPolicy(model_type, self.frame_stack, num_chassis, num_arm, num_gripper)
                self.get_logger().info(f'✓ Detected multi-head model: {num_chassis} chassis, {num_arm} arm, {num_gripper} gripper classes')
                
            elif 'action_map' in checkpoint:
                self.model_type = 'classification'
                self.action_map = checkpoint['action_map']
                num_classes = len(self.action_map)
                
                class ClassificationPolicy(nn.Module):
                    def __init__(self, backbone, frame_stack, num_classes):
                        super().__init__()
                        if backbone == 'resnet18':
                            self.backbone = models.resnet18(pretrained=False)
                            feature_dim = 512
                        elif backbone == 'resnet34':
                            self.backbone = models.resnet34(pretrained=False)
                            feature_dim = 512
                        elif backbone == 'mobilenet_v2':
                            self.backbone = models.mobilenet_v2(pretrained=False)
                            feature_dim = 1280
                        
                        if backbone.startswith('resnet'):
                            self.backbone.fc = nn.Identity()
                        else:
                            self.backbone.classifier = nn.Identity()
                        
                        self.classifier = nn.Sequential(
                            nn.Linear(feature_dim, 256),
                            nn.ReLU(),
                            nn.Dropout(0.3),
                            nn.Linear(256, 128),
                            nn.ReLU(),
                            nn.Dropout(0.3),
                            nn.Linear(128, num_classes)
                        )
                    
                    def forward(self, x):
                        if x.dim() == 5:
                            B, T, C, H, W = x.shape
                            x = x.view(B, T * C, H, W)
                        features = self.backbone(x)
                        return self.classifier(features)
                
                self.model = ClassificationPolicy(model_type, self.frame_stack, num_classes)
                self.get_logger().info(f'✓ Detected classification model with {num_classes} classes')
            else:
                self.model_type = 'regression'
                
                class CNNPolicy(nn.Module):
                    def __init__(self, backbone, frame_stack):
                        super().__init__()
                        if backbone == 'resnet18':
                            self.backbone = models.resnet18(pretrained=False)
                            feature_dim = 512
                        elif backbone == 'resnet34':
                            self.backbone = models.resnet34(pretrained=False)
                            feature_dim = 512
                        elif backbone == 'mobilenet_v2':
                            self.backbone = models.mobilenet_v2(pretrained=False)
                            feature_dim = 1280
                        
                        if backbone.startswith('resnet'):
                            self.backbone.fc = nn.Identity()
                        else:
                            self.backbone.classifier = nn.Identity()
                        
                        self.action_head = nn.Sequential(
                            nn.Linear(feature_dim, 256),
                            nn.ReLU(),
                            nn.Dropout(0.1),
                            nn.Linear(256, 128),
                            nn.ReLU(),
                            nn.Dropout(0.1),
                            nn.Linear(128, 3),
                            nn.Tanh()
                        )
                    
                    def forward(self, x):
                        if x.dim() == 5:
                            B, T, C, H, W = x.shape
                            x = x.view(B, T * C, H, W)
                        features = self.backbone(x)
                        actions = self.action_head(features)
                        return actions.view(-1, 1, 3)
                
                self.model = CNNPolicy(model_type, self.frame_stack)
                self.get_logger().info(f'✓ Detected regression model')
            
            self.model.load_state_dict(checkpoint['model_state_dict'])
            self.model = self.model.to(self.device)
            self.model.eval()
            
            self.model_loaded = True
            self.get_logger().info(f'✓ Model loaded: {model_type} ({self.model_type})')
            
        except Exception as e:
            self.get_logger().error(f'✗ Failed to load model: {e}')
            import traceback
            self.get_logger().error(traceback.format_exc())
            self.model_loaded = False
    
    def start_autonomous(self):
        if not self.model_loaded:
            return
        self.autonomous_active = True
        self.frame_buffer.clear()
        self.get_logger().info('🟢 Autonomous mode STARTED')
    
    def stop_autonomous(self):
        self.autonomous_active = False
        # Send stop command multiple times to ensure it's received
        msg = Twist()
        for _ in range(5):
            self.cmd_vel_pub.publish(msg)
        self.get_logger().info('⏹ Autonomous mode STOPPED')
    
    def autonomous_step(self):
        if not self.autonomous_active or self.latest_image is None:
            return
        
        # Always publish at high rate to avoid timeout, but only update action at control_freq
        import time
        current_time = time.time()
        
        if current_time - self.last_control_time >= 1.0 / self.control_freq:
            self.last_control_time = current_time
            
            img_pil = PILImage.fromarray(self.latest_image)
            img_tensor = self.transform(img_pil)
            self.frame_buffer.append(img_tensor)
            
            if len(self.frame_buffer) >= self.frame_stack:
                frames = torch.stack(list(self.frame_buffer)).unsqueeze(0).to(self.device)
                
                with torch.no_grad():
                    if self.model_type == 'single_action':
                        # Single-action classification: one action at a time
                        logits = self.model(frames)
                        action_class = logits.argmax(dim=1).item()
                        action_type, action_value = self.action_map[action_class]
                        
                        # Reset chassis velocity (arm/gripper don't affect this)
                        self.last_action = np.array([0.0, 0.0, 0.0], dtype=np.float32)
                        
                        # Execute the predicted action
                        if action_type == 'chassis':
                            self.last_action = np.array(action_value, dtype=np.float32)
                            self.get_logger().info(f'Chassis: class={action_class}, vel={action_value}', throttle_duration_sec=1.0)
                        elif action_type == 'arm':
                            self.move_arm_relative(action_value[0], action_value[1])
                            self.get_logger().info(f'Arm: class={action_class}, delta={action_value}', throttle_duration_sec=1.0)
                        elif action_type == 'gripper':
                            if action_value == 1:  # open
                                self.send_gripper_goal(True)
                                self.get_logger().info(f'Gripper: OPEN', throttle_duration_sec=1.0)
                            elif action_value == 2:  # close
                                self.send_gripper_goal(False)
                                self.get_logger().info(f'Gripper: CLOSE', throttle_duration_sec=1.0)
                    
                    elif self.model_type == 'classification':
                        # Single-head classification: chassis only
                        logits = self.model(frames)
                        action_class = logits.argmax(dim=1).item()
                        self.last_action = np.array(self.action_map[action_class], dtype=np.float32)
                        self.get_logger().info(f'Class: {action_class}, Action: vx={self.last_action[0]:.2f}, vy={self.last_action[1]:.2f}, wz={self.last_action[2]:.2f}', throttle_duration_sec=1.0)
                    
                    elif self.model_type == 'multihead':
                        # Multi-head classification: chassis + arm + gripper
                        chassis_logits, arm_logits, gripper_logits = self.model(frames)
                        
                        chassis_class = chassis_logits.argmax(dim=1).item()
                        arm_class = arm_logits.argmax(dim=1).item()
                        gripper_class = gripper_logits.argmax(dim=1).item()
                        
                        # Get chassis action (always execute)
                        chassis_action = self.chassis_map[chassis_class]
                        self.last_action = np.array(chassis_action, dtype=np.float32)
                        
                        # Execute arm action (always execute - no stop class)
                        arm_action = self.arm_map[arm_class]
                        self.move_arm_relative(arm_action[0], arm_action[1])
                        
                        # Execute gripper action (always execute - no none class)
                        gripper_action = self.gripper_map[gripper_class]
                        if gripper_action == 1:  # open
                            self.send_gripper_goal(True)
                        elif gripper_action == 2:  # close
                            self.send_gripper_goal(False)
                        
                        self.get_logger().info(f'Chassis:{chassis_class}, Arm:{arm_class}, Gripper:{gripper_class}', throttle_duration_sec=1.0)
                    
                    else:
                        # Regression: denormalize continuous output
                        action_normalized = self.model(frames).cpu().numpy()[0, 0]
                        self.last_action = action_normalized * self.action_std + self.action_mean
                        self.get_logger().info(f'Action: vx={self.last_action[0]:.2f}, vy={self.last_action[1]:.2f}, wz={self.last_action[2]:.2f}', throttle_duration_sec=1.0)
        
        # Always publish the last action to avoid timeout
        msg = Twist()
        msg.linear.x = float(self.last_action[0])
        msg.linear.y = float(self.last_action[1])
        msg.angular.z = float(self.last_action[2])
        self.cmd_vel_pub.publish(msg)


def main(args=None):
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', type=str, help='Path to model checkpoint')
    parser.add_argument('--model_type', type=str, default='resnet18')
    parser.add_argument('--frame_stack', type=int, default=1)
    cli_args, unknown = parser.parse_known_args()
    
    rclpy.init(args=args)
    node = TeleopNode(
        model_path=cli_args.model,
        model_type=cli_args.model_type,
        frame_stack=cli_args.frame_stack
    )
    app = QApplication(sys.argv)
    gui = TeleopGUI(node)
    gui.show()

    timer = QTimer()
    timer.timeout.connect(lambda: (
        rclpy.spin_once(node, timeout_sec=0.01),
        gui._update_smooth_velocity(),
        node.autonomous_step(),
        gui.update_action_display(node.last_action) if node.autonomous_active else None,
        gui.update_image_signal.emit(node.latest_image) if node.latest_image is not None else None,
        gui.update_tof_signal.emit(node.tof_ranges.copy()) if node.tof_ranges else None,
    ))
    timer.start(30)

    try:
        sys.exit(app.exec_())
    finally:
        node.stop_autonomous()
        # Send multiple stop commands
        msg = Twist()
        for _ in range(10):
            node.cmd_vel_pub.publish(msg)
        rclpy.spin_once(node, timeout_sec=0.1)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
