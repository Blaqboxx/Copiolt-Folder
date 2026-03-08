import threading
import cv2
import sounddevice as sd
import queue
import numpy as np
import speech_recognition as sr
import pyautogui
import time

# Initialize SpeechRecognition recognizer
recognizer = sr.Recognizer()

# Audio queue for streaming
audio_queue = queue.Queue()

def camera_thread():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("ANDI: Unable to access the camera.")
        return
    print("ANDI: Camera feed running. Press 'q' in the window to quit.")
    while True:
        ret, frame = cap.read()
        if not ret:
            print("ANDI: Failed to grab frame.")
            break
        cv2.imshow('ANDI Eyes', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    cap.release()
    cv2.destroyAllWindows()

def audio_callback(indata, frames, time_info, status):
    if status:
        print(status)
    audio_queue.put(indata.copy())

def voice_thread():
    while True:
        print("ANDI: Speak now... (waiting for your voice)")
        # Use SpeechRecognition to capture and transcribe audio
        with sr.Microphone() as source:
            print("ANDI: Listening... (microphone opened)")
            try:
                audio = recognizer.listen(source, timeout=15, phrase_time_limit=10)
                print("ANDI: Audio captured, processing...")
                text = recognizer.recognize_google(audio)
                print(f"ANDI (Voice): {text}")
                if text:
                    pyautogui.typewrite(text)
                    pyautogui.press('enter')
            except sr.WaitTimeoutError:
                print("ANDI: Listening timed out. No speech detected.")
            except sr.UnknownValueError:
                print("ANDI: Could not understand audio.")
            except sr.RequestError as e:
                print(f"ANDI: Could not request results; {e}")
        time.sleep(2)

if __name__ == "__main__":
    print("ANDI System: Starting up...")
    cam_thread = threading.Thread(target=camera_thread, daemon=True)
    voice_thread_obj = threading.Thread(target=voice_thread, daemon=True)
    cam_thread.start()
    voice_thread_obj.start()
    cam_thread.join()
    voice_thread_obj.join()
    print("ANDI System: Shutdown complete.")
    cam_thread.join()
    voice_thread_obj.join()
