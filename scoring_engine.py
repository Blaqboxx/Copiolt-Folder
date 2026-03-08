from typing import List, Dict
import math

# Example task structure
tasks = [
    {"id": 1, "domain": "finance", "urgency": 0.8, "leverage": 0.7, "description": "Pay invoice"},
    {"id": 2, "domain": "health", "urgency": 0.5, "leverage": 0.9, "description": "Schedule checkup"},
    {"id": 3, "domain": "work", "urgency": 0.9, "leverage": 0.6, "description": "Submit report"}
]

# Scoring function: combines urgency and leverage, can be extended for domain weighting
def score_task(task: Dict) -> float:
    # Example: weighted sum, can be replaced with more complex logic
    return 0.6 * task["urgency"] + 0.4 * task["leverage"]

# Compound calculator for cross-domain tasks
def rank_tasks(tasks: List[Dict]) -> List[Dict]:
    for task in tasks:
        task["score"] = score_task(task)
    return sorted(tasks, key=lambda x: x["score"], reverse=True)

if __name__ == "__main__":
    ranked = rank_tasks(tasks)
    for task in ranked:
        print(f"Task: {task['description']} | Score: {task['score']:.2f}")
