# 2024114007/blackbox/tests/helpers.py
def call_api(session, base_url, method, path, headers=None, json=None):
    method = method.lower()
    url = f"{base_url}{path}"
    return session.request(method=method, url=url, headers=headers or {}, json=json)


def get_error_message(resp_json):
    # Handles APIs that return either {"error": "..."} or {"message": "..."}
    return resp_json.get("error") or resp_json.get("message") or ""