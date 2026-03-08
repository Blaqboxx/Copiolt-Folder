import sounddevice as sd
import queue
import numpy as np
import whisper
import pyautogui
import time

# Load Whisper model (ensure you have it installed)
model = whisper.load_model('base')

# Audio queue for streaming
audio_queue = queue.Queue()

# Callback for audio stream

def audio_callback(indata, frames, time_info, status):
    if status:
        print(status)
    audio_queue.put(indata.copy())

# Function to record and transcribe

def record_and_transcribe(duration=5):
    print("Speak now...")
    audio_data = []
    with sd.InputStream(samplerate=16000, channels=1, dtype='int16', callback=audio_callback):
        for _ in range(int(duration * 16000 / 1024)):
            audio_data.append(audio_queue.get())
    audio_np = np.concatenate(audio_data)
    result = model.transcribe(audio_np, fp16=False)
    text = result['text'].strip()
    print(f"Transcribed: {text}")
    return text

# Function to send text to VS Code chat (simulate Enter key)
def send_to_vscode_chat(text):
    pyautogui.typewrite(text)
    pyautogui.press('enter')

if __name__ == "__main__":
    while True:
        transcript = record_and_transcribe(duration=5)
        if transcript:
            print("Sending to VS Code chat...")
            send_to_vscode_chat(transcript)
        time.sleep(2)
