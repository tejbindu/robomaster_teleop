#!/bin/bash
# Verification script for ep_core_teleop package

echo "=========================================="
echo "EP Core Teleop - Installation Verification"
echo "=========================================="
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if ROS2 is sourced
if [ -z "$ROS_DISTRO" ]; then
    echo -e "${RED}✗ ROS2 not sourced${NC}"
    echo "  Please run: source /opt/ros/<distro>/setup.bash"
    exit 1
else
    echo -e "${GREEN}✓ ROS2 sourced (${ROS_DISTRO})${NC}"
fi

# Check if workspace is sourced
if [ -z "$COLCON_PREFIX_PATH" ]; then
    echo -e "${YELLOW}⚠ Workspace not sourced${NC}"
    echo "  Please run: source install/setup.bash"
    echo ""
fi

# Check if package exists
echo ""
echo "Checking package installation..."
if ros2 pkg list | grep -q "ep_core_teleop"; then
    echo -e "${GREEN}✓ Package ep_core_teleop found${NC}"
else
    echo -e "${RED}✗ Package ep_core_teleop not found${NC}"
    echo "  Please build the package: colcon build --packages-select ep_core_teleop"
    exit 1
fi

# Check executable
echo ""
echo "Checking executable..."
if ros2 pkg executables ep_core_teleop | grep -q "teleop_gui"; then
    echo -e "${GREEN}✓ Executable teleop_gui found${NC}"
else
    echo -e "${RED}✗ Executable teleop_gui not found${NC}"
    exit 1
fi

# Check launch files
echo ""
echo "Checking launch files..."
LAUNCH_DIR=$(ros2 pkg prefix ep_core_teleop)/share/ep_core_teleop/launch
if [ -d "$LAUNCH_DIR" ]; then
    echo -e "${GREEN}✓ Launch directory found${NC}"
    if [ -f "$LAUNCH_DIR/teleop_gui.launch.py" ]; then
        echo -e "${GREEN}  ✓ teleop_gui.launch.py${NC}"
    else
        echo -e "${RED}  ✗ teleop_gui.launch.py not found${NC}"
    fi
    if [ -f "$LAUNCH_DIR/full_teleop.launch.py" ]; then
        echo -e "${GREEN}  ✓ full_teleop.launch.py${NC}"
    else
        echo -e "${RED}  ✗ full_teleop.launch.py not found${NC}"
    fi
else
    echo -e "${RED}✗ Launch directory not found${NC}"
fi

# Check Python dependencies
echo ""
echo "Checking Python dependencies..."

# Check PyQt5
if python3 -c "import PyQt5" 2>/dev/null; then
    echo -e "${GREEN}✓ PyQt5 installed${NC}"
else
    echo -e "${RED}✗ PyQt5 not installed${NC}"
    echo "  Install with: sudo apt-get install python3-pyqt5"
fi

# Check OpenCV
if python3 -c "import cv2" 2>/dev/null; then
    echo -e "${GREEN}✓ OpenCV installed${NC}"
else
    echo -e "${RED}✗ OpenCV not installed${NC}"
    echo "  Install with: sudo apt-get install python3-opencv"
fi

# Check cv_bridge
if python3 -c "from cv_bridge import CvBridge" 2>/dev/null; then
    echo -e "${GREEN}✓ cv_bridge installed${NC}"
else
    echo -e "${YELLOW}⚠ cv_bridge not found (may need ROS2 workspace sourced)${NC}"
fi

# Check robomaster_ros package
echo ""
echo "Checking robomaster_ros package..."
if ros2 pkg list | grep -q "robomaster_ros"; then
    echo -e "${GREEN}✓ robomaster_ros package found${NC}"
else
    echo -e "${YELLOW}⚠ robomaster_ros package not found${NC}"
    echo "  This package is required for robot control"
fi

# Check robomaster_msgs package
if ros2 pkg list | grep -q "robomaster_msgs"; then
    echo -e "${GREEN}✓ robomaster_msgs package found${NC}"
else
    echo -e "${YELLOW}⚠ robomaster_msgs package not found${NC}"
    echo "  This package is required for robot control"
fi

# Summary
echo ""
echo "=========================================="
echo "Verification Summary"
echo "=========================================="
echo ""
echo "To test the GUI (without robot):"
echo "  ros2 run ep_core_teleop teleop_gui"
echo ""
echo "To launch with robot:"
echo "  ros2 launch ep_core_teleop full_teleop.launch.py"
echo ""
echo "For more information, see:"
echo "  - README.md"
echo "  - QUICKSTART.md"
echo "  - ARCHITECTURE.md"
echo ""
