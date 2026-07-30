import pyautogui
import time

INTERVAL = 20  # seconds

print("Keeping system active...")
print("Press Ctrl+C to stop.")

try:
    while True:
        pyautogui.keyDown("shift")
        time.sleep(0.05)
        pyautogui.keyUp("shift")

        print("Shift pressed")
        time.sleep(INTERVAL)

except KeyboardInterrupt:
    print("\nStopped.")