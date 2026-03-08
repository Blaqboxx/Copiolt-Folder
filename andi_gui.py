import sounddevice as sd
import threading
import speech_recognition as sr
import time
import sys
import cv2
import numpy as np
from PyQt5.QtWidgets import QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QTextEdit, QHBoxLayout, QProgressBar, QSlider, QTabWidget, QFormLayout
from PyQt5.QtCore import QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap

class AndiInterface(QWidget):
    frame_ready = pyqtSignal(QImage)
    def __init__(self):
        super().__init__()
        self.frame_ready.connect(self.display_frame)
        self.setWindowTitle('ANDI Eyes & Ears')
        # Set dark theme
        dark_stylesheet = """
            QWidget { background-color: #232629; color: #f0f0f0; }
            QLabel { color: #f0f0f0; }
            QPushButton { background-color: #444; color: #f0f0f0; border: 1px solid #666; border-radius: 4px; padding: 6px; }
            QPushButton:checked { background-color: #222; }
            QTextEdit { background-color: #181a1b; color: #f0f0f0; border: 1px solid #444; }
            QProgressBar { background-color: #181a1b; color: #f0f0f0; border: 1px solid #444; border-radius: 4px; text-align: center; }
            QProgressBar::chunk { background-color: #388e3c; }
        """
        self.setStyleSheet(dark_stylesheet)
        self.setGeometry(100, 100, 900, 700)
        self.camera_label = QLabel(self)
        self.camera_label.setFixedSize(640, 480)
        self.mute_button = QPushButton('Mute', self)
        self.mute_button.setCheckable(True)
        self.mute_button.clicked.connect(self.toggle_mute)
        self.caption_label = QLabel('Caption: ', self)
        self.transcript_box = QTextEdit(self)
        self.transcript_box.setReadOnly(True)
        self.input_level = QProgressBar(self)
        self.input_level.setRange(0, 100)
        self.input_level.setValue(0)
        self.output_level = QProgressBar(self)
        self.output_level.setRange(0, 100)
        self.output_level.setValue(0)
        # Connection buttons
        self.server_btn = QPushButton('Connect Server', self)
        self.server_btn.clicked.connect(self.connect_server)
        self.db_btn = QPushButton('Connect Database', self)
        self.db_btn.clicked.connect(self.connect_database)
        self.hw_btn = QPushButton('Connect Hardware', self)
        self.hw_btn.clicked.connect(self.connect_hardware)
        # Refresh button
        self.refresh_btn = QPushButton('Refresh', self)
        self.refresh_btn.clicked.connect(self.refresh_interface)

        # Volume knobs (sliders)
        self.input_volume_slider = QSlider(Qt.Horizontal)
        self.input_volume_slider.setRange(0, 100)
        self.input_volume_slider.setValue(100)
        self.input_volume_slider.setToolTip('Input Volume')
        self.input_volume_slider.valueChanged.connect(self.set_input_volume)
        self.output_volume_slider = QSlider(Qt.Horizontal)
        self.output_volume_slider.setRange(0, 100)
        self.output_volume_slider.setValue(100)
        self.output_volume_slider.setToolTip('Output Volume')
        self.output_volume_slider.valueChanged.connect(self.set_output_volume)

        # Main tab widget
        self.tabs = QTabWidget()

        # Main tab layout
        main_tab = QWidget()
        main_vbox = QVBoxLayout()
        main_vbox.addWidget(self.camera_label)
        main_vbox.addWidget(self.mute_button)
        main_vbox.addWidget(self.caption_label)
        main_vbox.addWidget(self.transcript_box)
        main_vbox.addWidget(self.server_btn)
        main_vbox.addWidget(self.db_btn)
        main_vbox.addWidget(self.hw_btn)
        main_vbox.addWidget(self.refresh_btn)
        # Add volume sliders
        vol_hbox = QHBoxLayout()
        vol_hbox.addWidget(QLabel('Input Volume:'))
        vol_hbox.addWidget(self.input_volume_slider)
        vol_hbox.addWidget(QLabel('Output Volume:'))
        vol_hbox.addWidget(self.output_volume_slider)
        main_vbox.addLayout(vol_hbox)
        # Add progress bars
        hbox = QHBoxLayout()
        hbox.addWidget(QLabel('Input Level:'))
        hbox.addWidget(self.input_level)
        hbox.addWidget(QLabel('Output Level:'))
        hbox.addWidget(self.output_level)
        main_vbox.addLayout(hbox)
        main_tab.setLayout(main_vbox)
        self.tabs.addTab(main_tab, 'Main')

        # Options/settings tab
        options_tab = QWidget()
        options_layout = QFormLayout()
        # Example settings
        options_layout.addRow(QLabel('Settings will go here...'))
        options_tab.setLayout(options_layout)
        self.tabs.addTab(options_tab, 'Options')

        # Set main layout
        layout = QVBoxLayout()
        layout.addWidget(self.tabs)
        self.setLayout(layout)
    def set_input_volume(self, value):
        # Placeholder: Implement input volume adjustment logic
        print(f'Input volume set to {value}')

    def set_output_volume(self, value):
        # Placeholder: Implement output volume adjustment logic
        print(f'Output volume set to {value}')

        # Camera
        self.cap = cv2.VideoCapture(0)
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(30)
        self.muted = False
        # Start output level monitoring thread (real system output)
        self.output_level_thread = threading.Thread(target=self.monitor_output_level, daemon=True)
        self.output_level_thread.start()
        # Start audio level monitoring thread
        self.audio_level_thread = threading.Thread(target=self.monitor_audio_level, daemon=True)
        self.audio_level_thread.start()
        # Speech recognition setup
        self.recognizer = sr.Recognizer()
        self.transcript = []
        self.speech_thread = threading.Thread(target=self.listen_for_speech, daemon=True)
        self.speech_thread.start()

    def refresh_interface(self):
        # Restart camera feed
        if hasattr(self, 'cap'):
            self.cap.release()
        self.cap = cv2.VideoCapture(0)
        # Reset transcript box
        self.transcript = []
        self.transcript_box.clear()
        self.caption_label.setText('Caption: ')

    def connect_server(self):
        print('Server connection placeholder')

    def connect_database(self):
        print('Database connection placeholder')

    def connect_hardware(self):
        print('Hardware connection placeholder')
        # Camera
        self.cap = cv2.VideoCapture(0)
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(30)
        self.muted = False
        # Start output level monitoring thread (simulated)
        self.output_level_thread = threading.Thread(target=self.monitor_output_level, daemon=True)
        self.output_level_thread.start()
        # Start audio level monitoring thread
        self.audio_level_thread = threading.Thread(target=self.monitor_audio_level, daemon=True)
        self.audio_level_thread.start()
        # Speech recognition setup
        self.recognizer = sr.Recognizer()
        self.transcript = []
        self.speech_thread = threading.Thread(target=self.listen_for_speech, daemon=True)
        self.speech_thread.start()

    def monitor_output_level(self):
        from pycaw.pycaw import AudioUtilities
        import time
        while True:
            sessions = AudioUtilities.GetAllSessions()
            # Get the first session with audio (usually the system output)
            for session in sessions:
                if session.SimpleAudioVolume is not None:
                    try:
                        volume = session.SimpleAudioVolume.GetMasterVolume()
                        level = int(volume * 100)
                        self.output_level.setValue(level)
                        break
                    except Exception:
                        pass
            time.sleep(0.1)

    def monitor_audio_level(self):
        def audio_callback(indata, frames, time_info, status):
            if self.muted:
                level = 0
            else:
                # Calculate RMS (root mean square) for input level
                rms = np.sqrt(np.mean(np.square(indata)))
                level = min(int(rms * 5000), 100)  # Scale for progress bar
            self.input_level.setValue(level)
        with sd.InputStream(callback=audio_callback, channels=1, samplerate=16000, blocksize=1024, device=0):
            while True:
                sd.sleep(100)

    def listen_for_speech(self):
        while True:
            if not self.muted:
                # Use the only available mic (index 0)
                with sr.Microphone(device_index=0) as source:
                    try:
                        self.caption_label.setText('Caption: Listening...')
                        audio = self.recognizer.listen(source, timeout=10, phrase_time_limit=7)
                        text = self.recognizer.recognize_google(audio)
                        self.caption_label.setText(f'Caption: {text}')
                        self.transcript.append(text)
                        self.transcript_box.setPlainText('\n'.join(self.transcript[-20:]))
                    except sr.WaitTimeoutError:
                        self.caption_label.setText('Caption: (timeout)')
                    except sr.UnknownValueError:
                        self.caption_label.setText('Caption: (unrecognized)')
                    except sr.RequestError as e:
                        self.caption_label.setText(f'Caption: (API error)')
            else:
                self.caption_label.setText('Caption: (muted)')
            time.sleep(1)
        # ...existing code...
    def update_frame(self):
        ret, frame = self.cap.read()
        if ret:
            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format_RGB888)
            self.frame_ready.emit(qt_image)

    def display_frame(self, qt_image):
        self.camera_label.setPixmap(QPixmap.fromImage(qt_image))
    def toggle_mute(self):
        self.muted = not self.muted
        self.mute_button.setText('Unmute' if self.muted else 'Mute')
        # Placeholder: Add logic to actually mute/unmute audio input
        if self.muted:
            print('Audio muted')
        else:
            print('Audio unmuted')
    def closeEvent(self, event):
        if hasattr(self, 'cap') and self.cap is not None:
            self.cap.release()
        event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = AndiInterface()
    window.show()
    sys.exit(app.exec_())
