#!/usr/bin/env python3
"""GUI for visualizing recorded trajectory data."""
import sys
import h5py
import numpy as np
from pathlib import Path
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QSlider, 
                             QFileDialog, QSizePolicy)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QImage, QPixmap


STYLESHEET = """
QMainWindow, QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
}
QPushButton {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 5px;
    padding: 8px 16px;
    min-width: 80px;
}
QPushButton:hover { background-color: #45475a; }
QPushButton:pressed { background-color: #89b4fa; color: #1e1e2e; }
QPushButton#play { background-color: #a6e3a1; color: #1e1e2e; }
QPushButton#play:hover { background-color: #94e2d5; }
QSlider::groove:horizontal {
    height: 8px;
    background: #45475a;
    border-radius: 4px;
}
QSlider::handle:horizontal {
    background: #89b4fa;
    width: 18px;
    height: 18px;
    margin: -5px 0;
    border-radius: 9px;
}
QSlider::sub-page:horizontal { background: #89b4fa; border-radius: 4px; }
QLabel#info {
    background-color: #181825;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 8px;
    font-family: monospace;
}
QLabel#image {
    background-color: #11111b;
    border: 2px solid #45475a;
    border-radius: 6px;
}
"""


class TrajectoryViewer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Trajectory Viewer")
        self.setMinimumSize(1000, 700)
        self.setStyleSheet(STYLESHEET)
        
        # Data
        self.trajectory_file = None
        self.images = None
        self.actions_vel = None
        self.actions_arm = None
        self.actions_gripper = None
        self.image_timestamps = None
        self.action_timestamps = None
        self.num_samples = 0
        self.current_idx = 0
        self.playing = False
        self.show_active_only = False
        self.active_indices = None  # Indices of active actions
        
        # UI Setup
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        
        # Top controls
        top_controls = QHBoxLayout()
        self.load_btn = QPushButton("📁 Load Trajectory")
        self.load_btn.clicked.connect(self.load_trajectory)
        top_controls.addWidget(self.load_btn)
        
        self.subsample_btn = QPushButton("⚡ Active Only")
        self.subsample_btn.setEnabled(False)
        self.subsample_btn.setCheckable(True)
        self.subsample_btn.clicked.connect(self.toggle_active_only)
        top_controls.addWidget(self.subsample_btn)
        
        self.file_label = QLabel("No file loaded")
        self.file_label.setObjectName("info")
        top_controls.addWidget(self.file_label, 1)
        layout.addLayout(top_controls)
        
        # Image display
        self.image_label = QLabel("Load a trajectory file to begin")
        self.image_label.setObjectName("image")
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout.addWidget(self.image_label, 1)
        
        # Info display
        self.info_label = QLabel("Frame: - / -")
        self.info_label.setObjectName("info")
        layout.addWidget(self.info_label)
        
        self.action_label = QLabel("Action: -")
        self.action_label.setObjectName("info")
        layout.addWidget(self.action_label)
        
        # Slider
        slider_layout = QHBoxLayout()
        self.frame_slider = QSlider(Qt.Horizontal)
        self.frame_slider.setEnabled(False)
        self.frame_slider.valueChanged.connect(self.on_slider_change)
        slider_layout.addWidget(QLabel("Frame:"))
        slider_layout.addWidget(self.frame_slider, 1)
        layout.addLayout(slider_layout)
        
        # Playback controls
        controls = QHBoxLayout()
        self.play_btn = QPushButton("▶ Play")
        self.play_btn.setObjectName("play")
        self.play_btn.setEnabled(False)
        self.play_btn.clicked.connect(self.toggle_play)
        
        self.prev_btn = QPushButton("◀ Prev")
        self.prev_btn.setEnabled(False)
        self.prev_btn.clicked.connect(self.prev_frame)
        
        self.next_btn = QPushButton("Next ▶")
        self.next_btn.setEnabled(False)
        self.next_btn.clicked.connect(self.next_frame)
        
        self.speed_label = QLabel("Speed: 1x")
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(1, 20)
        self.speed_slider.setValue(10)
        self.speed_slider.setMaximumWidth(150)
        self.speed_slider.valueChanged.connect(self.update_speed)
        
        controls.addWidget(self.prev_btn)
        controls.addWidget(self.play_btn)
        controls.addWidget(self.next_btn)
        controls.addStretch()
        controls.addWidget(self.speed_label)
        controls.addWidget(self.speed_slider)
        layout.addLayout(controls)
        
        # Playback timer
        self.play_timer = QTimer()
        self.play_timer.timeout.connect(self.next_frame)
        self.playback_interval = 33  # ~30 Hz
        
    def load_trajectory(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Load Trajectory", str(Path.home() / "robomaster_data"),
            "HDF5 Files (*.h5 *.hdf5)")
        
        if not filepath:
            return
        
        try:
            with h5py.File(filepath, 'r') as f:
                self.images = f['observations/images'][:]
                self.actions_vel = f['actions/cmd_vel'][:]
                self.actions_arm = f['actions/arm_position'][:]
                self.actions_gripper = f['actions/gripper'][:]
                self.image_timestamps = f['observations/timestamps'][:]
                self.action_timestamps = f['actions/timestamps'][:]
                self.num_samples = f.attrs['num_samples']
                duration = f.attrs['duration']
            
            self.trajectory_file = Path(filepath).name
            self.file_label.setText(
                f"{self.trajectory_file} | {self.num_samples} frames | {duration:.1f}s")
            
            self.frame_slider.setRange(0, self.num_samples - 1)
            self.frame_slider.setEnabled(True)
            self.play_btn.setEnabled(True)
            self.prev_btn.setEnabled(True)
            self.next_btn.setEnabled(True)
            self.subsample_btn.setEnabled(True)
            
            self.current_idx = 0
            self._compute_active_indices()
            self.display_frame(0)
            
        except Exception as e:
            self.file_label.setText(f"Error loading file: {e}")
    
    def display_frame(self, logical_idx):
        if self.images is None:
            return
        
        # Convert logical to actual index
        actual_idx = self._get_display_idx(logical_idx)
        if actual_idx >= self.num_samples:
            return
        
        self.current_idx = logical_idx
        
        # Display image
        img = self.images[actual_idx]
        h, w, ch = img.shape
        qt_img = QImage(img.data, w, h, ch * w, QImage.Format_RGB888)
        self.image_label.setPixmap(
            QPixmap.fromImage(qt_img).scaled(
                self.image_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        
        # Display info
        max_idx = self._get_max_logical_idx()
        self.info_label.setText(f"Frame: {logical_idx + 1} / {max_idx + 1} (actual: {actual_idx + 1})")
        
        # Display action
        vel = self.actions_vel[actual_idx]
        arm = self.actions_arm[actual_idx]
        gripper = self.actions_gripper[actual_idx]
        gripper_str = {0: "none", 1: "OPEN", 2: "CLOSE"}[gripper]
        
        self.action_label.setText(
            f"Action: vel=[vx:{vel[0]:+.2f}, vy:{vel[1]:+.2f}, wz:{vel[2]:+.2f}] | "
            f"arm=[x:{arm[0]:.3f}, z:{arm[1]:.3f}] | gripper={gripper_str}")
        
        # Update slider without triggering callback
        self.frame_slider.blockSignals(True)
        self.frame_slider.setValue(logical_idx)
        self.frame_slider.setRange(0, max_idx)
        self.frame_slider.blockSignals(False)
    
    def on_slider_change(self, value):
        if not self.playing:
            self.display_frame(value)
    
    def prev_frame(self):
        if self.current_idx > 0:
            self.display_frame(self.current_idx - 1)
    
    def next_frame(self):
        max_idx = self._get_max_logical_idx()
        if self.current_idx < max_idx:
            self.display_frame(self.current_idx + 1)
        else:
            # Loop back to start
            self.display_frame(0)
    
    def toggle_play(self):
        self.playing = not self.playing
        if self.playing:
            self.play_btn.setText("⏸ Pause")
            self.play_timer.start(self.playback_interval)
        else:
            self.play_btn.setText("▶ Play")
            self.play_timer.stop()
    
    def update_speed(self, value):
        # value: 1-20, map to 0.1x - 2.0x
        speed = value / 10.0
        self.speed_label.setText(f"Speed: {speed:.1f}x")
        self.playback_interval = int(33 / speed)  # Base 30 Hz
        if self.playing:
            self.play_timer.setInterval(self.playback_interval)
    
    def _compute_active_indices(self):
        """Compute indices of active action frames (matching training logic)."""
        if self.actions_vel is None:
            return
        
        active = []
        
        for i in range(self.num_samples):
            vel = self.actions_vel[i]
            arm = self.actions_arm[i]
            gripper = self.actions_gripper[i]
            
            vel_active = np.any(np.abs(vel) >= 0.1)
            arm_active = np.any(np.abs(arm) >= 0.01)
            gripper_active = (gripper != 0)
            
            # Include if at least one action is active
            if vel_active or arm_active or gripper_active:
                active.append(i)
        
        self.active_indices = active
        print(f"Active frames: {len(active)} / {self.num_samples}")
    
    def toggle_active_only(self):
        """Toggle showing only active action frames."""
        self.show_active_only = self.subsample_btn.isChecked()
        
        if self.show_active_only:
            self.subsample_btn.setText("⚡ Active: ON")
            total = len(self.active_indices)
            self.file_label.setText(
                f"{self.trajectory_file} | {total}/{self.num_samples} active frames")
        else:
            self.subsample_btn.setText("⚡ Active Only")
            self.file_label.setText(
                f"{self.trajectory_file} | {self.num_samples} frames")
        
        # Reset to first frame
        self.current_idx = 0
        self.display_frame(0)
    
    def _get_display_idx(self, logical_idx):
        """Convert logical index to actual frame index based on active-only mode."""
        if self.show_active_only and self.active_indices:
            if logical_idx >= len(self.active_indices):
                return self.active_indices[-1]
            return self.active_indices[logical_idx]
        return logical_idx
    
    def _get_max_logical_idx(self):
        """Get maximum logical index based on active-only mode."""
        if self.show_active_only and self.active_indices:
            return len(self.active_indices) - 1
        return self.num_samples - 1
    
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space:
            if self.play_btn.isEnabled():
                self.toggle_play()
        elif event.key() == Qt.Key_Left:
            self.prev_frame()
        elif event.key() == Qt.Key_Right:
            self.next_frame()


def main():
    app = QApplication(sys.argv)
    viewer = TrajectoryViewer()
    viewer.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
