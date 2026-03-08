# User interface for Andi
import platform
import tkinter as tk
from PIL import Image, ImageTk
import cv2

_BACKEND = cv2.CAP_DSHOW if platform.system() == "Windows" else 0


class AndiGUI:
    def __init__(self, camera_index=0):
        self.root = tk.Tk()
        self.root.title('Andi GUI')

        self.label = tk.Label(self.root, text='Hello, Andi!')
        self.label.pack()

        self.video_label = tk.Label(self.root)
        self.video_label.pack()

        self.cap = cv2.VideoCapture(camera_index + _BACKEND)
        self.frame_delay_ms = 30

        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.update_video()

    def update_video(self):
        if self.cap is not None and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret and frame is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = Image.fromarray(rgb)
                photo = ImageTk.PhotoImage(image=image)
                self.video_label.configure(image=photo)
                self.video_label.image = photo

        self.root.after(self.frame_delay_ms, self.update_video)

    def run(self):
        self.root.mainloop()

    def close(self):
        if self.cap is not None and self.cap.isOpened():
            self.cap.release()
        self.root.destroy()
