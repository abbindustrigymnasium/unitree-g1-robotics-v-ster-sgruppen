
import os
import time
import threading

from collections import deque, Counter

import cv2
from dotenv import load_dotenv
from pathlib import Path


# ============================================================
# Load environment variables
# ============================================================

for parent in Path(__file__).resolve().parents:
    env_file = parent / ".env"

    if env_file.exists():
        load_dotenv(env_file)
        break


from .board_detection import BoardDetector
from .perspective import BoardPerspective
from .piece_recognition import PieceRecognizer


# ============================================================
# Configuration
# ============================================================

UNITREE_G1_IP = os.getenv("UNITREE_G1_IP")

if not UNITREE_G1_IP:
    raise RuntimeError(
        "UNITREE_G1_IP is missing from your .env file"
    )


# Robot camera
CAMERA_SOURCE = os.getenv(
    "CAMERA_SOURCE",
    f"rtsp://{UNITREE_G1_IP}:8554/cam"
)


BOARD_SIZE = 600

# Number of frames used for voting
STABILITY_FRAMES = 10

# Number of matching detections required
STABILITY_THRESHOLD = 7

# ============================================================
# Board State Stabilizer
# ============================================================

class BoardStateStabilizer:

    def __init__(self, camera_source=CAMERA_SOURCE, show_window=True):

        print("\nInitializing Tic-Tac-Toe camera...")

        print(f"Camera source: {camera_source}")

        # --------------------------------------------------------
        # OPEN CAMERA
        # --------------------------------------------------------

        if isinstance(camera_source, str) and camera_source.isdigit():

            camera_source = int(camera_source)

        if isinstance(camera_source, int):

            # Laptop webcam
            self.cap = cv2.VideoCapture(
                camera_source,
                cv2.CAP_DSHOW
            )

        else:

            # Unitree robot camera
            self.cap = cv2.VideoCapture(
                camera_source,
                cv2.CAP_FFMPEG
            )

        # --------------------------------------------------------
        # CHECK CAMERA
        # --------------------------------------------------------

        if not self.cap.isOpened():

            raise RuntimeError(
                f"Could not open camera:\n{camera_source}"
            )

        self.cap.set(
            cv2.CAP_PROP_BUFFERSIZE,
            1
        )

        print("Camera successfully connected!")

    # --------------------------------------------------------
    # COMPUTER VISION COMPONENTS
    # --------------------------------------------------------

    self.detector = BoardDetector()

    self.perspective = BoardPerspective(BOARD_SIZE)

    self.pieces = PieceRecognizer(BOARD_SIZE)

    self.stabilizer = BoardStateStabilizer()

    # --------------------------------------------------------
    # SETTINGS
    # --------------------------------------------------------

    self.show_window = show_window

    self.latest_frame = None

    self.last_board_state = None

    self.capture_lock = threading.Lock()

    self.capture_stop = threading.Event()

    # --------------------------------------------------------
    # START CAMERA THREAD
    # --------------------------------------------------------

    self.capture_thread = threading.Thread(
        target=self._capture_latest_frame,
        daemon=True
    )

    self.capture_thread.start()

    print("Tic-tac-toe camera initialized!")

    def update(self, detected_board):

        # Store the newest detected board.
        self.history.append(detected_board)

        # Check each cell independently.
        for row in range(3):

            for col in range(3):

                observations = [
                    board[row][col]
                    for board in self.history
                    if board[row][col] != "UNKNOWN"
                ]

                # Not enough reliable observations yet.
                if len(observations) < self.required_votes:
                    continue

                # Count the results.
                counts = Counter(observations)

                most_common_value, votes = counts.most_common(1)[0]

                # Only update if enough frames agree.
                if votes >= self.required_votes:

                    self.stable_board[row][col] = most_common_value

        return [row.copy() for row in self.stable_board]


# ============================================================
# Tic Tac Toe Camera
# ============================================================

