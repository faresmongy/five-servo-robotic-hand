import cv2
import mediapipe as mp
import serial
import time
import math

# ============================
# توصيل الأردوينو
# ============================
arduino = serial.Serial('COM9', 115200)
time.sleep(2)

# ============================
# MediaPipe Hand Tracking
# ============================
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7)
mp_draw = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)


# ============================
# دالة لحساب زاوية صباع
# ============================
def calc_angle(tip, base, scale=2.5):
    dx = tip[0] - base[0]
    dy = tip[1] - base[1]
    dist = math.sqrt(dx * dx + dy * dy)
    angle = int(180 - dist * scale)  # Flip الحركة
    if angle < 0:
        angle = 0
    if angle > 180:
        angle = 180
    return angle


# ============================
# رقم كل landmark
# ============================
THUMB_TIP = 4
INDEX_TIP = 8
MIDDLE_TIP = 12
RING_TIP = 16
PINKY_TIP = 20

THUMB_BASE = 2
INDEX_BASE = 5
MIDDLE_BASE = 9
RING_BASE = 13
PINKY_BASE = 17

# ============================
# smoothing لتسريع التتبع وحركة سلسة
# ============================
prev_angles = [90, 90, 90, 90, 90]  # قيمة ابتدائية لكل صباع


def smooth(a, b, factor=0.4):
    return int(a * (1 - factor) + b * factor)


# ============================
# الحلقة الرئيسية
# ============================
while True:
    ret, img = cap.read()
    imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    results = hands.process(imgRGB)

    if results.multi_hand_landmarks:
        hand = results.multi_hand_landmarks[0]
        h, w, c = img.shape
        lm = [(int(lmks.x * w), int(lmks.y * h)) for lmks in hand.landmark]

        # ============================
        # حساب زوايا الأصابع
        # ============================
        thumb_angle = calc_angle(lm[THUMB_TIP], lm[THUMB_BASE], scale=3.5)  # تكبير حركة الإبهام
        index_angle = calc_angle(lm[INDEX_TIP], lm[INDEX_BASE])
        middle_angle = calc_angle(lm[MIDDLE_TIP], lm[MIDDLE_BASE])
        ring_angle = calc_angle(lm[RING_TIP], lm[RING_BASE])
        pinky_angle = calc_angle(lm[PINKY_TIP], lm[PINKY_BASE])

        # smoothing لتجنب الاهتزاز
        angles = [
            smooth(prev_angles[0], thumb_angle),
            smooth(prev_angles[1], index_angle),
            smooth(prev_angles[2], middle_angle),
            smooth(prev_angles[3], ring_angle),
            smooth(prev_angles[4], pinky_angle)
        ]
        prev_angles = angles.copy()

        # إرسال الزوايا للأردوينو
        data = f"{angles[0]},{angles[1]},{angles[2]},{angles[3]},{angles[4]}\n"
        arduino.write(data.encode())

        # رسم اليد
        mp_draw.draw_landmarks(img, hand, mp_hands.HAND_CONNECTIONS)

    cv2.imshow("Hand Control", img)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
arduino.close()
cv2.destroyAllWindows()
