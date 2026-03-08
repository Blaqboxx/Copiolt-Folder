# Audio (ears) for Andi
import speech_recognition as sr


class Audio:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.microphone = sr.Microphone()

    def listen(self, timeout=1.0, phrase_time_limit=5.0):
        with self.microphone as source:
            print('Listening...')
            try:
                audio = self.recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_time_limit,
                )
            except sr.WaitTimeoutError:
                return None
        try:
            text = self.recognizer.recognize_google(audio)
            print('Heard:', text)
            return text
        except sr.UnknownValueError:
            print('Could not understand audio')
            return None
        except sr.RequestError as e:
            print('Error with speech recognition service:', e)
            return None
