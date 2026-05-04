# Data Recording System

## Overview
Records state-action trajectories during teleoperation for imitation learning or behavior cloning.

## Architecture

### Components
1. **TeleopNode** (`teleop_gui.py`) - Teleoperation interface with recording toggle
2. **DataRecorder** (`data_recorder.py`) - Separate node that records synchronized state-action pairs
3. **Launch file** (`teleop_with_recording.launch.py`) - Starts both nodes together

### Data Flow
```
User Input → TeleopNode → /cmd_vel, /cmd_arm, /gripper_* topics
                       ↓
                  DataRecorder subscribes to:
                    - /camera/image_color (state)
                    - /cmd_vel (action)
                    - /cmd_arm (action)
                    - /gripper_open, /gripper_close (action)
                       ↓
                  Saves to HDF5 file
```

## Usage

### Start Recording Session
```bash
source install/setup.bash
ros2 launch ep_core_teleop teleop_with_recording.launch.py
```

### Control Recording
- **Press 'R' key** or click **"⏺ Record"** button to start recording
- **Press 'R' again** or click **"⏹ Stop"** to stop and save
- Button turns red when recording

### Output Location
Default: `~/robomaster_data/trajectory_YYYYMMDD_HHMMSS.h5`

Change output directory:
```bash
ros2 launch ep_core_teleop teleop_with_recording.launch.py output_dir:=/path/to/data
```

## Data Format

### HDF5 Structure
```
trajectory_YYYYMMDD_HHMMSS.h5
├── observations/
│   ├── images          # (N, H, W, 3) uint8 - RGB camera images
│   └── timestamps      # (N,) float64 - image capture times
├── actions/
│   ├── cmd_vel         # (N, 3) float32 - [vx, vy, wz] chassis velocities
│   ├── arm_position    # (N, 2) float32 - [x, z] arm position
│   ├── gripper         # (N,) int8 - 0=none, 1=open, 2=close
│   └── timestamps      # (N,) float64 - action command times
└── attributes:
    ├── num_samples     # Total number of state-action pairs
    ├── duration        # Recording duration in seconds
    └── image_shape     # (H, W, 3) image dimensions
```

### Action Space
- **cmd_vel**: Chassis velocity commands
  - `vx`: forward/backward velocity (m/s)
  - `vy`: left/right strafe velocity (m/s)
  - `wz`: rotation velocity (rad/s)
- **arm_position**: Arm endpoint position (m)
  - `x`: forward/backward from base
  - `z`: up/down from base
- **gripper**: Discrete gripper state
  - `0`: no action
  - `1`: open command
  - `2`: close command

### Synchronization
- Each action is paired with the **most recent camera image** at the time the action was sent
- Timestamps allow post-processing alignment if needed
- Recording triggered on `/cmd_vel` messages (chassis commands)

## Inspection

### View Trajectory Summary
```bash
python3 src/ep_core_teleop/scripts/inspect_trajectory.py ~/robomaster_data/trajectory_*.h5
```

### Visualize Trajectory (GUI)
```bash
source install/setup.bash
ros2 run ep_core_teleop trajectory_viewer
```

**Features:**
- Load and visualize recorded trajectories
- Frame-by-frame navigation with slider
- Play/pause with adjustable speed (0.1x - 2.0x)
- Display synchronized images and actions
- Keyboard shortcuts: Space (play/pause), ← → (prev/next frame)

Output example:
```
============================================================
Trajectory: trajectory_20260502_161500.h5
============================================================

Metadata:
  Samples: 342
  Duration: 15.23 seconds
  Image shape: (480, 640, 3)
  Frequency: 22.4 Hz

Observations:
  images: (342, 480, 640, 3) uint8
  timestamps: (342,)

Actions:
  cmd_vel: (342, 3) float32
  arm_position: (342, 2) float32
  gripper: (342,) int8
  timestamps: (342,)

Action Statistics:
  cmd_vel range: vx=[-0.30, 0.30], vy=[-0.30, 0.30], wz=[-0.50, 0.50]
  Gripper actions: none=340, open=1, close=1
```

### Load Data in Python
```python
import h5py
import numpy as np

with h5py.File('trajectory_20260502_161500.h5', 'r') as f:
    images = f['observations/images'][:]  # (N, H, W, 3)
    actions = f['actions/cmd_vel'][:]     # (N, 3)
    
    # Access specific samples
    first_image = images[0]
    first_action = actions[0]
    
    # Iterate through trajectory
    for i in range(len(images)):
        img = images[i]
        action = actions[i]
        # Process state-action pair
```

## Design Decisions

### 1. Separate Recorder Node
- **Pro**: Clean separation, reusable, doesn't bloat teleop code
- **Pro**: Can be started/stopped independently
- **Con**: Requires topic communication overhead (minimal)

### 2. HDF5 Format
- **Pro**: Efficient storage with compression
- **Pro**: Fast random access to samples
- **Pro**: Standard format for ML datasets
- **Pro**: Stores metadata alongside data

### 3. Recording Trigger on cmd_vel
- Records when robot is actively commanded
- Avoids storing redundant idle frames
- Captures actual control frequency (~30 Hz with smooth velocity)

### 4. Image-Action Pairing
- Uses most recent image when action is sent
- Mimics real-time control scenario
- Timestamps enable offline re-synchronization if needed

### 5. Gripper as Discrete Action
- Simplified representation (none/open/close)
- Sufficient for most manipulation tasks
- Can be extended to continuous if needed

## Tips

### Recording Quality Data
1. **Smooth movements**: The velocity smoothing helps create better training data
2. **Diverse scenarios**: Record multiple trajectories with different tasks
3. **Consistent lighting**: Keep camera conditions similar across recordings
4. **Clear objectives**: Each trajectory should demonstrate a specific behavior

### Storage Considerations
- Typical size: ~50-100 MB per minute (depends on image resolution and compression)
- 480x640 RGB images with gzip compression level 4
- Adjust compression in `data_recorder.py` if needed:
  ```python
  obs_group.create_dataset('images', data=images_array, 
                          compression='gzip', 
                          compression_opts=9)  # Higher = smaller but slower
  ```

### Troubleshooting
- **No data recorded**: Ensure robot is connected and camera is publishing
- **Missing images**: Check `/camera/image_color` topic is active
- **Sync issues**: Verify timestamps if actions seem misaligned with observations
