
import os
import requests
from dotenv import load_dotenv

load_dotenv()

#JIRA_URL = "https://mr-nishanth.atlassian.net"

# Adjust these names if your .env uses different variable names.
EMAIL = os.getenv("JIRA_EMAIL")
API_TOKEN = os.getenv("JIRA_API_TOKEN")
JIRA_URL = os.getenv("JIRA_URL")
if not EMAIL or not API_TOKEN:
    raise SystemExit(
        "Missing JIRA_EMAIL or JIRA_API_TOKEN in .env"
    )

response = requests.get(
    f"{JIRA_URL}/rest/api/3/field/search",
    params={"query": "Target Repositories"},
    auth=(EMAIL, API_TOKEN),
    headers={"Accept": "application/json"},
    timeout=20,
)

print(f"HTTP Status: {response.status_code}")

if not response.ok:
    print(response.text)
    raise SystemExit("Jira API request failed")

data = response.json()

matches = [
    field for field in data.get("values", [])
    if field.get("name") == "Target Repositories"
]

if not matches:
    print("Target Repositories field not found.")
    raise SystemExit(1)

for field in matches:
    print("\nCustom field found:")
    print(f"Name: {field['name']}")
    print(f"ID:   {field['id']}")
    print(f"Type: {field.get('schema', {}).get('type')}")

    print("\nAdd this to your .env:")
    print(f"JIRA_REPOSITORY_FIELD={field['id']}")
