<<<<<<< HEAD
from flask import Flask, render_template, request, redirect, url_for, send_file, flash
from parking import ParkingLot, BillingPolicy
import io
import csv
import os

app = Flask(__name__)
app.secret_key = "replace-with-a-secure-key"  # change for production

# Reuse your existing ParkingLot. Adjust params if you want.
policy = BillingPolicy(base_hours=2.0, base_price=50.0, per_hour_after=25.0, rounding_minutes=15)
lot = ParkingLot(total_slots=30, vip_slots=3, billing_policy=policy)


@app.route("/")
def index():
    status = lot.current_status()
    # list active parked vehicles
    active = []
    for sid, s in lot.slots.items():
        if s.occupied and s.vehicle:
            active.append({
                "slot_id": sid,
                "reg_no": s.vehicle.reg_no,
                "vtype": s.vehicle.vtype,
                "vip": s.vehicle.vip,
                "entry_time": s.vehicle.entry_time
            })
    summary = lot.daily_summary()
    return render_template("index.html", status=status, active=active, summary=summary)


@app.route("/entry", methods=["POST"])
def entry():
    reg_no = request.form.get("reg_no", "").strip()
    vtype = request.form.get("vtype", "car").strip()
    vip = request.form.get("vip", "off") == "on"
    if not reg_no:
        flash("Registration number is required", "danger")
        return redirect(url_for("index"))
    sid = lot.vehicle_entry(reg_no, vtype=vtype, vip=vip)
    if sid:
        flash(f"Vehicle {reg_no} allocated slot {sid}", "success")
    else:
        flash("No free slots available", "danger")
    return redirect(url_for("index"))


@app.route("/exit", methods=["POST"])
def exit_vehicle():
    reg_no = request.form.get("reg_no_exit", "").strip()
    if not reg_no:
        flash("Registration number is required for exit", "danger")
        return redirect(url_for("index"))
    rec = lot.vehicle_exit(reg_no)
    if not rec:
        flash("Vehicle not found in the lot", "danger")
    else:
        flash(f"Vehicle {rec['reg_no']} exited. Fee: {rec['fee']}", "success")
    return redirect(url_for("index"))


@app.route("/toggle_vip/<int:sid>")
def toggle_vip(sid):
    slot = lot.slots.get(sid)
    if not slot:
        flash("Slot not found", "danger")
    else:
        slot.reserved_for_vip = not slot.reserved_for_vip
        lot.save_state()
        flash(f"Slot {sid} VIP set to {slot.reserved_for_vip}", "info")
    return redirect(url_for("index"))


@app.route("/export_csv")
def export_csv():
    # stream CSV of daily_revenue
    si = io.StringIO()
    # ensure fields match your parking.py export (adjust if you changed fields)
    fields = ['reg_no', 'vtype', 'vip', 'slot_id', 'entry_time', 'exit_time', 'parked_minutes', 'fee']
    writer = csv.DictWriter(si, fieldnames=fields)
    writer.writeheader()
    for r in lot.daily_revenue:
        # make sure every field exists
        row = {k: r.get(k, "") for k in fields}
        writer.writerow(row)
    si.seek(0)
    return send_file(io.BytesIO(si.getvalue().encode("utf-8")),
                     mimetype="text/csv",
                     download_name=f"daily_revenue_{lot.daily_summary()['date']}.csv",
                     as_attachment=True)


@app.route("/reset_revenue", methods=["POST"])
def reset_revenue():
    lot.daily_revenue = []
    lot.save_state()
    flash("Daily revenue cleared", "warning")
    return redirect(url_for("index"))


if __name__ == "__main__":
    # debug True for development only
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, host="0.0.0.0", port=port)
=======
from flask import Flask, render_template, request, redirect, url_for, send_file, flash
from parking import ParkingLot, BillingPolicy
import io
import csv
import os

app = Flask(__name__)
app.secret_key = "replace-with-a-secure-key"  # change for production

# Reuse your existing ParkingLot. Adjust params if you want.
policy = BillingPolicy(base_hours=2.0, base_price=50.0, per_hour_after=25.0, rounding_minutes=15)
lot = ParkingLot(total_slots=30, vip_slots=3, billing_policy=policy)


@app.route("/")
def index():
    status = lot.current_status()
    # list active parked vehicles
    active = []
    for sid, s in lot.slots.items():
        if s.occupied and s.vehicle:
            active.append({
                "slot_id": sid,
                "reg_no": s.vehicle.reg_no,
                "vtype": s.vehicle.vtype,
                "vip": s.vehicle.vip,
                "entry_time": s.vehicle.entry_time
            })
    summary = lot.daily_summary()
    return render_template("index.html", status=status, active=active, summary=summary)


@app.route("/entry", methods=["POST"])
def entry():
    reg_no = request.form.get("reg_no", "").strip()
    vtype = request.form.get("vtype", "car").strip()
    vip = request.form.get("vip", "off") == "on"
    if not reg_no:
        flash("Registration number is required", "danger")
        return redirect(url_for("index"))
    sid = lot.vehicle_entry(reg_no, vtype=vtype, vip=vip)
    if sid:
        flash(f"Vehicle {reg_no} allocated slot {sid}", "success")
    else:
        flash("No free slots available", "danger")
    return redirect(url_for("index"))


@app.route("/exit", methods=["POST"])
def exit_vehicle():
    reg_no = request.form.get("reg_no_exit", "").strip()
    if not reg_no:
        flash("Registration number is required for exit", "danger")
        return redirect(url_for("index"))
    rec = lot.vehicle_exit(reg_no)
    if not rec:
        flash("Vehicle not found in the lot", "danger")
    else:
        flash(f"Vehicle {rec['reg_no']} exited. Fee: {rec['fee']}", "success")
    return redirect(url_for("index"))


@app.route("/toggle_vip/<int:sid>")
def toggle_vip(sid):
    slot = lot.slots.get(sid)
    if not slot:
        flash("Slot not found", "danger")
    else:
        slot.reserved_for_vip = not slot.reserved_for_vip
        lot.save_state()
        flash(f"Slot {sid} VIP set to {slot.reserved_for_vip}", "info")
    return redirect(url_for("index"))


@app.route("/export_csv")
def export_csv():
    # stream CSV of daily_revenue
    si = io.StringIO()
    # ensure fields match your parking.py export (adjust if you changed fields)
    fields = ['reg_no', 'vtype', 'vip', 'slot_id', 'entry_time', 'exit_time', 'parked_minutes', 'fee']
    writer = csv.DictWriter(si, fieldnames=fields)
    writer.writeheader()
    for r in lot.daily_revenue:
        # make sure every field exists
        row = {k: r.get(k, "") for k in fields}
        writer.writerow(row)
    si.seek(0)
    return send_file(io.BytesIO(si.getvalue().encode("utf-8")),
                     mimetype="text/csv",
                     download_name=f"daily_revenue_{lot.daily_summary()['date']}.csv",
                     as_attachment=True)


@app.route("/reset_revenue", methods=["POST"])
def reset_revenue():
    lot.daily_revenue = []
    lot.save_state()
    flash("Daily revenue cleared", "warning")
    return redirect(url_for("index"))


if __name__ == "__main__":
    # debug True for development only
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, host="0.0.0.0", port=port)
>>>>>>> a86b85e0081dbfad3e64113554f042e32202f899
