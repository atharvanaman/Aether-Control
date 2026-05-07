import cv2
import mediapipe as mp
import pyautogui
import time
import math
import numpy as np

# ---------------- HAND SETUP ---------------- #
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.7)
mp_draw = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)

# ---------------- STATE ---------------- #
volume_level = 50
display_volume = 50
detected_action = "NONE"

current_gesture = None
gesture_start_time = 0
last_action_time = 0

cooldown_time = 1.8
gesture_hold_time = 1.3

# ---------------- VOLUME ---------------- #
volume_history = []
MAX_HISTORY = 4

# ---------------- HUD ---------------- #
def draw_glow_rect(img, x1, y1, x2, y2, color, thickness=2):
    overlay = img.copy()

    for i in range(10, 0, -2):
        cv2.rectangle(overlay, (x1-i, y1-i), (x2+i, y2+i), color, -1)

    cv2.addWeighted(overlay, 0.25, img, 0.75, 0, img)
    cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)

def draw_hud(img):
    global volume_level, display_volume, detected_action

    draw_glow_rect(img, 20, 20, 450, 200, (0, 255, 255))

    overlay = img.copy()
    cv2.rectangle(overlay, (20, 20), (450, 200), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.55, img, 0.45, 0, img)

    # ✅ FIX 1: correct name
    cv2.putText(img, "AETHER CONTROL", (40, 55),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                (0, 255, 255), 2)

    cv2.putText(img, f"DETECTED: {detected_action}", (40, 100),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                (255, 255, 255), 2)

    cv2.putText(img, "VOLUME", (40, 145),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                (200, 200, 200), 1)

    display_volume += (volume_level - display_volume) * 0.2

    bar_x = 130
    bar_y = 135
    bar_w = 260
    bar_h = 10

    cv2.rectangle(img, (bar_x, bar_y),
                  (bar_x + bar_w, bar_y + bar_h),
                  (50, 50, 50), -1)

    fill_w = int((display_volume / 100) * bar_w)

    cv2.rectangle(img, (bar_x, bar_y),
                  (bar_x + fill_w, bar_y + bar_h),
                  (0, 255, 255), -1)

# ---------------- HAND ---------------- #
def get_hand_label(handedness):
    return handedness.classification[0].label

def get_fingers(handLms):
    fingers = []
    tips = [4, 8, 12, 16, 20]

    if handLms.landmark[4].x > handLms.landmark[3].x:
        fingers.append(1)
    else:
        fingers.append(0)

    for i in range(1, 5):
        if handLms.landmark[tips[i]].y < handLms.landmark[tips[i] - 2].y:
            fingers.append(1)
        else:
            fingers.append(0)

    return fingers

# ---------------- LEFT HAND ---------------- #
def detect_left_hand(fingers):

    # NEXT
    if fingers == [0,1,1,0,0]:
        return "NEXT"

    # PREV
    if fingers == [1,1,0,0,0]:
        return "PREV"

    # ✊ FIX 2: CLOSE (ALT+F4 RESTORED)
    if fingers == [0,0,0,0,0]:
        return "CLOSE"

    return None

# ---------------- RIGHT HAND ---------------- #
def detect_right_hand(fingers, handLms):

    if fingers == [0,0,0,0,1]:
        return "PLAY"

    if fingers == [0,1,1,0,0]:
        return "ALT_TAB"

    if fingers == [0,1,1,1,1]:
        return "WIN_TAB"

    if fingers == [1,1,0,0,1]:
        return "DESKTOP"

    # VOLUME
    x1, y1 = handLms.landmark[4].x, handLms.landmark[4].y
    x2, y2 = handLms.landmark[8].x, handLms.landmark[8].y

    distance = math.hypot(x2 - x1, y2 - y1)

    return ("VOLUME", distance)

# ---------------- VOLUME ---------------- #
def update_volume(value):
    global volume_level, volume_history

    volume_history.append(value)
    if len(volume_history) > MAX_HISTORY:
        volume_history.pop(0)

    smooth = sum(volume_history) / len(volume_history)

    target = int(np.interp(smooth, [0.02, 0.25], [0, 100]))
    target = max(0, min(100, target))

    if target > volume_level:
        pyautogui.press("volumeup")
        volume_level += 2

    elif target < volume_level:
        pyautogui.press("volumedown")
        volume_level -= 2

# ---------------- EXECUTION ---------------- #
def execute(action, value=None):
    global detected_action, current_gesture, gesture_start_time, last_action_time

    # VOLUME (instant)
    if action == "VOLUME":
        detected_action = "VOLUME CONTROL"
        update_volume(value)
        return

    now = time.time()

    if action == current_gesture:
        if now - gesture_start_time > gesture_hold_time:
            if now - last_action_time > cooldown_time:

                last_action_time = now

                if action == "NEXT":
                    detected_action = "NEXT TRACK ▶"
                    pyautogui.press("nexttrack")

                elif action == "PREV":
                    detected_action = "PREV TRACK ◀"
                    pyautogui.press("prevtrack")

                elif action == "PLAY":
                    detected_action = "PLAY / PAUSE ⏯"
                    pyautogui.press("playpause")

                elif action == "ALT_TAB":
                    detected_action = "ALT TAB"
                    pyautogui.hotkey("alt", "tab")

                elif action == "WIN_TAB":
                    detected_action = "WIN TAB"
                    pyautogui.hotkey("win", "tab")

                elif action == "DESKTOP":
                    detected_action = "DESKTOP"
                    pyautogui.hotkey("win", "d")

                # ✅ FIX 2: ALT+F4 RESTORED HERE
                elif action == "CLOSE":
                    detected_action = "CLOSE APP (ALT+F4)"
                    pyautogui.hotkey("alt", "f4")

    else:
        current_gesture = action
        gesture_start_time = now

# ---------------- MAIN LOOP ---------------- #
while True:
    success, img = cap.read()
    img = cv2.flip(img, 1)

    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb)

    detected = None

    if results.multi_hand_landmarks and results.multi_handedness:

        for idx, handLms in enumerate(results.multi_hand_landmarks):

            mp_draw.draw_landmarks(img, handLms, mp_hands.HAND_CONNECTIONS)

            hand_type = get_hand_label(results.multi_handedness[idx])
            fingers = get_fingers(handLms)

            if hand_type == "Left":
                detected = detect_left_hand(fingers)
            else:
                detected = detect_right_hand(fingers, handLms)

            if isinstance(detected, tuple):
                execute(detected[0], detected[1])
            else:
                execute(detected)

    if detected is None:
        detected_action = "NONE"

    draw_hud(img)

    cv2.imshow("AETHER CONTROL", img)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()