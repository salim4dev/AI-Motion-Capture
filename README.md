# AI Motion Capture: Video to 3D Animation with Blender

A computer vision project that extracts human body motion from a regular video using MediaPipe and transfers it to a 3D character in Blender.

The goal is to build a simple motion capture pipeline that works with a normal video, without a physical motion capture suit.

![Demo: original video, MediaPipe detection, Blender character](videos/demo/comparison.gif)

*Left to right: original video, MediaPipe pose detection, animated character in Blender.*

## Overview

1. Load a video containing a person.
2. Detect human body landmarks with MediaPipe Pose.
3. Extract the 3D world landmarks for each detected frame.
4. Export the motion data to a JSON file.
5. Retarget the motion onto a rigged humanoid character in Blender.

This is an experimental pipeline exploring accessible, AI-based motion capture.

## Features

- Human pose detection from video
- 33 body landmarks detected by MediaPipe Pose
- 3D world landmark extraction
- Frame-by-frame motion data export (JSON, with timestamps)
- Pose visualization drawn on the input video
- Blender retargeting onto a rigged humanoid character (tested with Mixamo's X Bot)
- Temporal smoothing to reduce jitter
- Robust to frames where no pose was detected (timing is based on timestamps)

## Pipeline

```
Input Video
    |
    v
MediaPipe Pose Detection
    |
    v
3D World Landmarks
    |
    v
Motion Data (JSON)
    |
    v
Blender retargeting (bone rotations)
    |
    v
Animated 3D Character
```

## Project Structure

```
Motion_Capture/
|
|-- characters/
|   |-- X_bot.fbx
|   |-- Y_bot.fbx
|
|-- requirements.txt
|-- README.md
|
|-- scripts/
|   |-- detect_pose.py
|   |-- blender_retarget.py
|
|-- models/
|   |-- pose_landmarker_full.task
|
|-- videos/
|   |-- input/
|
|-- outputs/
```


## Requirements

- Windows 10 or Windows 11
- Python 3.13
- Blender 5.3.0 (Python API `bpy`, used from the Scripting tab)
- OpenCV
- MediaPipe
- NumPy
- A rigged humanoid character in T-pose or A-pose (tested with Mixamo's X Bot, and Mixamo's Y Bot )

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/salim4dev/AI-Motion-Capture.git
cd AI-Motion-Capture
```


### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it in PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the environment again.

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

## MediaPipe Model

The project uses the MediaPipe Pose Landmarker model.

Place the model file at:

```
models/pose_landmarker_full.task
```

The model can be obtained from the official [MediaPipe Pose Landmarker](https://developers.google.com/mediapipe/solutions/vision/pose_landmarker) documentation.

Make sure the model path used in the detection script matches its location in the project.

## Usage

### 1. Add an input video

Place a video containing a visible person in:

```
videos/input/
```
and change VIDEO_PATH at the top of scripts/detect_pose.py

For best results, the video should show the person's full body clearly, with minimal occlusion.

### 2. Run pose detection

From the project root, execute:

```bash
python scripts/detect_pose.py
```

The script processes the video with MediaPipe and generates the motion data.

### 3. Generated outputs

| File | Description |
|---|---|
| `outputs/motion_data.json` | Extracted 3D pose landmarks for each detected frame |
| `outputs/video_pose.mp4` | Input video with pose landmarks and connections drawn on it |

The JSON file contains the frame number, the timestamp in milliseconds, and the landmarks of each detected pose. Each pose has 33 landmarks with `x`, `y` and `z` coordinates:

```json
[
  {
    "frame": 530,
    "timestamp_ms": 17666,
    "landmarks": [
      { "id": 0, "x": 0.010, "y": -0.597, "z": -0.325 }
    ]
  }
]
```
Generated video:
![Mediapipe Marks](videos/demo/mediapipe.gif)

### 4. Animate a character in Blender

The motion is applied to a rigged humanoid character through **retargeting by bone directions**.

Copying landmark positions directly onto a character does not work: every character has its own proportions, rest pose and bone axes. Instead, the script computes a direction vector for each body segment (for example shoulder to elbow, hip to knee) and rotates each bone of the character so that it points in that direction. Only the direction matters, not the length, so the character's proportions are preserved and its bones never stretch.

**Steps**

1. In Blender, create a new file, delete the default cube, camera and light, then import the character (for example Mixamo's Y Bot as FBX, T-pose, with skeleton).
![Y Bot in T pose](videos/demo/ybot_tpose.png)
2. Open the **Scripting** tab and load `scripts/blender_retarget.py`.
3. Set the parameters at the top of the script (see below).
4. Run the script. It places rotation keyframes on the character's armature.
5. Press `Space` to play the animation.
![Y Bot Animated](videos/demo/animated.gif)

**Script parameters**

| Parameter | Description |
|---|---|
| `JSON_PATH` | Path to `outputs/motion_data.json` |
| `ARM_NAME` | Name of the armature (`None` uses the first armature found) |
| `FPS` | Frame rate of the Blender scene and render (30) |
| `MAX_FRAMES` | Number of entries to process (`None` = all, use e.g. `150` to test quickly) |
| `SMOOTH` | Smoothing window (0 = none, 1 to 2 recommended for fast movements) |
| `FLIP` | Set to `True` if the character appears facing away from the camera |
| `BONES` | Mapping between the script's bone names and the character's bones |

**What the script does**

- Converts MediaPipe coordinates to Blender coordinates without mirroring the body.
- Builds one direction per segment: spine, neck, head, arms, forearms, hands, thighs, shins, feet.
- Aims each bone along its direction, from parent to child.
- Applies hip and torso twist, so the body can rotate around its vertical axis.
- Smooths the landmarks over time to reduce jitter.
- Keeps quaternions continuous to avoid sudden 360 degree flips.
- Places keyframes using the JSON timestamps, so frames where no pose was detected do not shift the animation.

**Using another character**

Only the right-hand values of the `BONES` dictionary need to change to match the new character's bone names. Bones that do not exist on the character (fingers, toes, `Spine1`...) are ignored. For Rigify characters, target the deformation bones (`DEF-...`). The character must be in its rest pose (T-pose or A-pose) before running the script.

**Rendering**

Set the output frame rate to 30, the frame start to 1 and the frame end to the last frame computed by the script, then render the animation (`Ctrl+F12`). Render with Workbench or EEVEE for quick results.

## Technical Notes

MediaPipe provides two types of landmark coordinates:

- **Normalized image landmarks**: coordinates relative to the input image.
- **World landmarks**: estimated 3D coordinates expressed in meters, centered around the hips.

The project uses the world landmarks as the basis for its 3D motion data.

These coordinates represent an estimated 3D pose, not a fully accurate physical reconstruction of the person or their environment.

The quality of the motion depends on video quality, camera angle, lighting, body visibility and the pose estimation model.

## Current Limitations

- Motion estimation is based on a single video camera.
- Occluded body parts may be estimated inaccurately.
- The extracted 3D motion is an approximation.
- No global translation: world landmarks are centered on the hips, so the character stays in place.
- Foot contact and body-ground interaction are not corrected (feet can slide or float).
- Forearms and hands cannot twist along their axis, because only directions are known.
- Head and hand orientation is approximate (the head follows the neck, the hand follows the index finger).
- Character retargeting requires a humanoid skeleton and a bone mapping.
- The current system is a prototype and is still under development.

## Future Improvements

- Recover global translation from MediaPipe image landmarks
- Foot contact and ground interaction with IK
- Forearm twist and finer hand and head orientation
- Stronger filtering of motion jitter (for example a One Euro filter)
- Support for more character rigs
- A more automated Blender workflow
- Export the animation to FBX or glTF

## Project Status

This project is an ongoing experiment in AI-assisted motion capture and 3D animation.

The current implementation extracts human pose motion from video, exports 3D landmarks, and retargets them onto a rigged humanoid character in Blender.

## Technologies

[MediaPipe Pose](https://developers.google.com/mediapipe/solutions/vision/pose_landmarker) · [Blender](https://www.blender.org/) (API Python `bpy`) · [FFmpeg](https://ffmpeg.org/) · [Mixamo](https://www.mixamo.com/) ( X Bot, Y Bot 3D characters)

## Author
[salim4dev](https://github.com/salim4dev)

Created as a personal project exploring computer vision, 3D animation and AI-based motion capture.
