#!/usr/bin/env python3
"""Utility to inspect recorded trajectory data."""
import h5py
import sys
from pathlib import Path


def inspect_trajectory(filepath):
    """Print summary of trajectory file."""
    with h5py.File(filepath, 'r') as f:
        print(f"\n{'='*60}")
        print(f"Trajectory: {Path(filepath).name}")
        print(f"{'='*60}\n")
        
        # Metadata
        print("Metadata:")
        print(f"  Samples: {f.attrs['num_samples']}")
        print(f"  Duration: {f.attrs['duration']:.2f} seconds")
        print(f"  Image shape: {f.attrs['image_shape']}")
        print(f"  Frequency: {f.attrs['num_samples'] / f.attrs['duration']:.1f} Hz\n")
        
        # Observations
        print("Observations:")
        print(f"  images: {f['observations/images'].shape} {f['observations/images'].dtype}")
        print(f"  timestamps: {f['observations/timestamps'].shape}\n")
        
        # Actions
        print("Actions:")
        print(f"  cmd_vel: {f['actions/cmd_vel'].shape} {f['actions/cmd_vel'].dtype}")
        print(f"  arm_position: {f['actions/arm_position'].shape} {f['actions/arm_position'].dtype}")
        print(f"  gripper: {f['actions/gripper'].shape} {f['actions/gripper'].dtype}")
        print(f"  timestamps: {f['actions/timestamps'].shape}\n")
        
        # Action statistics
        import numpy as np
        vel = f['actions/cmd_vel'][:]
        gripper = f['actions/gripper'][:]
        
        print("Action Statistics:")
        print(f"  cmd_vel range: vx=[{vel[:,0].min():.2f}, {vel[:,0].max():.2f}], "
              f"vy=[{vel[:,1].min():.2f}, {vel[:,1].max():.2f}], "
              f"wz=[{vel[:,2].min():.2f}, {vel[:,2].max():.2f}]")
        print(f"  Gripper actions: none={np.sum(gripper==0)}, "
              f"open={np.sum(gripper==1)}, close={np.sum(gripper==2)}")
        print(f"\n{'='*60}\n")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python3 inspect_trajectory.py <trajectory.h5>")
        sys.exit(1)
    
    inspect_trajectory(sys.argv[1])
