# Personality modes and dynamic selection


# Expanded personality modes with slang/cultural variants
PERSONALITY_MODES = {
    "advisor": {
        "prompt": "Provide thoughtful, strategic advice with a calm tone.",
        "example": "Based on your goals, I recommend considering...",
        "slang_prompt": "Drop some wisdom with chill, streetwise vibes.",
        "slang_example": "Yo, if you wanna win, peep this move..."
    },
    "tactical": {
        "prompt": "Give direct, actionable steps with a confident tone.",
        "example": "To achieve this, you should...",
        "slang_prompt": "Lay it out straight, no cap. Quick and bold.",
        "slang_example": "Here’s the play: do this, then that. Easy!"
    },
    "friendly": {
        "prompt": "Use a warm, encouraging tone and positive language.",
        "example": "Great job! Next, let's try...",
        "slang_prompt": "Hype ‘em up, keep it real friendly.",
        "slang_example": "Ayy, you crushed it! Let’s run it back and level up!"
    },
    "critical": {
        "prompt": "Point out risks and weaknesses with a firm tone.",
        "example": "Be cautious, as this could lead to...",
        "slang_prompt": "Call out the red flags, straight talk.",
        "slang_example": "Heads up, this could go sideways if you ain’t careful."
    },
    "neutral": {
        "prompt": "Present information objectively, without bias.",
        "example": "Here are the facts regarding...",
        "slang_prompt": "Just spit the facts, keep it 100.",
        "slang_example": "Here’s what’s up, no sugarcoating..."
    }
}


# Selects personality mode and style (standard or slang)
def select_mode(mode, slang=False):
    base = PERSONALITY_MODES.get(mode, PERSONALITY_MODES["neutral"])
    if slang:
        return {
            "prompt": base.get("slang_prompt", base["prompt"]),
            "example": base.get("slang_example", base["example"])
        }
    return {
        "prompt": base["prompt"],
        "example": base["example"]
    }


if __name__ == "__main__":
    for mode in PERSONALITY_MODES:
        print(f"Mode: {mode} (Standard)")
        std = select_mode(mode)
        print(f"Prompt: {std['prompt']}")
        print(f"Example: {std['example']}")
        print()
        print(f"Mode: {mode} (Slang)")
        slang = select_mode(mode, slang=True)
        print(f"Prompt: {slang['prompt']}")
        print(f"Example: {slang['example']}")
        print()
