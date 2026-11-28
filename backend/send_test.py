import os
import africastalking

africastalking.initialize(
    username=os.environ["AT_USERNAME"],
    api_key=os.environ["AT_API_KEY"],
)

sms = africastalking.SMS
response = sms.send("Test message from my app", ["+256757396430"])  # replace with your number
print(response)
