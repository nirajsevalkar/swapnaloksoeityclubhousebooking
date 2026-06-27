# Society Clubhouse Booking System

A full-featured web app for society members to book the clubhouse — daily or hourly — with UPI payment support.

## Features
- Member login by flat number + PIN (default PIN: 1234)
- Wings A–G with all flats pre-loaded
- Full Day booking: ₹1,500 | Hourly: ₹200/hr
- Available 7 AM – 10 PM only
- Real-time availability: shows who has booked
- UPI-only payment with transaction reference
- My Bookings page with cancel option
- All Upcoming Bookings view
- CSV data storage (no database needed)

## Setup

### 1. Install Python (3.8+)
Make sure Python is installed: `python --version`

### 2. Install dependencies
```bash
cd clubhouse
pip install -r requirements.txt
```

### 3. Run the app
```bash
python app.py
```

### 4. Open in browser
Visit: http://localhost:5000

## Login
- Select your **Wing** (A–G)
- Select your **Flat Number**
- Enter PIN: **1234** (default for all flats)

## Customize

### Change UPI ID
In `templates/index.html`, find this line and replace with your real UPI ID:
```javascript
const UPI_ID = "society.clubhouse@upi";
```

### Add your QR Code
Replace the placeholder in `templates/index.html`:
Find `<div class="upi-qr"` and replace with an `<img>` tag pointing to your QR code image.

### Change member PINs
Edit `data/members.csv` — update the `pin` column for each flat.
You can also update `member_name` to real resident names.

### Change rates
In `app.py`, update:
```python
RATE_DAILY = 1500
RATE_HOURLY = 200
```

## File Structure
```
clubhouse/
├── app.py              ← Flask backend
├── requirements.txt
├── templates/
│   └── index.html      ← Single-page frontend
└── data/
    ├── members.csv     ← All flat members + PINs
    └── bookings.csv    ← All booking records
```

## Data Files

### members.csv
`flat_number, wing, floor, flat_suffix, member_name, pin`

### bookings.csv
`booking_id, flat_number, member_name, booking_type, booking_date, start_time, end_time, total_hours, amount, upi_ref, status, booked_at`
