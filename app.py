from flask import Flask, request, jsonify, session, render_template
import csv
import os
import uuid
from datetime import datetime, date
import json

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "clubhouse_secret_key_2024")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEMBERS_CSV = os.path.join(BASE_DIR, "data", "members.csv")
BOOKINGS_CSV = os.path.join(BASE_DIR, "data", "bookings.csv")

RATE_DAILY = 1500
RATE_HOURLY = 200
OPEN_HOUR = 7   # 7 AM
CLOSE_HOUR = 22  # 10 PM

# ── helpers ──────────────────────────────────────────────────────────────────

def read_members():
    members = {}
    with open(MEMBERS_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            members[row["flat_number"].upper()] = row
    return members

def read_bookings():
    bookings = []
    if not os.path.exists(BOOKINGS_CSV):
        return bookings
    with open(BOOKINGS_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            bookings.append(row)
    return bookings

def write_booking(booking):
    file_exists = os.path.exists(BOOKINGS_CSV) and os.path.getsize(BOOKINGS_CSV) > 0
    with open(BOOKINGS_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "booking_id","flat_number","member_name","booking_type",
            "booking_date","start_time","end_time","total_hours",
            "amount","upi_ref","status","booked_at"
        ])
        if not file_exists:
            writer.writeheader()
        writer.writerow(booking)

def update_booking_status(booking_id, upi_ref, status):
    bookings = read_bookings()
    updated = []
    for b in bookings:
        if b["booking_id"] == booking_id:
            b["upi_ref"] = upi_ref
            b["status"] = status
        updated.append(b)
    with open(BOOKINGS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "booking_id","flat_number","member_name","booking_type",
            "booking_date","start_time","end_time","total_hours",
            "amount","upi_ref","status","booked_at"
        ])
        writer.writeheader()
        writer.writerows(updated)

def cancel_booking_by_id(booking_id, flat_number):
    bookings = read_bookings()
    found = False
    updated = []
    for b in bookings:
        if b["booking_id"] == booking_id and b["flat_number"] == flat_number:
            b["status"] = "cancelled"
            found = True
        updated.append(b)
    if found:
        with open(BOOKINGS_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "booking_id","flat_number","member_name","booking_type",
                "booking_date","start_time","end_time","total_hours",
                "amount","upi_ref","status","booked_at"
            ])
            writer.writeheader()
            writer.writerows(updated)
    return found

# ── routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    flat = data.get("flat_number", "").strip().upper()
    pin  = data.get("pin", "").strip()
    members = read_members()
    if flat in members and members[flat]["pin"] == pin:
        session["flat_number"] = flat
        session["member_name"] = members[flat]["member_name"]
        return jsonify({"success": True, "flat_number": flat, "member_name": members[flat]["member_name"]})
    return jsonify({"success": False, "message": "Invalid flat number or PIN"}), 401

@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"success": True})

@app.route("/api/me")
def me():
    if "flat_number" in session:
        return jsonify({"logged_in": True, "flat_number": session["flat_number"], "member_name": session["member_name"]})
    return jsonify({"logged_in": False})

@app.route("/api/availability")
def availability():
    check_date = request.args.get("date")
    if not check_date:
        return jsonify({"error": "date required"}), 400

    bookings = read_bookings()
    day_bookings = [b for b in bookings if b["booking_date"] == check_date and b["status"] != "cancelled"]

    booked_hours = set()
    full_day = False
    booker_info = None

    for b in day_bookings:
        if b["booking_type"] == "daily":
            full_day = True
            booker_info = {"flat": b["flat_number"], "name": b["member_name"], "type": "Full Day"}
        elif b["booking_type"] == "hourly":
            sh = int(b["start_time"].split(":")[0])
            eh = int(b["end_time"].split(":")[0])
            for h in range(sh, eh):
                booked_hours.add(h)

    slots = []
    for h in range(OPEN_HOUR, CLOSE_HOUR):
        label = f"{h:02d}:00 – {h+1:02d}:00"
        am_pm = "AM" if h < 12 else "PM"
        disp_h = h if h <= 12 else h - 12
        disp_end = h+1 if h+1 <= 12 else h+1 - 12
        end_ap = "AM" if h+1 < 12 else "PM"
        label_nice = f"{disp_h}:00 {am_pm} – {disp_end}:00 {end_ap}"
        booked_by = None
        if h in booked_hours:
            for b in day_bookings:
                if b["booking_type"] == "hourly":
                    sh = int(b["start_time"].split(":")[0])
                    eh = int(b["end_time"].split(":")[0])
                    if sh <= h < eh:
                        booked_by = {"flat": b["flat_number"], "name": b["member_name"]}
                        break
        slots.append({
            "hour": h,
            "label": label_nice,
            "booked": h in booked_hours,
            "booked_by": booked_by
        })

    return jsonify({
        "date": check_date,
        "full_day_booked": full_day,
        "full_day_booker": booker_info,
        "slots": slots,
        "booked_hours": list(booked_hours)
    })