class TicTacToeCamera:

    def __init__(self, camera_source=DEFAULT_CAMERA_SOURCE, show_window=True):

        # Convert numeric camera sources from strings to integers.
        if isinstance(camera_source, str) and camera_source.isdigit():
            camera_source = int(camera_source)

        # Select camera backend.
        if isinstance(camera_source, int):

            self.cap = cv2.VideoCapture(
                camera_source,
                cv2.CAP_DSHOW
            )

        else:

            self.cap = cv2.VideoCapture(
                camera_source,
                cv2.CAP_FFMPEG
            )

        # Check camera.
        if not self.cap.isOpened():
            raise RuntimeError(
                f"Could not open camera: {camera_source}"
            )

        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        # Webcam resolution.
        if isinstance(camera_source, int):

            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        # Initialize computer vision components.
        self.detector = BoardDetector()

        self.perspective = BoardPerspective(BOARD_SIZE)

        self.pieces = PieceRecognizer(BOARD_SIZE)

        # NEW: Initialize board stabilizer.
        self.stabilizer = BoardStateStabilizer()

        self.show_window = show_window

        self.latest_frame = None

        self.last_board_state = None

        self.capture_lock = threading.Lock()

        self.capture_stop = threading.Event()

        # Start camera capture thread.
        self.capture_thread = threading.Thread(
            target=self._capture_latest_frame,
            daemon=True
        )

        self.capture_thread.start()

        print(f"Tic-tac-toe camera initialized: {camera_source}")

    # ========================================================
    # Camera capture thread
    # ========================================================

    def _capture_latest_frame(self):

        while not self.capture_stop.is_set():

            success, frame = self.cap.read()

            if not success or frame is None:

                time.sleep(0.01)

                continue

            with self.capture_lock:

                self.latest_frame = frame

    # ========================================================
    # Read latest frame
    # ========================================================

    def read_latest_frame(self):

        with self.capture_lock:

            if self.latest_frame is None:

                return False, None

            return True, self.latest_frame.copy()

    # ========================================================
    # Analyze camera frame
    # ========================================================

    def analyze_frame(self, frame):

        corners, marker_ids = self.detector.detect(frame)

        if corners is None:

            return {
                "board_detected": False,
                "marker_ids": marker_ids,
                "board_state": None,
                "warped_image": None,
                "corners": None
            }

        warped, _ = self.perspective.warp(frame, corners)

        board_state = self.pieces.recognize(warped)

        return {
            "board_detected": True,
            "marker_ids": marker_ids,
            "board_state": board_state,
            "warped_image": warped,
            "corners": corners
        }

    # ========================================================
    # Main camera loop
    # ========================================================

    def run(self, on_board_update=None):

        print("Camera running. Press Q in the preview window to quit.")

        print(
            f"Board stabilizer: {STABILITY_THRESHOLD} "
            f"matching frames out of {STABILITY_FRAMES}"
        )

        try:

            while True:

                success, frame = self.read_latest_frame()

                if not success:

                    time.sleep(0.01)

                    continue

                result = self.analyze_frame(frame)

                if result["board_detected"]:

                    display = frame.copy()

                    self.detector.draw_corners(
                        display,
                        result["corners"]
                    )

                    # Raw board from colour recognition.
                    raw_board = result["board_state"]

                    # NEW: Stabilize board using multiple frames.
                    stable_board = self.stabilizer.update(raw_board)

                    # Draw confirmed board state.
                    warped_display = result["warped_image"].copy()

                    self.pieces.draw_board_state(
                        warped_display,
                        stable_board
                    )

                    # Print only when confirmed board changes.
                    # Print and share only when the confirmed board changes.
                    if stable_board != self.last_board_state:

                        print("Confirmed board:", stable_board)

                        self.last_board_state = [
                            row.copy() for row in stable_board
                        ]

                        # Send the board to another part of the program.
                        if on_board_update is not None:

                            on_board_update([
                                row.copy() for row in stable_board
                            ])

                    if self.show_window:

                        cv2.imshow(
                            "G1 Camera - Board",
                            display
                        )

                        cv2.imshow(
                            "Top-down board",
                            warped_display
                        )

                else:

                    display = frame.copy()

                    cv2.putText(
                        display,
                        "Board not detected - show all 4 markers",
                        (15, 35),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 0, 255),
                        2
                    )

                    if self.show_window:

                        cv2.imshow(
                            "G1 Camera - Board",
                            display
                        )

                if self.show_window:

                    if cv2.waitKey(1) & 0xFF == ord("q"):

                        break

        finally:

            self.close()

    # ========================================================
    # Close camera
    # ========================================================

    def close(self):

        self.capture_stop.set()

        self.cap.release()

        if self.capture_thread.is_alive():

            self.capture_thread.join(timeout=1)

        cv2.destroyAllWindows()

        print("\nCamera closed.")


# ============================================================
# Start camera
# ============================================================

if __name__ == "__main__":

    camera = None

    try:

        camera = TicTacToeCamera()

        camera.run()

    except KeyboardInterrupt:

        pass

    finally:

        if camera is not None:

            camera.close()