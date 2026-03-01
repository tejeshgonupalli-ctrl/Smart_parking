# 🚗 Smart Parking Lot Management System

A complete Smart Parking Management System built using **Python (Backend)** and **Flask + HTML/CSS/JS (Frontend)**.

This system automates parking slot allocation, billing, VIP handling, and daily revenue reporting.

---

## 📌 Features

### ✅ Parking Management
- Automatic slot allocation
- VIP slot priority support
- Real-time parking status
- Vehicle entry & exit tracking

### ✅ Billing System
- Configurable base hours pricing
- Per-hour charge after base time
- Vehicle type multipliers:
  - Bike
  - Car
  - EV
  - Heavy
- Time rounding support

### ✅ Reporting
- Daily revenue summary
- CSV export
- Optional PDF export
- JSON-based persistent storage

---

## 🏗️ Tech Stack

### 🔹 Frontend
- HTML5
- CSS3
- JavaScript

### 🔹 Backend
- Python 3.x
- Flask (REST API)
- Datetime module
- OOP Design (ParkingLot, Vehicle, Slot)

### 🔹 Database / Storage
- JSON file (parking_state.json)
- CSV file (daily_revenue.csv)

---

## Setup
1. py -3.10 -m venv venv
2. venv\Script\activate
3. pip install -r requirements.txt
4. python app.py
