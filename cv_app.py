#!flask/bin/python
from flask import Flask, render_template, send_from_directory, send_file, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Networking requirements
import socket
import os

import uuid
import secrets
import json

# run on ip address of machine
# print ip address to terminal
def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    ip = "0.0.0.0"
    try:
        s.connect(("10.255.255.255", 1))  # try to connect to bogon ip to get ip of machine
        ip = s.getsockname()[0]  # returns ip address of server on local network
    except:
        pass
    finally:
        s.close()
    return ip


# Set up Flask App, define page request and response handling here

# Todo
# - Add check in javascript for if end date is past start date
# - Add script for obsoleting data in db

# File path of local machine
DIR = os.getcwd()

# Creates a flask app
app = Flask(__name__)

# Configure SQLite database
#basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{os.path.join(DIR, "app.db")}'
#app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

class Base(DeclarativeBase):
    pass

# Initialize database
db = SQLAlchemy(app, model_class=Base)

# Define a model
class PollSession(db.Model):
    id : Mapped[int] = mapped_column(primary_key=True)
    startDate: Mapped[str] = mapped_column(nullable=False)
    endDate: Mapped[str] = mapped_column(nullable=False)
    email: Mapped[str] = mapped_column(nullable=False)
    uid: Mapped[str] = mapped_column(unique=True, nullable=False)
    adminToken: Mapped[str] = mapped_column(unique=True, nullable=False)
    closed: Mapped[bool] = mapped_column(nullable=False)

class PollUser(db.Model):
    id : Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(nullable=False)
    dates: Mapped[str] = mapped_column(nullable=False)
    sessionId: Mapped[str] = mapped_column(nullable=False)

# Takes a list of CalendarUser and returns a dict of dates to counts
def generateResults(cal_user_list):
    dates_count = {}
    for user in cal_user_list:
        dates_picked = json.loads(user.dates)
        for date in dates_picked:
            if date in dates_count:
                dates_count[date] += 1
            else:
                dates_count[date] = 1
    return dates_count

# Create tables when app starts
with app.app_context():
    db.create_all()

###########################################################
####### ERROR Handling ####################################
###########################################################

# File Not Found Error
@app.errorhandler(404)
def file_not_found(e):
    return render_template("404.html"), 404

# Method not allowed Error
@app.errorhandler(405)
def method_not_allowed(e):
    return render_template("405.html"), 405

# Server Error
@app.errorhandler(500)
def service_not_found(e):
    return render_template("500.html"), 500

###########################################################
####### Routing Handling ##################################
###########################################################

# Home Page
@app.route("/", methods=["GET"])
def home():
    return render_template("wayf.html")

# Calendar generation
@app.route("/generatePoll", methods=["POST"])
def generatePoll():
    startDate = request.form.get("start-date")
    endDate = request.form.get("end-date")
    email = request.form.get("email-address")

    publicPollId = str(uuid.uuid4())
    adminToken = secrets.token_urlsafe(32)

    sess = PollSession(startDate=startDate, endDate=endDate, email=email, uid=publicPollId, adminToken=adminToken, closed=False)
    db.session.add(sess)
    db.session.commit()

    # Return two urls to creator
    base_url = request.host_url
    poll_url = base_url + f'poll/view/{publicPollId}'
    admin_url = base_url + f'poll/admin/{adminToken}'
    
    return render_template("postpoll.html", poll_url=poll_url, admin_url=admin_url)

# Dates submitted in poll
@app.route("/poll/submit", methods=["POST"])
def submit():
    user_name = request.form.get("user_name")
    selected_dates_json = request.form.get("selected_dates")
    sessId = request.form.get("sess")

    sess = PollSession.query.filter_by(uid=sessId, closed=False).first_or_404()

    userSelection = PollUser(name=user_name, dates=selected_dates_json, sessionId=sessId)
    db.session.add(userSelection)
    db.session.commit()
    
    return render_template("success-calendar.html")

@app.route("/poll/view/<uid>", methods=["GET"])
def viewpoll(uid):
    sess = PollSession.query.filter_by(uid=uid, closed=False).first_or_404()
    return render_template("calendar.html", start_date=sess.startDate, end_date=sess.endDate, session_id=sess.uid)

@app.route("/poll/admin/<token>", methods=["GET"])
def pollresults(token):
    sess = PollSession.query.filter_by(adminToken=token).first_or_404()

    votes = PollUser.query.filter_by(sessionId=sess.uid).all()

    date_data = generateResults(votes)

    return render_template('poll-admin.html', closed=sess.closed, count=len(votes), token=token, date_data=date_data)

@app.route("/poll/admin/close", methods=["POST"])
def closepoll():
    token = request.form.get("token")

    sess = PollSession.query.filter_by(adminToken=token).first_or_404()

    votes = PollUser.query.filter_by(sessionId=sess.uid).all()

    date_data = generateResults(votes)

    if request.method == "POST":
        # Close poll
        sess.closed = True
        db.session.commit()
        
    return render_template('poll-admin.html', closed=sess.closed, count=len(votes), date_data=date_data)


if __name__ == '__main__':
    app.run(port=8888, debug=True) # run app
