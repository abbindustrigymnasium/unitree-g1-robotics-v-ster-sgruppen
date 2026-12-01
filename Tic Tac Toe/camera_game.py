
from camera.camera import TicTacToeCamera
from game.api import get_robot_move


# ============================================================
# Configuration
# ============================================================

DIFFICULTY = "hard"


# ============================================================
# Game Controller
# ============================================================

class CameraGame:

    def __init__(self):

        self.robot_waiting = False
        self.expected_board = None

        # Remember the robot's intended move
        self.robot_move_description = None

    # ========================================================
    # Print board
    # ========================================================

    def print_board(self, board):

        for row in board:
            print(row)

    # ========================================================
    # Print robot's intended move
    # ========================================================

    def print_robot_move(self):

        print("\n================================")
        print("ROBOT'S INTENDED MOVE")
        print("================================")

        print(self.robot_move_description)

        print("--------------------------------")
        print("Waiting for camera confirmation...")
        print("The robot will NOT choose another move.")
        print("================================\n")

    # ========================================================
    # Handle board updates
    # ========================================================

    def handle_board_update(self, board):

        print("\n================================")
        print("CAMERA DETECTED BOARD")
        print("================================")

        self.print_board(board)

        # ----------------------------------------------------
        # Ignore uncertain detections
        # ----------------------------------------------------

        if any(
            cell == "UNKNOWN"
            for row in board
            for cell in row
        ):

            print("\nCamera detection is uncertain.")
            print("Ignoring this board.")

            if self.robot_waiting:
                self.print_robot_move()

            return

        # ----------------------------------------------------
        # Robot is waiting for its move to be detected
        # ----------------------------------------------------

        if self.robot_waiting:

            if board == self.expected_board:

                print("\n================================")
                print("ROBOT MOVE CONFIRMED!")
                print("================================")

                print(self.robot_move_description)

                # Clear the waiting state
                self.robot_waiting = False
                self.expected_board = None
                self.robot_move_description = None

                print("\nWaiting for the human player...\n")

                return

            else:

                print("\nThe detected board doesn't match")
                print("the robot's expected board.")

                self.print_robot_move()

                return

        # ----------------------------------------------------
        # Ask AI for a move
        # ----------------------------------------------------

        try:

            move = get_robot_move(
                board,
                difficulty=DIFFICULTY
            )

        except ValueError as error:

            if str(error) == "It is not the robot's turn":

                print("\nWaiting for the human player.")

            else:

                print("\nBoard validation error:", error)

            return

        # ----------------------------------------------------
        # No move available
        # ----------------------------------------------------

        if move is None:

            print("\nGame finished or no legal move.")

            return

        source, destination = move

        # ----------------------------------------------------
        # Calculate expected board
        # ----------------------------------------------------

        expected_board = [
            row.copy() for row in board
        ]

        if source is not None:

            sr, sc = source

            expected_board[sr][sc] = ""

        dr, dc = destination

        expected_board[dr][dc] = "O"

        self.expected_board = expected_board

        # ----------------------------------------------------
        # Save intended move
        # ----------------------------------------------------

        if source is None:

            self.robot_move_description = (
                f"PLACE O at row {dr + 1}, "
                f"column {dc + 1}"
            )

        else:

            sr, sc = source

            self.robot_move_description = (
                f"MOVE O from row {sr + 1}, "
                f"column {sc + 1} "
                f"TO row {dr + 1}, "
                f"column {dc + 1}"
            )

        # ----------------------------------------------------
        # Enter waiting state
        # ----------------------------------------------------

        self.robot_waiting = True

        # ----------------------------------------------------
        # Print intended move
        # ----------------------------------------------------

        self.print_robot_move()


# ============================================================
# Main
# ============================================================

def main():

    print("================================")
    print("TIC TAC TOE - CAMERA + AI")
    print("================================")

    print("Difficulty:", DIFFICULTY)
    print("You are X (red).")
    print("Robot is O (blue).")

    game = CameraGame()

    camera = None

    try:

        camera = TicTacToeCamera()

        camera.run(
            on_board_update=game.handle_board_update
        )

    except KeyboardInterrupt:

        print("\nStopping camera game...")

    finally:

        if camera is not None:

            camera.close()


# ============================================================
# Run
# ============================================================

if __name__ == "__main__":

    main()
