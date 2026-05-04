# Trajectory Viewer

## Quick Start

```bash
source install/setup.bash
ros2 run ep_core_teleop trajectory_viewer
```

## Features

### Load Trajectory
- Click **"📁 Load Trajectory"** button
- Navigate to `~/robomaster_data/`
- Select a `.h5` file

### Navigation
- **Slider**: Drag to jump to any frame
- **◀ Prev / Next ▶**: Step through frames one at a time
- **▶ Play / ⏸ Pause**: Auto-play through trajectory
- **Speed slider**: Adjust playback speed (0.1x - 2.0x)

### Keyboard Shortcuts
- **Space**: Toggle play/pause
- **← Left Arrow**: Previous frame
- **→ Right Arrow**: Next frame

### Display Information
- **Top bar**: Filename, total frames, duration
- **Image**: Camera observation at current frame
- **Frame counter**: Current position in trajectory
- **Action display**: Shows synchronized action values:
  - `vel`: Chassis velocity [vx, vy, wz]
  - `arm`: Arm position [x, z]
  - `gripper`: Gripper state (none/OPEN/CLOSE)

## Use Cases

1. **Verify recordings**: Check that recorded data looks correct
2. **Debug behaviors**: Step through to find problematic frames
3. **Analyze actions**: See what commands were sent at each state
4. **Quality control**: Ensure trajectories are suitable for training
5. **Demonstrations**: Show recorded behaviors to others

## Tips

- Use slower playback (0.5x) to carefully inspect actions
- Use faster playback (2.0x) to quickly scan long trajectories
- Slider is useful for jumping to specific sections
- Playback loops automatically when reaching the end
