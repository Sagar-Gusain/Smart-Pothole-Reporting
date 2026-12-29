import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.mail_agent import mail_agent


state = {
    "location_details": "Rajpur Road, Dehradun, Uttarakhand",
    "authority_name": "Uttarakhand PWD",
    "authority_email": "example@uk.gov.in",
    "coordinates": "30.3165, 78.0322",
    "detection_details": "A pothole detected on the main road."
}

result = mail_agent(state)

print("\nMail Agent Output:")
print(result)
