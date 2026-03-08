# Example prompt for structured JSON output
# "Transcribe audio and return JSON with: utterance, start/end timestamps, confidence, speaker_id"

import json

def format_transcription(utterance, start, end, confidence, speaker_id):
    return {
        "utterance": utterance,
        "start": start,
        "end": end,
        "confidence": confidence,
        "speaker_id": speaker_id
    }

# Example usage
data = [
    format_transcription("Hello world", 0.0, 1.2, 0.98, 1),
    format_transcription("How are you?", 1.3, 2.5, 0.95, 1)
]
print(json.dumps(data, indent=2))
