import webrtcvad
import sounddevice as sd
import numpy as np
import queue

# VAD setup
vad = webrtcvad.Vad(2)  # Aggressiveness: 0-3

# Streaming audio queue
audio_queue = queue.Queue()

# VAD streaming callback
def vad_stream_callback(indata, frames, time, status):
    if status:
        print(status)
    # Convert to bytes for VAD
    audio_bytes = indata.tobytes()
    # VAD expects 16-bit mono PCM, 20ms frames
    frame_length = int(0.02 * 16000)  # 20ms at 16kHz
    for i in range(0, len(audio_bytes), frame_length * 2):
        frame = audio_bytes[i:i + frame_length * 2]
        if len(frame) < frame_length * 2:
            continue
        is_speech = vad.is_speech(frame, 16000)
        print(f"VAD: {'Speech' if is_speech else 'Silence'}")
        if is_speech:
            audio_queue.put(np.frombuffer(frame, dtype=np.int16))

# Start streaming with VAD
with sd.InputStream(samplerate=16000, channels=1, dtype='int16', callback=vad_stream_callback):
    print("Streaming with VAD... Press Ctrl+C to stop.")
    while True:
        sd.sleep(1000)
