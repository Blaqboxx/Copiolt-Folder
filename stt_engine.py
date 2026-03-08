import vosk
import whisper
import queue
import threading
import sounddevice as sd
import numpy as np
import json

# Vosk setup
vosk_model = vosk.Model('models/vosk')
recognizer = vosk.KaldiRecognizer(vosk_model, 16000)

# Whisper setup
whisper_model = whisper.load_model('base')

# Audio queue for batch processing
audio_queue = queue.Queue()

# Real-time ASR (Vosk)
def realtime_asr_callback(indata, frames, time, status):
    if status:
        print(status)
    if recognizer.AcceptWaveform(indata.tobytes()):
        result = recognizer.Result()
        print("Vosk (Realtime):", result)
        # Immediate UI response (simulate)
        # Here you would update UI with partial result
    else:
        partial = recognizer.PartialResult()
        print("Vosk (Partial):", partial)
    audio_queue.put(indata.copy())

# Batch to Whisper (high-quality transcription)
def whisper_batch_worker():
    while True:
        audio_data = []
        # Collect 5 seconds of audio
        for _ in range(int(5 * 16000 / 1024)):
            audio_data.append(audio_queue.get())
        audio_np = np.concatenate(audio_data)
        result = whisper_model.transcribe(audio_np, fp16=False)
        print("Whisper (Batch):", json.dumps(result, indent=2))
        # Here you would update UI with final transcription

# Start Whisper batch thread
threading.Thread(target=whisper_batch_worker, daemon=True).start()

# Start audio stream
with sd.InputStream(samplerate=16000, channels=1, dtype='int16', callback=realtime_asr_callback):
    print("Listening... Press Ctrl+C to stop.")
    while True:
        sd.sleep(1000)
