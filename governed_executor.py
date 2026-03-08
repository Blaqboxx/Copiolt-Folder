import logging
from autonomy_gate import autonomy_gate
from sandboxed_executor import sandboxed_execute
from automation_features import add_event_to_calendar, draft_email, send_notification

logging.basicConfig(filename="governed_actions.log", level=logging.INFO, format="%(asctime)s | %(message)s")

def execute_task(task):
    gate = autonomy_gate(task)
    if gate == "deny":
        logging.info(f"Denied: {task}")
        return "Denied by governance."
    if gate == "require_approval":
        # Simulate user approval (in real system, prompt user)
        approved = True  # Placeholder for approval logic
        if not approved:
            logging.info(f"Approval denied: {task}")
            return "Approval required. Not executed."
        logging.info(f"Approval granted: {task}")
    # Execute based on task type
    if task.get("type") == "command":
        result = sandboxed_execute(task["command"], task.get("args", []))
    elif task.get("type") == "calendar":
        result = add_event_to_calendar(task["title"], task["start_time"], task["end_time"])
    elif task.get("type") == "email":
        result = draft_email(task["recipient"], task["subject"], task["body"])
    elif task.get("type") == "notification":
        result = send_notification(task["message"])
    else:
        result = "Unknown task type."
    logging.info(f"Executed: {task} | Result: {result}")
    return result

if __name__ == "__main__":
    tasks = [
        {"type": "command", "command": "ls", "args": ["."], "risk_score": 10, "mode": "SAFE_MODE"},
        {"type": "calendar", "title": "Review Meeting", "start_time": "2026-02-23T09:00", "end_time": "2026-02-23T10:00", "risk_score": 40, "mode": "AUTO_MODE"},
        {"type": "email", "recipient": "user@example.com", "subject": "Action Required", "body": "Please review the attached.", "risk_score": 60, "mode": "ASSIST_MODE"},
        {"type": "notification", "message": "System update at 5pm.", "risk_score": 80, "mode": "CRITICAL_MODE"}
    ]
    for t in tasks:
        print(execute_task(t))
