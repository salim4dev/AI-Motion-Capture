import cv2
import mediapipe as mp
import os
import json

# ==========================================
# AI MOTION CAPTURE
# SKELETON DETECTION WITH MEDIAPIPE
# ==========================================

# Paths
VIDEO_PATH = "videos/input/input_video.mp4"
MODEL_PATH = "models/pose_landmarker_full.task"
OUTPUT_PATH = "outputs/video_pose.mp4"
JSON_PATH = "outputs/motion_data.json"

# Create the output folder if needed
os.makedirs("outputs", exist_ok=True)

# Check input files
if not os.path.exists(VIDEO_PATH):
    raise FileNotFoundError(f"Video not found: {VIDEO_PATH}")

if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

# Initialize MediaPipe
BaseOptions = mp.tasks.BaseOptions
PoseLandmarker = mp.tasks.vision.PoseLandmarker
PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode

options = PoseLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=MODEL_PATH),
    running_mode=RunningMode.VIDEO,
    num_poses=1,
    min_pose_detection_confidence=0.5,
    min_pose_presence_confidence=0.5,
    min_tracking_confidence=0.5
)

# Skeleton connections
CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 7),
    (0, 4), (4, 5), (5, 6), (6, 8),
    (9, 10),
    (11, 12),
    (11, 13), (13, 15), (15, 17), (15, 19), (15, 21),
    (17, 19),
    (12, 14), (14, 16), (16, 18), (16, 20), (16, 22),
    (18, 20),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (27, 29), (29, 31),
    (27, 31),
    (24, 26), (26, 28), (28, 30), (30, 32),
    (28, 32)
]


def draw_pose(frame, landmarks):
    height, width = frame.shape[:2]

    # Draw the joints
    points = []
    for landmark in landmarks:
        x = int(landmark.x * width)
        y = int(landmark.y * height)
        points.append((x, y))
        cv2.circle(frame, (x, y), 5, (0, 255, 0), -1)

    # Draw the connections
    for start, end in CONNECTIONS:
        if start < len(points) and end < len(points):
            cv2.line(frame, points[start], points[end], (255, 0, 0), 2)


# ==========================================
# OPEN THE VIDEO
# ==========================================

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError("Unable to open the video.")

fps = cap.get(cv2.CAP_PROP_FPS)
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

if fps <= 0:
    cap.release()
    raise RuntimeError("Invalid video FPS.")

# Create the output video file
fourcc = cv2.VideoWriter_fourcc(*"mp4v")
writer = cv2.VideoWriter(OUTPUT_PATH, fourcc, fps, (width, height))

if not writer.isOpened():
    cap.release()
    raise RuntimeError("Unable to create the output video.")

print("===================================")
print("       AI MOTION CAPTURE")
print("       MEDIAPIPE DETECTION")
print("===================================")
print(f"Resolution: {width} x {height}")
print(f"FPS: {fps}")
print(f"Frames: {total_frames}")

frame_index = 0

# List that will hold the 3D data
motion_data = []

# ==========================================
# VIDEO PROCESSING
# ==========================================

with PoseLandmarker.create_from_options(options) as landmarker:

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # OpenCV BGR -> RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Create a MediaPipe image
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        # Timestamp in milliseconds
        timestamp_ms = int(frame_index * 1000 / fps)

        # Body detection
        result = landmarker.detect_for_video(mp_image, timestamp_ms)

        # ==================================
        # 3D COORDINATES EXTRACTION
        # ==================================

        if result.pose_world_landmarks:
            landmarks_3d = result.pose_world_landmarks[0]

            frame_data = {
                "frame": frame_index,
                "timestamp_ms": timestamp_ms,
                "landmarks": []
            }

            for i, point in enumerate(landmarks_3d):
                frame_data["landmarks"].append({
                    "id": i,
                    "x": point.x,
                    "y": point.y,
                    "z": point.z
                })

            motion_data.append(frame_data)

        # ==================================
        # 2D SKELETON DRAWING
        # ==================================

        if result.pose_landmarks:
            landmarks = result.pose_landmarks[0]
            draw_pose(frame, landmarks)

        # Display the frame number
        cv2.putText(
            frame,
            f"Frame: {frame_index}/{total_frames}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 255),
            2
        )

        # Save the frame
        writer.write(frame)

        # Show the video
        cv2.imshow("AI Motion Capture - MediaPipe", frame)

        frame_index += 1

        # Press Q to quit
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

# ==========================================
# CLEANUP
# ==========================================

cap.release()
writer.release()
cv2.destroyAllWindows()

# ==========================================
# EXPORT 3D DATA TO JSON
# ==========================================

with open(JSON_PATH, "w", encoding="utf-8") as file:
    json.dump(motion_data, file, indent=4)

print("\nDetection finished!")
print(f"Frames processed: {frame_index}")
print(f"Frames with 3D pose detected: {len(motion_data)}")
print(f"Video saved: {OUTPUT_PATH}")
print(f"3D data saved: {JSON_PATH}")