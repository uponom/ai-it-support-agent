"""Explicitly selected deterministic conversation scripts for offline demos."""


class Mock:
    mode = "mock"

    def __init__(self, scenario="mac"):
        self.scenario = scenario

    def complete(self, messages, tools):
        steps, response = SCENARIOS[self.scenario]
        current_index = max(index for index, item in enumerate(messages) if item["role"] == "user")
        results = [item["content"] for item in messages[current_index + 1:] if item["role"] == "tool"]
        if len(results) >= len(steps):
            failed = any('"error":' in result for result in results)
            if failed and self.scenario != "denial":
                response = "The requested data is unavailable. Use /ticket to draft an escalation."
            return {"message": {"content": response}}
        name, arguments = steps[len(results)]
        return {"message": {"content": "", "tool_calls": [
            {"type": "function", "function": {"name": name, "arguments": arguments}}
        ]}}


SCENARIOS = {
    "mac": ([
        ("list_my_devices", {}),
        ("get_device_compliance", {"device_id": "mac-1042"}),
        ("search_knowledge_base", {"query": "macOS overdue security update Microsoft 365"}),
    ], "OR-MAC-1042 is non-compliant because macOS 15.7.3 is overdue. Install the required "
       "update and refresh compliance (KB-102). This may explain the Microsoft 365 problem. "
       "A Conditional Access denial requires sign-in evidence (KB-101). Use /ticket if access still fails."),
    "filevault": ([
        ("list_my_devices", {}),
        ("get_encryption_status", {"device_id": "mac-1042"}),
    ], "The fictional inventory reports FileVault enabled on mac-1042."),
    "windows": ([
        ("list_my_devices", {}),
        ("get_device_compliance", {"device_id": "win-2042"}),
        ("search_knowledge_base", {"query": "Windows suspended BitLocker"}),
    ], "The Intune record shows BitLocker protection is suspended on win-2042. See KB-104 for guidance."),
    "password": ([
        ("search_knowledge_base", {"query": "forgot password self-service reset"}),
    ], "Follow the approved self-service procedure in KB-107. Use https://password-reset.example.com."),
    "access": ([
        ("get_application_access", {"app_id": "finance-reporting"}),
    ], "For Ava, Finance Reporting Portal requires manager approval. Use /access finance-reporting "
       "to draft a request and review it before confirming."),
    "denial": ([
        ("get_device_compliance", {"device_id": "mac-1043"}),
    ], "The simulated tool returned an access decision. Check the displayed tool activity."),
}
