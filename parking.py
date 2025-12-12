<<<<<<< HEAD
"""
Smart Parking Lot Management System
File: smart_parking.py

Features implemented:
- Slot allocation (first available or VIP priority)
- Time tracking using datetime
- Billing engine with variable pricing:
    * Configurable base fixed window (e.g., first 2 hours fixed charge)
    * Afterwards per-hour (rounded up to next minute/hour as configured)
    * Vehicle-type pricing multipliers (bike/car/ev/heavy)
- Vehicle exit processing and revenue update
- Daily revenue report (printed & exportable as CSV and optional PDF)
- CLI menu with color-coded output (uses colorama if available)
- Data persistence for slots & daily revenue using JSON file (simple)

Dependencies (optional):
- colorama (for colored CLI): pip install colorama
- reportlab (for PDF export): pip install reportlab

Run: python smart_parking.py

This implementation is designed to be readable and easy to extend.
"""

from __future__ import annotations
import json
import csv
import math
from datetime import datetime, timedelta
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, List
import os

# Optional dependencies
try:
    from colorama import init as _colorama_init, Fore, Style
    _colorama_init(autoreset=True)
    COLOR = True
except Exception:
    COLOR = False
    class Fore:
        RED = ""
        GREEN = ""
        YELLOW = ""
        BLUE = ""
        CYAN = ""
        MAGENTA = ""
    class Style:
        RESET_ALL = ""

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    PDF_AVAILABLE = True
except Exception:
    PDF_AVAILABLE = False

STORAGE_FILE = "parking_state.json"
REVENUE_CSV = "daily_revenue.csv"

@dataclass
class Vehicle:
    reg_no: str
    vtype: str  # bike, car, ev, heavy
    vip: bool = False
    entry_time: Optional[str] = None  # ISO format

    def entry_dt(self) -> Optional[datetime]:
        return datetime.fromisoformat(self.entry_time) if self.entry_time else None

@dataclass
class Slot:
    slot_id: int
    occupied: bool = False
    vehicle: Optional[Vehicle] = None
    reserved_for_vip: bool = False

@dataclass
class BillingPolicy:
    base_hours: float = 2.0
    base_price: float = 30.0  # fixed price for base_hours
    per_hour_after: float = 20.0  # per hour after base
    rounding_minutes: int = 15  # round up to nearest X minutes for billing
    vehicle_type_multiplier: Dict[str, float] = field(default_factory=lambda: {
        'bike': 0.5,
        'car': 1.0,
        'ev': 1.1,
        'heavy': 1.5,
    })

    def calculate_fee(self, parked_minutes: int, vtype: str) -> float:
        # convert minutes to hours float
        hours = parked_minutes / 60.0
        multiplier = self.vehicle_type_multiplier.get(vtype, 1.0)
        if hours <= self.base_hours:
            amount = self.base_price
        else:
            extra_hours = hours - self.base_hours
            amount = self.base_price + math.ceil(extra_hours) * self.per_hour_after
        return round(amount * multiplier, 2)

