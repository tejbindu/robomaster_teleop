# Autonomous Control

Run trained policy on the robot with GUI control.

## Usage

```bash
# Make sure robot driver is running
ros2 run robomaster_ros robomaster_driver

# Start autonomous control
ros2 run ep_core_teleop autonomous_control \
    --model /path/to/best_model.pth \
    --model_type resnet18 \
    --control_freq 10
```

## GUI Controls

- **▶ Start Autonomous**: Begin autonomous control using the trained model
- **⏹ Stop**: Stop autonomous mode and halt robot
- **Space**: Toggle autonomous mode on/off
- **Esc**: Emergency stop

## Features

- Real-time camera feed display
- Model inference at configurable frequency (default 10 Hz)
- Instant stop capability
- Status display showing model info and state
- Frame stacking support for temporal models

## Safety

- Robot stops immediately when autonomous mode is disabled
- Emergency stop with Esc key
- Visual feedback of autonomous state (green = running)

## Arguments

- `--model`: Path to trained model checkpoint (required)
- `--model_type`: Model architecture (resnet18, resnet34, mobilenet_v2)
- `--frame_stack`: Number of frames to stack (must match training)
- `--control_freq`: Control loop frequency in Hz (default: 10)

## Example

```bash
ros2 run ep_core_teleop autonomous_control \
    --model ~/experiments/run1/best_model.pth \
    --model_type resnet18 \
    --frame_stack 1 \
    --control_freq 10
```
