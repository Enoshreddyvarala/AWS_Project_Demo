import json
import os
import uuid
from decimal import Decimal
from pathlib import Path

import boto3
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, session

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def required(name):
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


app = Flask(__name__)
app.secret_key = required("FLASK_SECRET_KEY")
region = os.getenv("AWS_REGION", "").strip() or required("AWS_DEFAULT_REGION")
SNS_TOPIC_ARN = required("SNS_TOPIC_ARN")
users_table_name = required("USERS_TABLE_NAME")
bookings_table_name = required("BOOKINGS_TABLE_NAME")

with (BASE_DIR / os.getenv("CATALOG_PATH", "catalog.json")).open(encoding="utf-8") as file:
    catalog = json.load(file)

# Boto3 uses the EC2 instance role through its default credential chain.
dynamodb = boto3.resource("dynamodb", region_name=region)
sns = boto3.client("sns", region_name=region)
users_table = dynamodb.Table(users_table_name)
bookings_table = dynamodb.Table(bookings_table_name)

# ---------------- ROUTES ----------------

@app.route('/')
def home():
    return render_template("index.html")


# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        users_table.put_item(
            Item={
                'email': request.form['email'],
                'name': request.form['name'],
                'password': request.form['password']
            }
        )
        return redirect('/login')

    return render_template("register.html")


# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        response = users_table.get_item(Key={'email': request.form['email']})
        user = response.get('Item')

        if user and user['password'] == request.form['password']:
            session['user'] = user['email']
            return redirect('/dashboard')

        return "Invalid Credentials"

    return render_template("login.html")


# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/login')

    # Fetch only logged-in user's bookings
    response = bookings_table.query(
        KeyConditionExpression=boto3.dynamodb.conditions.Key('email').eq(session['user'])
    )

    bookings = response.get('Items', [])
    return render_template("dashboard.html", bookings=bookings)


# ---------------- BUS ----------------
@app.route('/bus')
def bus():
    return render_template("bus.html", buses=catalog["buses"])


# ---------------- TRAIN ----------------
@app.route('/train')
def train():
    return render_template("train.html", trains=catalog["trains"])


# ---------------- FLIGHT ----------------
@app.route('/flight')
def flight():
    return render_template("flight.html", flights=catalog["flights"])


# ---------------- HOTELS ----------------
@app.route('/hotels')
def hotels():
    return render_template("hotels.html", hotels=catalog["hotels"])


# ---------------- SEAT SELECTION ----------------
@app.route('/seat/<transport_id>/<price>')
def seat(transport_id, price):
    if 'user' not in session:
        return redirect('/login')

    return render_template("seat.html", id=transport_id, price=price)


# ---------------- PAYMENT ----------------
@app.route('/payment', methods=['POST'])
def payment():
    if 'user' not in session:
        return redirect('/login')

    booking_id = str(uuid.uuid4())

    item = {
        'email': session['user'],
        'booking_id': booking_id,
        'transport_id': request.form['transport_id'],
        'seat': request.form['seat'],
        'price': Decimal(request.form['price'])
    }

    bookings_table.put_item(Item=item)

    # SNS Notification
    sns.publish(
        TopicArn=SNS_TOPIC_ARN,
        Subject=render_template("confirmed_subject.txt").strip(),
        Message=render_template("confirmed.txt", booking=item)
    )

    return render_template("ticket.html", booking=item)


# ---------------- CANCEL BOOKING ----------------
@app.route('/cancel/<booking_id>', methods=['POST'])
def cancel(booking_id):
    if 'user' not in session:
        return redirect('/login')

    bookings_table.delete_item(
        Key={
            'email': session['user'],
            'booking_id': booking_id
        }
    )

    sns.publish(
        TopicArn=SNS_TOPIC_ARN,
        Subject=render_template("cancelled_subject.txt").strip(),
        Message=render_template("cancelled.txt", booking_id=booking_id)
    )

    return redirect('/dashboard')


# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')


if __name__ == '__main__':
    app.run(host=required("HOST"), port=int(required("PORT")))