@app.route("/api/book", methods=["POST"])
def book():
    if "flat_number" not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.json
    btype      = data.get("booking_type")   # daily / hourly
    bdate      = data.get("date")
    start_time = data.get("start_time", "07:00")
    end_time   = data.get("end_time",   "22:00")
    upi_ref    = data.get("upi_ref", "").strip()

    if not bdate or not btype:
        return jsonify({"error": "Missing fields"}), 400

    # Date must not be in past
    try:
        booking_date = datetime.strptime(bdate, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Invalid date"}), 400

    if booking_date < date.today():
        return jsonify({"error": "Cannot book past dates"}), 400

    # Conflict check
    bookings = read_bookings()
    day_bookings = [b for b in bookings if b["booking_date"] == bdate and b["status"] != "cancelled"]

    for b in day_bookings:
        if b["booking_type"] == "daily":
            return jsonify({"error": "Clubhouse is already fully booked on this day", "booker": b["flat_number"]}), 409

    if btype == "daily":
        if day_bookings:
            return jsonify({"error": "There are existing hourly bookings on this day. Full-day booking not possible."}), 409
        total_hours = CLOSE_HOUR - OPEN_HOUR
        amount = RATE_DAILY
        start_time = f"{OPEN_HOUR:02d}:00"
        end_time   = f"{CLOSE_HOUR:02d}:00"
    elif btype == "hourly":
        try:
            sh = int(start_time.split(":")[0])
            eh = int(end_time.split(":")[0])
        except Exception:
            return jsonify({"error": "Invalid time"}), 400
        if sh < OPEN_HOUR or eh > CLOSE_HOUR or sh >= eh:
            return jsonify({"error": f"Bookings allowed only between 7 AM and 10 PM"}), 400
        # Check hour conflicts
        booked_hours = set()
        for b in day_bookings:
            if b["booking_type"] == "hourly":
                bsh = int(b["start_time"].split(":")[0])
                beh = int(b["end_time"].split(":")[0])
                for h in range(bsh, beh):
                    booked_hours.add(h)
        for h in range(sh, eh):
            if h in booked_hours:
                return jsonify({"error": f"Slot {h:02d}:00 is already booked"}), 409
        total_hours = eh - sh
        amount = total_hours * RATE_HOURLY
    else:
        return jsonify({"error": "Invalid booking type"}), 400

    booking = {
        "booking_id": str(uuid.uuid4())[:8].upper(),
        "flat_number": session["flat_number"],
        "member_name": session["member_name"],
        "booking_type": btype,
        "booking_date": bdate,
        "start_time": start_time,
        "end_time": end_time,
        "total_hours": total_hours,
        "amount": amount,
        "upi_ref": upi_ref,
        "status": "confirmed",
        "booked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    write_booking(booking)
    return jsonify({"success": True, "booking": booking})

@app.route("/api/my-bookings")
def my_bookings():
    if "flat_number" not in session:
        return jsonify({"error": "Not logged in"}), 401
    bookings = read_bookings()
    mine = [b for b in bookings if b["flat_number"] == session["flat_number"]]
    mine.sort(key=lambda x: x["booking_date"], reverse=True)
    return jsonify({"bookings": mine})

@app.route("/api/cancel", methods=["POST"])
def cancel():
    if "flat_number" not in session:
        return jsonify({"error": "Not logged in"}), 401
    data = request.json
    booking_id = data.get("booking_id")
    if not booking_id:
        return jsonify({"error": "Missing booking ID"}), 400
    ok = cancel_booking_by_id(booking_id, session["flat_number"])
    if ok:
        return jsonify({"success": True})
    return jsonify({"error": "Booking not found or not yours"}), 404

@app.route("/api/all-bookings")
def all_bookings():
    """Public: upcoming confirmed bookings for display"""
    bookings = read_bookings()
    today = date.today().strftime("%Y-%m-%d")
    upcoming = [b for b in bookings if b["booking_date"] >= today and b["status"] == "confirmed"]
    upcoming.sort(key=lambda x: (x["booking_date"], x["start_time"]))
    # mask member detail slightly for privacy
    for b in upcoming:
        b["display_name"] = b["flat_number"]
    return jsonify({"bookings": upcoming})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
