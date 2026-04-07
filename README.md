# Olliad Hotel Management System
Flask-based HMS for Olliad Hotel, Kajiado County.

## Setup & Run

```bash
# 1. Create virtual environment
python -m venv venv
source venv/bin/activate        # Mac/Linux
# venv\Scripts\activate         # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
python app.py
```

Then open: http://127.0.0.1:5000

## Features
- Dashboard with live stats
- Guest registration & profiles
- Room inventory with floor/type/status filtering
- Reservations (create, check-out)
- Billing with auto-calculated amounts (nights × rate)
- 105 rooms pre-seeded across 10 floors

## Stack
- Backend: Python / Flask
- Database: SQLite (auto-created on first run)
- Frontend: HTML5, CSS3, Vanilla JS
- Fonts: Cormorant Garamond + DM Sans
