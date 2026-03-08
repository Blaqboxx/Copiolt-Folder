# Personality modes and dynamic selection

PERSONALITY_MODES = {
    "advisor": {
        "prompt": "Provide thoughtful, strategic advice with a calm tone.",
        "example": "Based on your goals, I recommend considering..."
    },
    "tactical": {
        "prompt": "Give direct, actionable steps with a confident tone.",
        "example": "To achieve this, you should..."
    },
    "friendly": {
        "prompt": "Use a warm, encouraging tone and positive language.",
        "example": "Great job! Next, let's try..."
    },
    "critical": {
        "prompt": "Point out risks and weaknesses with a firm tone.",
        "example": "Be cautious, as this could lead to..."
    },
    "neutral": {
        "prompt": "Present information objectively, without bias.",
        "example": "Here are the facts regarding..."
    }
}

def select_mode(mode):
    return PERSONALITY_MODES.get(mode, PERSONALITY_MODES["neutral"])

if __name__ == "__main__":
    for mode in PERSONALITY_MODES:
        print(f"Mode: {mode}")
        print(f"Prompt: {PERSONALITY_MODES[mode]['prompt']}")
        print(f"Example: {PERSONALITY_MODES[mode]['example']}")
        print()
