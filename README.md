# TravelGo on EC2

From the project directory on Linux with Python 3.10 or newer, run

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
chmod 600 .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Edit `.env` on the instance. Paste the generated value into `FLASK_SECRET_KEY` once and keep it stable across restarts and workers. Changing it invalidates existing sessions. You can also set the variables directly in the service environment, which takes precedence over the file.

| Variable | Value |
| --- | --- |
| AWS_DEFAULT_REGION | Region containing the tables and SNS topic. AWS_REGION overrides this if set. |
| USERS_TABLE_NAME | DynamoDB table with string partition key `email` |
| BOOKINGS_TABLE_NAME | DynamoDB table with string partition key `email` and string sort key `booking_id` |
| SNS_TOPIC_ARN | Full ARN of the SNS topic for confirmations and cancellations |
| HOST, PORT | Listening address and port. The example assumes a reverse proxy on the same instance. |
| CATALOG_PATH | Optional location of the JSON listings. Defaults to `catalog.json` alongside app.py. |

Attach an EC2 instance role allowing DynamoDB GetItem and PutItem on the users table, Query, PutItem and DeleteItem on the bookings table, and SNS Publish on the topic. No AWS access keys are needed in the file.

Run from the project directory with the virtual environment active.

```sh
gunicorn -c gunicorn.conf.py app:app
```

Restart after changing configuration or listings. Edit the four text files in `templates/` to change SNS subjects and messages.

Before accepting real users, address the existing plaintext password storage and server-side validation of submitted prices.
