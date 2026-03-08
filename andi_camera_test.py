import cv2

# Try to open the default camera (index 0)
cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("ANDI: Unable to access the camera.")
else:
    print("ANDI: Camera access successful! Showing live feed. Press 'q' to quit.")
    while True:
        ret, frame = cap.read()
        if not ret:
            print("ANDI: Failed to grab frame.")
            break
        cv2.imshow('ANDI Camera Test', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    cap.release()
    cv2.destroyAllWindows()
