# Integration & Hardening: End-to-end testing, security audit, calibration
import logging

# Example integration test
from scoring_engine import rank_tasks
from personality_router import select_mode
from sandboxed_executor import sandboxed_execute
from automation_features import add_event_to_calendar, draft_email, send_notification

logging.basicConfig(filename="integration_audit.log", level=logging.INFO, format="%(asctime)s | %(message)s")

def end_to_end_test():
    tasks = [
        {"id": 1, "domain": "finance", "urgency": 0.8, "leverage": 0.7, "description": "Pay invoice"},
        {"id": 2, "domain": "health", "urgency": 0.5, "leverage": 0.9, "description": "Schedule checkup"},
        {"id": 3, "domain": "work", "urgency": 0.9, "leverage": 0.6, "description": "Submit report"}
    ]
    ranked = rank_tasks(tasks)
    top_task = ranked[0]
    mode = "advisor"
    personality = select_mode(mode)
    logging.info(f"Personality mode: {mode}")
    logging.info(f"Top task: {top_task['description']} | Score: {top_task['score']:.2f}")
    # Sandbox test
    output = sandboxed_execute("ls", ["."])
    logging.info(f"Sandbox output: {output}")
    # Automation test
    cal = add_event_to_calendar("Project Meeting", "2026-02-22T10:00", "2026-02-22T11:00")
    email = draft_email("user@example.com", "Update", "Project status attached.")
    notif = send_notification("Meeting starts in 10 minutes.")
    logging.info(f"Calendar: {cal}")
    logging.info(f"Email: {email}")
    logging.info(f"Notification: {notif}")
    print("End-to-end integration test complete. Check integration_audit.log.")

if __name__ == "__main__":
    end_to_end_test()
