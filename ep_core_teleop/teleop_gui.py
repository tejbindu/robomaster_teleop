#!/usr/bin/env python3
import sys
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
    def __init__(self):
        super().__init__('teleop_gui_node')
        self.bridge = CvBridge()
        self.latest_image = None
        self.tof_ranges = []
        self.current_arm_x = None
        self.current_arm_z = None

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


def main(args=None):
    rclpy.init(args=args)
    node = TeleopNode()
    app = QApplication(sys.argv)
    gui = TeleopGUI(node)
    gui.show()

    timer = QTimer()
    timer.timeout.connect(lambda: (
        rclpy.spin_once(node, timeout_sec=0.01),
        gui._update_smooth_velocity(),
        gui.update_image_signal.emit(node.latest_image) if node.latest_image is not None else None,
        gui.update_tof_signal.emit(node.tof_ranges.copy()) if node.tof_ranges else None,
    ))
    timer.start(30)

    try:
        sys.exit(app.exec_())
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
