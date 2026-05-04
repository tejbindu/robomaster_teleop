# Goal-Conditioned Imitation Learning

## Overview

This system enables the robot to learn pick-and-place tasks by specifying the target object with a click.

## Data Collection

### Launch Goal-Conditioned Teleop

```bash
cd ~/project4/ros2_ws3
source install/setup.bash

ros2 launch ep_core_teleop goal_teleop.launch.py
```

### Workflow

1. **Set Goal**: Click on the target object in the camera view
   - A green circle will appear marking your selection
   - A 64x64 crop around the click is saved as the goal

2. **Start Recording**: Press `R` or click "Start Recording"
   - Only enabled after goal is set

3. **Demonstrate**: Use keyboard to demonstrate pick-and-place
   - **Chassis**: WASD + QE (rotate)
   - **Arm**: IJKL (up/down/forward/back)
   - **Gripper**: O (open), C (close)
   - **Stop**: Space

4. **Stop Recording**: Press `R` again
   - Trajectory saved to `~/robomaster_data_goal/`
   - Goal automatically reset for next demonstration

5. **Repeat**: Click new goal and record another trajectory

## Data Format

HDF5 files contain:
```
goal_trajectory_YYYYMMDD_HHMMSS.h5
├── observations/
│   ├── images (N, H, W, 3)
│   └── timestamps (N,)
├── goal/
│   ├── crop (64, 64, 3)        # Goal object crop
│   └── click (2,)              # Normalized click (x/w, y/h)
├── actions/
│   ├── cmd_vel (N, 3)
│   ├── arm_position (N, 2)
│   ├── gripper (N,)
│   └── timestamps (N,)
```

## Training

Coming next: `train_goal_conditioned.py`

## Key Features

- **Click-to-specify**: Simple goal specification
- **Goal crop**: 64x64 image patch of target object
- **All teleop features**: Full control (chassis, arm, gripper)
- **Visual feedback**: Green marker shows selected goal
- **Automatic reset**: Goal cleared after each recording

## Tips

- Click center of object for best results
- Collect 10-20 demonstrations per object
- Vary object positions and orientations
- Include failed attempts (robot learns from them too)
