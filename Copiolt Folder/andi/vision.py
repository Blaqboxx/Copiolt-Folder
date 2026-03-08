# Vision (eyes) for Andi
import platform
import cv2

_BACKEND = cv2.CAP_DSHOW if platform.system() == "Windows" else 0

class Vision:
    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.cap = cv2.VideoCapture(self.camera_index + _BACKEND)
    def see(self):
        ret, frame = self.cap.read()
        if ret:
            cv2.imshow('Andi Vision', frame)
            cv2.waitKey(1)
        return frame
    def release(self):
        self.cap.release()
        cv2.destroyAllWindows()
