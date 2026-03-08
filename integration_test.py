from scoring_engine import rank_tasks
from personality_router import select_mode

# Example integration: rank tasks and generate personality-based response

def generate_response(tasks, mode):
    ranked = rank_tasks(tasks)
    top_task = ranked[0]
    personality = select_mode(mode)
    response = f"[{mode.capitalize()} Mode]\n{personality['prompt']}\nTask: {top_task['description']} | Score: {top_task['score']:.2f}\nExample: {personality['example']}"
    return response

if __name__ == "__main__":
    tasks = [
        {"id": 1, "domain": "finance", "urgency": 0.8, "leverage": 0.7, "description": "Pay invoice"},
        {"id": 2, "domain": "health", "urgency": 0.5, "leverage": 0.9, "description": "Schedule checkup"},
        {"id": 3, "domain": "work", "urgency": 0.9, "leverage": 0.6, "description": "Submit report"}
    ]
    for mode in ["advisor", "tactical", "friendly", "critical", "neutral"]:
        print(generate_response(tasks, mode))
        print()