class ParkingLot:
    def __init__(self, total_slots: int = 50, vip_slots: int = 5, billing_policy: BillingPolicy = None):
        self.total_slots = total_slots
        self.billing = billing_policy if billing_policy else BillingPolicy()
        self.slots: Dict[int, Slot] = {i: Slot(slot_id=i) for i in range(1, total_slots + 1)}
        # reserve last N slots as VIP by default
        for i in range(total_slots - vip_slots + 1, total_slots + 1):
            if i in self.slots:
                self.slots[i].reserved_for_vip = True
        self.daily_revenue: List[Dict] = []
        self.load_state()

    def save_state(self):
        data = {
            'slots': {sid: {
                'occupied': slot.occupied,
                'reserved_for_vip': slot.reserved_for_vip,
                'vehicle': asdict(slot.vehicle) if slot.vehicle else None
            } for sid, slot in self.slots.items()},
            'daily_revenue': self.daily_revenue
        }
        with open(STORAGE_FILE, 'w') as f:
            json.dump(data, f, indent=2)

    def load_state(self):
        if not os.path.exists(STORAGE_FILE):
            return
        try:
            with open(STORAGE_FILE, 'r') as f:
                data = json.load(f)
            for sid, info in data.get('slots', {}).items():
                sid_i = int(sid)
                slot = self.slots.get(sid_i)
                if not slot:
                    continue
                slot.occupied = info.get('occupied', False)
                slot.reserved_for_vip = info.get('reserved_for_vip', slot.reserved_for_vip)
                v = info.get('vehicle')
                slot.vehicle = Vehicle(**v) if v else None
            self.daily_revenue = data.get('daily_revenue', [])
        except Exception as e:
            print((Fore.YELLOW + "Warning: failed to load state:") if COLOR else "Warning:", e)

    def find_next_free_slot(self, vip_preference: bool = False) -> Optional[int]:
        # If vip_preference, try reserved VIP slots first
        if vip_preference:
            for sid, slot in self.slots.items():
                if slot.reserved_for_vip and not slot.occupied:
                    return sid
        # Normal allocation: lowest-numbered unoccupied non-VIP, but can allocate VIP if nothing else
        for sid, slot in self.slots.items():
            if not slot.occupied and not slot.reserved_for_vip:
                return sid
        # fallback: any free slot
        for sid, slot in self.slots.items():
            if not slot.occupied:
                return sid
        return None

    def vehicle_entry(self, reg_no: str, vtype: str = 'car', vip: bool = False) -> Optional[int]:
        sid = self.find_next_free_slot(vip_preference=vip)
        if sid is None:
            return None
        now = datetime.now().isoformat()
        vehicle = Vehicle(reg_no=reg_no, vtype=vtype, vip=vip, entry_time=now)
        slot = self.slots[sid]
        slot.occupied = True
        slot.vehicle = vehicle
        self.save_state()
        return sid

    def find_vehicle_slot(self, reg_no: str) -> Optional[int]:
        for sid, slot in self.slots.items():
            if slot.occupied and slot.vehicle and slot.vehicle.reg_no == reg_no:
                return sid
        return None

    def compute_parking_minutes(self, entry_iso: str, exit_dt: datetime) -> int:
        entry_dt = datetime.fromisoformat(entry_iso)
        delta = exit_dt - entry_dt
        minutes = int(delta.total_seconds() / 60)
        # apply rounding up to rounding_minutes
        r = self.billing.rounding_minutes
        if r > 1 and minutes % r != 0:
            minutes = minutes + (r - (minutes % r))
        return max(0, minutes)

    def vehicle_exit(self, reg_no: str, exit_time: Optional[datetime] = None) -> Optional[Dict]:
        sid = self.find_vehicle_slot(reg_no)
        if sid is None:
            return None
        slot = self.slots[sid]
        exit_time = exit_time or datetime.now()
        parked_minutes = self.compute_parking_minutes(slot.vehicle.entry_time, exit_time)
        fee = self.billing.calculate_fee(parked_minutes, slot.vehicle.vtype)
        record = {
            'reg_no': slot.vehicle.reg_no,
            'vtype': slot.vehicle.vtype,
            'vip': slot.vehicle.vip,
            'slot_id': sid,
            'entry_time': slot.vehicle.entry_time,
            'exit_time': exit_time.isoformat(),
            'parked_minutes': parked_minutes,
            'fee': fee
        }
        # free slot
        slot.occupied = False
        slot.vehicle = None
        self.daily_revenue.append(record)
        self.save_state()
        return record

    def current_status(self) -> Dict:
        occupied = sum(1 for s in self.slots.values() if s.occupied)
        free = self.total_slots - occupied
        return {
            'total_slots': self.total_slots,
            'occupied': occupied,
            'free': free
        }

    def daily_summary(self) -> Dict:
        total = sum(r['fee'] for r in self.daily_revenue)
        vehicles = len(self.daily_revenue)
        avg = round(total / vehicles, 2) if vehicles else 0.0
        by_type = {}
        for r in self.daily_revenue:
            by_type.setdefault(r['vtype'], {'count': 0, 'revenue': 0.0})
            by_type[r['vtype']]['count'] += 1
            by_type[r['vtype']]['revenue'] += r['fee']
        return {
            'date': datetime.now().date().isoformat(),
            'total_revenue': round(total, 2),
            'vehicles': vehicles,
            'average_fee': avg,
            'by_type': by_type
        }

    def export_revenue_csv(self, filename: str = REVENUE_CSV):
        fields = ['reg_no', 'vtype', 'vip', 'slot_id', 'entry_time', 'exit_time', 'parked_minutes', 'fee']
        with open(filename, 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for r in self.daily_revenue:
                w.writerow(r)
        return filename

    def export_revenue_pdf(self, filename: str = None):
        if not PDF_AVAILABLE:
            raise RuntimeError('PDF export requires reportlab. Install with pip install reportlab')
        filename = filename or f"daily_revenue_{datetime.now().date().isoformat()}.pdf"
        c = canvas.Canvas(filename, pagesize=letter)
        width, height = letter
        y = height - 40
        c.setFont('Helvetica-Bold', 14)
        c.drawString(40, y, f"Daily Revenue Report - {datetime.now().date().isoformat()}")
        y -= 30
        c.setFont('Helvetica', 10)
        summary = self.daily_summary()
        c.drawString(40, y, f"Total vehicles: {summary['vehicles']}")
        y -= 15
        c.drawString(40, y, f"Total revenue: {summary['total_revenue']}")
        y -= 25
        # table header
        headers = ['Reg No', 'Type', 'VIP', 'Slot', 'Entry', 'Exit', 'Minutes', 'Fee']
        x_positions = [40, 100, 150, 190, 230, 360, 480, 540]
        c.setFont('Helvetica-Bold', 9)
        for h, x in zip(headers, x_positions):
            c.drawString(x, y, h)
        y -= 12
        c.setFont('Helvetica', 8)
        for r in self.daily_revenue:
            if y < 60:
                c.showPage()
                y = height - 40
            vals = [r['reg_no'], r['vtype'], str(r['vip']), str(r['slot_id']), r['entry_time'][:19], r['exit_time'][:19], str(r['parked_minutes']), str(r['fee'])]
            for v, x in zip(vals, x_positions):
                c.drawString(x, y, v[:30])
            y -= 12
        c.save()
        return filename


# CLI helper functions

def colored(text: str, color: str) -> str:
    if not COLOR:
        return text
    return getattr(Fore, color.upper(), '') + text + Style.RESET_ALL


def print_status(lot: ParkingLot):
    s = lot.current_status()
    print(colored(f"Total slots: {s['total_slots']}", 'cyan'))
    print(colored(f"Occupied: {s['occupied']}", 'yellow'))
    print(colored(f"Free: {s['free']}", 'green'))


def input_nonempty(prompt: str) -> str:
    while True:
        v = input(prompt).strip()
        if v:
            return v
        print(colored('Input cannot be empty', 'red'))


def main_menu(lot: ParkingLot):
    MENU = """
Smart Parking Lot Management - Menu
1. Vehicle entry
2. Vehicle exit
3. Show current status
4. Show daily summary
5. Export daily summary CSV
6. Export daily summary PDF (optional)
7. Toggle VIP reservation for a slot
8. Reset daily revenue
9. Quit
"""
    while True:
        print(MENU)
        choice = input('Choose an option (1-9): ').strip()
        if choice == '1':
            reg = input_nonempty('Enter vehicle registration number: ')
            vtype = input('Enter vehicle type [car/bike/ev/heavy] (default car): ').strip().lower() or 'car'
            vip_in = input('VIP? (y/N): ').strip().lower()
            vip = vip_in == 'y'
            sid = lot.vehicle_entry(reg, vtype=vtype, vip=vip)
            if sid:
                print(colored(f'Allocated slot: {sid}', 'green'))
            else:
                print(colored('No free slots available', 'red'))
        elif choice == '2':
            reg = input_nonempty('Enter vehicle registration number to exit: ')
            rec = lot.vehicle_exit(reg)
            if not rec:
                print(colored('Vehicle not found in the lot', 'red'))
            else:
                print(colored(f"Vehicle {rec['reg_no']} exited from slot {rec['slot_id']}", 'yellow'))
                print(colored(f"Parked minutes: {rec['parked_minutes']}, Fee: {rec['fee']}", 'cyan'))
        elif choice == '3':
            print_status(lot)
        elif choice == '4':
            s = lot.daily_summary()
            print(colored(f"Date: {s['date']}", 'blue'))
            print(colored(f"Total revenue: {s['total_revenue']}", 'green'))
            print(colored(f"Total vehicles: {s['vehicles']}", 'yellow'))
            print(colored(f"Average fee: {s['average_fee']}", 'cyan'))
            print('Breakdown by vehicle type:')
            for t, info in s['by_type'].items():
                print(f"  {t}: count={info['count']}, revenue={round(info['revenue'],2)}")
        elif choice == '5':
            fn = lot.export_revenue_csv()
            print(colored(f'Exported CSV: {fn}', 'green'))
        elif choice == '6':
            try:
                fn = lot.export_revenue_pdf()
                print(colored(f'Exported PDF: {fn}', 'green'))
            except Exception as e:
                print(colored('PDF export failed: ' + str(e), 'red'))
        elif choice == '7':
            sid = int(input_nonempty('Enter slot id to toggle VIP reservation: '))
            slot = lot.slots.get(sid)
            if not slot:
                print(colored('Slot not found', 'red'))
            else:
                slot.reserved_for_vip = not slot.reserved_for_vip
                lot.save_state()
                print(colored(f"Slot {sid} VIP reservation set to {slot.reserved_for_vip}", 'green'))
        elif choice == '8':
            confirm = input('Are you sure you want to clear daily revenue? (y/N): ').strip().lower()
            if confirm == 'y':
                lot.daily_revenue = []
                lot.save_state()
                print(colored('Daily revenue reset', 'green'))
        elif choice == '9':
            print(colored('Goodbye!', 'blue'))
            break
        else:
            print(colored('Invalid choice', 'red'))


if __name__ == '__main__':
    # Simple startup
    print(colored('Starting Smart Parking Lot Management System', 'magenta'))
    # You can tweak initial sizes and billing here
    policy = BillingPolicy(base_hours=2.0, base_price=50.0, per_hour_after=25.0, rounding_minutes=15)
    lot = ParkingLot(total_slots=30, vip_slots=3, billing_policy=policy)
    main_menu(lot)
=======
"""
Smart Parking Lot Management System
File: smart_parking.py

Features implemented:
- Slot allocation (first available or VIP priority)
- Time tracking using datetime
- Billing engine with variable pricing:
    * Configurable base fixed window (e.g., first 2 hours fixed charge)
    * Afterwards per-hour (rounded up to next minute/hour as configured)
    * Vehicle-type pricing multipliers (bike/car/ev/heavy)
- Vehicle exit processing and revenue update
- Daily revenue report (printed & exportable as CSV and optional PDF)
- CLI menu with color-coded output (uses colorama if available)
- Data persistence for slots & daily revenue using JSON file (simple)

Dependencies (optional):
- colorama (for colored CLI): pip install colorama
- reportlab (for PDF export): pip install reportlab

Run: python smart_parking.py

This implementation is designed to be readable and easy to extend.
"""

from __future__ import annotations
import json
import csv
import math
from datetime import datetime, timedelta
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, List
import os

# Optional dependencies
try:
    from colorama import init as _colorama_init, Fore, Style
    _colorama_init(autoreset=True)
    COLOR = True
except Exception:
    COLOR = False
    class Fore:
        RED = ""
        GREEN = ""
        YELLOW = ""
        BLUE = ""
        CYAN = ""
        MAGENTA = ""
    class Style:
        RESET_ALL = ""

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    PDF_AVAILABLE = True
except Exception:
    PDF_AVAILABLE = False

STORAGE_FILE = "parking_state.json"
REVENUE_CSV = "daily_revenue.csv"

@dataclass
class Vehicle:
    reg_no: str
    vtype: str  # bike, car, ev, heavy
    vip: bool = False
    entry_time: Optional[str] = None  # ISO format

    def entry_dt(self) -> Optional[datetime]:
        return datetime.fromisoformat(self.entry_time) if self.entry_time else None

@dataclass
class Slot:
    slot_id: int
    occupied: bool = False
    vehicle: Optional[Vehicle] = None
    reserved_for_vip: bool = False

@dataclass
class BillingPolicy:
    base_hours: float = 2.0
    base_price: float = 30.0  # fixed price for base_hours
    per_hour_after: float = 20.0  # per hour after base
    rounding_minutes: int = 15  # round up to nearest X minutes for billing
    vehicle_type_multiplier: Dict[str, float] = field(default_factory=lambda: {
        'bike': 0.5,
        'car': 1.0,
        'ev': 1.1,
        'heavy': 1.5,
    })

    def calculate_fee(self, parked_minutes: int, vtype: str) -> float:
        # convert minutes to hours float
        hours = parked_minutes / 60.0
        multiplier = self.vehicle_type_multiplier.get(vtype, 1.0)
        if hours <= self.base_hours:
            amount = self.base_price
        else:
            extra_hours = hours - self.base_hours
            amount = self.base_price + math.ceil(extra_hours) * self.per_hour_after
        return round(amount * multiplier, 2)

class ParkingLot:
    def __init__(self, total_slots: int = 50, vip_slots: int = 5, billing_policy: BillingPolicy = None):
        self.total_slots = total_slots
        self.billing = billing_policy if billing_policy else BillingPolicy()
        self.slots: Dict[int, Slot] = {i: Slot(slot_id=i) for i in range(1, total_slots + 1)}
        # reserve last N slots as VIP by default
        for i in range(total_slots - vip_slots + 1, total_slots + 1):
            if i in self.slots:
                self.slots[i].reserved_for_vip = True
        self.daily_revenue: List[Dict] = []
        self.load_state()

    def save_state(self):
        data = {
            'slots': {sid: {
                'occupied': slot.occupied,
                'reserved_for_vip': slot.reserved_for_vip,
                'vehicle': asdict(slot.vehicle) if slot.vehicle else None
            } for sid, slot in self.slots.items()},
            'daily_revenue': self.daily_revenue
        }
        with open(STORAGE_FILE, 'w') as f:
            json.dump(data, f, indent=2)

    def load_state(self):
        if not os.path.exists(STORAGE_FILE):
            return
        try:
            with open(STORAGE_FILE, 'r') as f:
                data = json.load(f)
            for sid, info in data.get('slots', {}).items():
                sid_i = int(sid)
                slot = self.slots.get(sid_i)
                if not slot:
                    continue
                slot.occupied = info.get('occupied', False)
                slot.reserved_for_vip = info.get('reserved_for_vip', slot.reserved_for_vip)
                v = info.get('vehicle')
                slot.vehicle = Vehicle(**v) if v else None
            self.daily_revenue = data.get('daily_revenue', [])
        except Exception as e:
            print((Fore.YELLOW + "Warning: failed to load state:") if COLOR else "Warning:", e)

    def find_next_free_slot(self, vip_preference: bool = False) -> Optional[int]:
        # If vip_preference, try reserved VIP slots first
        if vip_preference:
            for sid, slot in self.slots.items():
                if slot.reserved_for_vip and not slot.occupied:
                    return sid
        # Normal allocation: lowest-numbered unoccupied non-VIP, but can allocate VIP if nothing else
        for sid, slot in self.slots.items():
            if not slot.occupied and not slot.reserved_for_vip:
                return sid
        # fallback: any free slot
        for sid, slot in self.slots.items():
            if not slot.occupied:
                return sid
        return None

    def vehicle_entry(self, reg_no: str, vtype: str = 'car', vip: bool = False) -> Optional[int]:
        sid = self.find_next_free_slot(vip_preference=vip)
        if sid is None:
            return None
        now = datetime.now().isoformat()
        vehicle = Vehicle(reg_no=reg_no, vtype=vtype, vip=vip, entry_time=now)
        slot = self.slots[sid]
        slot.occupied = True
        slot.vehicle = vehicle
        self.save_state()
        return sid

    def find_vehicle_slot(self, reg_no: str) -> Optional[int]:
        for sid, slot in self.slots.items():
            if slot.occupied and slot.vehicle and slot.vehicle.reg_no == reg_no:
                return sid
        return None

    def compute_parking_minutes(self, entry_iso: str, exit_dt: datetime) -> int:
        entry_dt = datetime.fromisoformat(entry_iso)
        delta = exit_dt - entry_dt
        minutes = int(delta.total_seconds() / 60)
        # apply rounding up to rounding_minutes
        r = self.billing.rounding_minutes
        if r > 1 and minutes % r != 0:
            minutes = minutes + (r - (minutes % r))
        return max(0, minutes)

    def vehicle_exit(self, reg_no: str, exit_time: Optional[datetime] = None) -> Optional[Dict]:
        sid = self.find_vehicle_slot(reg_no)
        if sid is None:
            return None
        slot = self.slots[sid]
        exit_time = exit_time or datetime.now()
        parked_minutes = self.compute_parking_minutes(slot.vehicle.entry_time, exit_time)
        fee = self.billing.calculate_fee(parked_minutes, slot.vehicle.vtype)
        record = {
            'reg_no': slot.vehicle.reg_no,
            'vtype': slot.vehicle.vtype,
            'vip': slot.vehicle.vip,
            'slot_id': sid,
            'entry_time': slot.vehicle.entry_time,
            'exit_time': exit_time.isoformat(),
            'parked_minutes': parked_minutes,
            'fee': fee
        }
        # free slot
        slot.occupied = False
        slot.vehicle = None
        self.daily_revenue.append(record)
        self.save_state()
        return record

    def current_status(self) -> Dict:
        occupied = sum(1 for s in self.slots.values() if s.occupied)
        free = self.total_slots - occupied
        return {
            'total_slots': self.total_slots,
            'occupied': occupied,
            'free': free
        }

    def daily_summary(self) -> Dict:
        total = sum(r['fee'] for r in self.daily_revenue)
        vehicles = len(self.daily_revenue)
        avg = round(total / vehicles, 2) if vehicles else 0.0
        by_type = {}
        for r in self.daily_revenue:
            by_type.setdefault(r['vtype'], {'count': 0, 'revenue': 0.0})
            by_type[r['vtype']]['count'] += 1
            by_type[r['vtype']]['revenue'] += r['fee']
        return {
            'date': datetime.now().date().isoformat(),
            'total_revenue': round(total, 2),
            'vehicles': vehicles,
            'average_fee': avg,
            'by_type': by_type
        }

    def export_revenue_csv(self, filename: str = REVENUE_CSV):
        fields = ['reg_no', 'vtype', 'vip', 'slot_id', 'entry_time', 'exit_time', 'parked_minutes', 'fee']
        with open(filename, 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for r in self.daily_revenue:
                w.writerow(r)
        return filename

    def export_revenue_pdf(self, filename: str = None):
        if not PDF_AVAILABLE:
            raise RuntimeError('PDF export requires reportlab. Install with pip install reportlab')
        filename = filename or f"daily_revenue_{datetime.now().date().isoformat()}.pdf"
        c = canvas.Canvas(filename, pagesize=letter)
        width, height = letter
        y = height - 40
        c.setFont('Helvetica-Bold', 14)
        c.drawString(40, y, f"Daily Revenue Report - {datetime.now().date().isoformat()}")
        y -= 30
        c.setFont('Helvetica', 10)
        summary = self.daily_summary()
        c.drawString(40, y, f"Total vehicles: {summary['vehicles']}")
        y -= 15
        c.drawString(40, y, f"Total revenue: {summary['total_revenue']}")
        y -= 25
        # table header
        headers = ['Reg No', 'Type', 'VIP', 'Slot', 'Entry', 'Exit', 'Minutes', 'Fee']
        x_positions = [40, 100, 150, 190, 230, 360, 480, 540]
        c.setFont('Helvetica-Bold', 9)
        for h, x in zip(headers, x_positions):
            c.drawString(x, y, h)
        y -= 12
        c.setFont('Helvetica', 8)
        for r in self.daily_revenue:
            if y < 60:
                c.showPage()
                y = height - 40
            vals = [r['reg_no'], r['vtype'], str(r['vip']), str(r['slot_id']), r['entry_time'][:19], r['exit_time'][:19], str(r['parked_minutes']), str(r['fee'])]
            for v, x in zip(vals, x_positions):
                c.drawString(x, y, v[:30])
            y -= 12
        c.save()
        return filename


# CLI helper functions

def colored(text: str, color: str) -> str:
    if not COLOR:
        return text
    return getattr(Fore, color.upper(), '') + text + Style.RESET_ALL


def print_status(lot: ParkingLot):
    s = lot.current_status()
    print(colored(f"Total slots: {s['total_slots']}", 'cyan'))
    print(colored(f"Occupied: {s['occupied']}", 'yellow'))
    print(colored(f"Free: {s['free']}", 'green'))


def input_nonempty(prompt: str) -> str:
    while True:
        v = input(prompt).strip()
        if v:
            return v
        print(colored('Input cannot be empty', 'red'))


def main_menu(lot: ParkingLot):
    MENU = """
Smart Parking Lot Management - Menu
1. Vehicle entry
2. Vehicle exit
3. Show current status
4. Show daily summary
5. Export daily summary CSV
6. Export daily summary PDF (optional)
7. Toggle VIP reservation for a slot
8. Reset daily revenue
9. Quit
"""
    while True:
        print(MENU)
        choice = input('Choose an option (1-9): ').strip()
        if choice == '1':
            reg = input_nonempty('Enter vehicle registration number: ')
            vtype = input('Enter vehicle type [car/bike/ev/heavy] (default car): ').strip().lower() or 'car'
            vip_in = input('VIP? (y/N): ').strip().lower()
            vip = vip_in == 'y'
            sid = lot.vehicle_entry(reg, vtype=vtype, vip=vip)
            if sid:
                print(colored(f'Allocated slot: {sid}', 'green'))
            else:
                print(colored('No free slots available', 'red'))
        elif choice == '2':
            reg = input_nonempty('Enter vehicle registration number to exit: ')
            rec = lot.vehicle_exit(reg)
            if not rec:
                print(colored('Vehicle not found in the lot', 'red'))
            else:
                print(colored(f"Vehicle {rec['reg_no']} exited from slot {rec['slot_id']}", 'yellow'))
                print(colored(f"Parked minutes: {rec['parked_minutes']}, Fee: {rec['fee']}", 'cyan'))
        elif choice == '3':
            print_status(lot)
        elif choice == '4':
            s = lot.daily_summary()
            print(colored(f"Date: {s['date']}", 'blue'))
            print(colored(f"Total revenue: {s['total_revenue']}", 'green'))
            print(colored(f"Total vehicles: {s['vehicles']}", 'yellow'))
            print(colored(f"Average fee: {s['average_fee']}", 'cyan'))
            print('Breakdown by vehicle type:')
            for t, info in s['by_type'].items():
                print(f"  {t}: count={info['count']}, revenue={round(info['revenue'],2)}")
        elif choice == '5':
            fn = lot.export_revenue_csv()
            print(colored(f'Exported CSV: {fn}', 'green'))
        elif choice == '6':
            try:
                fn = lot.export_revenue_pdf()
                print(colored(f'Exported PDF: {fn}', 'green'))
            except Exception as e:
                print(colored('PDF export failed: ' + str(e), 'red'))
        elif choice == '7':
            sid = int(input_nonempty('Enter slot id to toggle VIP reservation: '))
            slot = lot.slots.get(sid)
            if not slot:
                print(colored('Slot not found', 'red'))
            else:
                slot.reserved_for_vip = not slot.reserved_for_vip
                lot.save_state()
                print(colored(f"Slot {sid} VIP reservation set to {slot.reserved_for_vip}", 'green'))
        elif choice == '8':
            confirm = input('Are you sure you want to clear daily revenue? (y/N): ').strip().lower()
            if confirm == 'y':
                lot.daily_revenue = []
                lot.save_state()
                print(colored('Daily revenue reset', 'green'))
        elif choice == '9':
            print(colored('Goodbye!', 'blue'))
            break
        else:
            print(colored('Invalid choice', 'red'))


if __name__ == '__main__':
    # Simple startup
    print(colored('Starting Smart Parking Lot Management System', 'magenta'))
    # You can tweak initial sizes and billing here
    policy = BillingPolicy(base_hours=2.0, base_price=50.0, per_hour_after=25.0, rounding_minutes=15)
    lot = ParkingLot(total_slots=30, vip_slots=3, billing_policy=policy)
    main_menu(lot)
>>>>>>> a86b85e0081dbfad3e64113554f042e32202f899
