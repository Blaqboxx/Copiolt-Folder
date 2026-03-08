# Autonomy gate and execution governance
import logging

def risk_engine(task):
    # Dummy risk scoring: real implementation would use ML or rules
    return task.get('risk_score', 0)

def permission_manager(task):
    # Dummy permission: real implementation would check user/task context
    return task.get('mode', 'SAFE_MODE')

threshold = 50
allowed_levels = {"SAFE_MODE", "ASSIST_MODE", "AUTO_MODE"}

def autonomy_gate(task):
    """
    Determines if a task can be executed based on risk and permission.
    Returns: 'require_approval', 'deny', or 'execute'.
    """
    risk_score = risk_engine(task)
    permission_level = permission_manager(task)

    threshold = 50  # Risk score threshold for requiring approval
    allowed_levels = {"SAFE_MODE", "ASSIST_MODE", "AUTO_MODE"}

    if risk_score > threshold:
        return "require_approval"
    if permission_level not in allowed_levels:
        return "deny"
    return "execute"

if __name__ == "__main__":
    # Example tasks
    tasks = [
        {"description": "Low risk, safe mode", "risk_score": 10, "mode": "SAFE_MODE"},
        {"description": "Medium risk, auto mode", "risk_score": 40, "mode": "AUTO_MODE"},
        {"description": "High risk, assist mode", "risk_score": 60, "mode": "ASSIST_MODE"},
        {"description": "Critical, restricted mode", "risk_score": 80, "mode": "CRITICAL_MODE"}
    ]
    for t in tasks:
        result = autonomy_gate(t)
        print(f"Task: {t['description']} | Gate: {result}")
