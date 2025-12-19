
from fastapi import (
    FastAPI, UploadFile, File, Form, HTTPException,
    Request, Query, Body, APIRouter
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import os, shutil, subprocess, cv2, re
from datetime import datetime
import psycopg2
import time
from psycopg2.extras import RealDictCursor
from attendance_db_postgres import DB_CONFIG
from datetime import datetime, timedelta
from fastapi import APIRouter, Body, HTTPException
import os
import time 
import shutil
from fastapi import FastAPI, Query, HTTPException
import psycopg2
from datetime import datetime
from psycopg2.extras import RealDictCursor
import calendar
from fastapi import Query
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor
from collections import defaultdict
from fastapi import Query
from datetime import datetime, date as dt_date, timedelta
import calendar
import psycopg2
from psycopg2.extras import RealDictCursor
from collections import defaultdict



#  PostgreSQL Database Functions
from attendance_db_postgres import (
    log_attendance,
    init_db,
    init_summary_table,
    save_daily_summary,
    get_daily_summary,
)

app = FastAPI(title="Face Attendance Server")

#  Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


#  Initialize PostgreSQL tables
init_db()
init_summary_table()

# Hardcoded login
@app.post("/api/login")
def login(username: str = Form(...), password: str = Form(...)):
    if username == "admin" and password == "P@rt2jk2":
        return {"token": "valid_token"}
    raise HTTPException(status_code=401, detail="Invalid username or password")


# Track running processes
running_processes = {}

@app.post("/api/start")
def start_main_process():
    if "main" not in running_processes:
        p = subprocess.Popen(["python3", "main.py"])
        running_processes["main"] = p
        return {"status": "main started"}
    return {"status": "main already running"}

@app.post("/api/stop")
def stop_all():
    for proc in running_processes.values():
        proc.terminate()
    running_processes.clear()
    return {"status": "stopped"}

@app.get("/api/status")
def get_status():
    return {key: True for key in running_processes}


# 👥 Employee Management
@app.post("/api/add-employee")
async def add_employee(name: str = Form(...), emp_id: str = Form(...), photo: UploadFile = File(...)):
    folder_name = f"{name}_{emp_id}"
    folder_path = os.path.join("known_faces", folder_name)
    os.makedirs(folder_path, exist_ok=True)

    save_path = os.path.join(folder_path, photo.filename)
    with open(save_path, "wb") as buffer:
        shutil.copyfileobj(photo.file, buffer)

    return {"status": "success", "message": f"Employee {name} ({emp_id}) added."}



@app.get("/api/employees")
def get_employees():
    base_url = "http://10.8.21.51:8000/known_faces"
    employees = []

    if not os.path.exists("known_faces"):
        return {"employees": []}

    for folder in os.listdir("known_faces"):
        parts = folder.split("_")
        if len(parts) == 2:
            name, emp_id = parts
            folder_path = os.path.join("known_faces", folder)

            # Get only valid image files (skip auto_ and .npy files)
            files = [
                f for f in os.listdir(folder_path)
                if f.lower().endswith((".jpg", ".jpeg", ".png"))
                and not f.lower().startswith("auto_")
                and not f.lower().endswith(".npy")
            ]

            if files:
                img_url = f"{base_url}/{folder}/{files[0]}"
                employees.append({
                    "name": name,
                    "emp_id": emp_id,
                    "image_url": img_url
                })

    return {"employees": employees}



@app.delete("/api/delete-employee/{emp_folder}")
def delete_employee(emp_folder: str):
    path = os.path.join("known_faces", emp_folder)
    if os.path.isdir(path):
        shutil.rmtree(path)
        return {"status": "deleted"}
    raise HTTPException(status_code=404, detail="Employee not found")


@app.put("/api/edit-employee/{old_folder}")
def edit_employee(old_folder: str, new_name: str = Form(...), new_id: str = Form(...)):
    old_path = os.path.join("known_faces", old_folder)
    new_folder = f"{new_name}_{new_id}"
    new_path = os.path.join("known_faces", new_folder)

    if not os.path.exists(old_path):
        raise HTTPException(status_code=404, detail="Employee not found")

    os.rename(old_path, new_path)
    return {"status": "updated"}




@app.get("/api/known-count")
def known_count():
    path = "known_faces"
    if not os.path.exists(path):
        return {"count": 0}
    return {"count": len([f for f in os.listdir(path) if os.path.isdir(os.path.join(path, f))])}



@app.get("/api/logs/all")
def get_logs():
    """
    Fetch ALL logs without pagination.
    Returns:
    {
        "total": int,
        "logs": [...],
        "collective": [...]
    }
    """
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()

        #  Fetch ALL logs
        cursor.execute(
            """
            SELECT emp_id, name, date, time, camera
            FROM attendance_logs
            ORDER BY date DESC, time DESC
            """
        )
        rows = cursor.fetchall()

        logs = [
            {
                "emp_id": r[0],
                "name": r[1],
                "date": str(r[2]),
                "time": str(r[3]),
                "camera": r[4]
            }
            for r in rows
        ]

        #  Total count
        total = len(logs)

        #  Collective Summary (Grouped Data)
        cursor.execute(
            """
            SELECT 
                emp_id,
                name,
                COUNT(*) AS total_logs,
                MIN(date) AS first_seen,
                MAX(date) AS last_seen,
                ARRAY_AGG(DISTINCT camera) AS cameras
            FROM attendance_logs
            GROUP BY emp_id, name
            ORDER BY name ASC;
            """
        )
        grouped_rows = cursor.fetchall()

        collective = [
            {
                "emp_id": r[0],
                "name": r[1],
                "total_logs": r[2],
                "first_seen": str(r[3]),
                "last_seen": str(r[4]),
                "cameras": r[5],
            }
            for r in grouped_rows
        ]

        return {
            "total": total,
            "logs": logs,
            "collective": collective
        }

    except Exception as e:
        print("Error fetching logs: - fastapi_server.py:252", e)
        return {"total": 0, "logs": [], "collective": []}

    finally:
        if conn:
            conn.close()


@app.get("/api/logs")
def get_logs(
    emp_id: str = Query(None),
    limit: int = Query(100, ge=1),
    offset: int = Query(0, ge=0)
):
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()

        # Filter by emp_id if provided
        if emp_id:
            cursor.execute("SELECT COUNT(*) FROM attendance_logs WHERE emp_id=%s", (emp_id,))
            total = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT emp_id, name, date, time, camera
                FROM attendance_logs
                WHERE emp_id=%s
                ORDER BY date DESC, time DESC
                LIMIT %s OFFSET %s
                """,
                (emp_id, limit, offset)
            )
        else:
            cursor.execute("SELECT COUNT(*) FROM attendance_logs")
            total = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT emp_id, name, date, time, camera
                FROM attendance_logs
                ORDER BY date DESC, time DESC
                LIMIT %s OFFSET %s
                """,
                (limit, offset)
            )

        rows = cursor.fetchall()
        logs = [
            {"emp_id": r[0], "name": r[1], "date": str(r[2]), "time": str(r[3]), "camera": r[4]}
            for r in rows
        ]

        return {"total": total, "logs": logs}

    except Exception as e:
        print(e)
        return {"total": 0, "logs": []}
    finally:
        if conn:
            conn.close()


@app.get("/api/logs/present-today")
def is_present_today(emp_id: str = Query(...)):
    """
    Returns whether the given employee is present today.
    Only requires emp_id.
    """
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()

        # Check if the employee has any log for today
        cursor.execute(
            "SELECT COUNT(*) FROM attendance_logs WHERE emp_id=%s AND date = CURRENT_DATE",
            (emp_id,)
        )
        total = cursor.fetchone()[0]

        # If total > 0, employee is present
        return {"emp_id": emp_id, "present": total > 0}

    except Exception as e:
        print("Error fetching attendance:", e)
        return {"emp_id": emp_id, "present": False}
    finally:
        if conn:
            conn.close()
       
       

@app.get("/api/employee-entries-with-photos")
def get_employee_entries_with_photos(
    emp_id: str = Query(..., description="Employee ID is required"),
    type: str = Query("all", enum=["all", "entry", "exit"]),
    date: str = Query(None, description="Optional YYYY-MM-DD")
):
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        # ---------------------------------------
        # Build SQL Query
        # ---------------------------------------
        query = """
            SELECT emp_id, name, date, time, camera
            FROM attendance_logs
            WHERE emp_id = %s
        """
        params = [emp_id]

        # Optional date filter
        if date:
            query += " AND date = %s"
            params.append(date)

        # entry / exit filter
        if type != "all":
            query += " AND LOWER(camera) = %s"
            params.append(type.lower())

        # SORT: latest date first, earliest time first
        query += " ORDER BY date DESC, time ASC"

        cursor.execute(query, params)
        logs = cursor.fetchall()

        results = []

        # ---------------------------------------
        # Build response + photo path match
        # ---------------------------------------
        for log in logs:
            emp_name = log["name"]
            log_date = str(log["date"])   # YYYY-MM-DD
            log_time = str(log["time"])   # HH:MM:SS
            camera = log["camera"]        # Entry / Exit

            emp_folder = f"{emp_name}_{emp_id}"

            # Folder path (backend file system)
            photo_folder = os.path.join(
                "recognized_photos",
                log_date,
                emp_folder,
                camera
            )

            # Convert time for filename (HH-MM-SS)
            time_for_filename = log_time.replace(":", "-")

            exact_photo_url = None

            if os.path.exists(photo_folder):
                for file in os.listdir(photo_folder):

                    if not file.lower().endswith((".jpg", ".jpeg", ".png")):
                        continue

                    # Match HH-MM-SS in filename
                    if time_for_filename in file:
                        base_url = "http://10.8.21.51:8000"
                        exact_photo_url = (
                            f"{base_url}/recognized_photos/"
                            f"{log_date}/{emp_folder}/{camera}/{file}"
                        )
                        break

            results.append({
                "emp_id": emp_id,
                "name": emp_name,
                "date": log_date,
                "time": log_time,
                "camera": camera,
                "photo": exact_photo_url
            })

        return {
            "emp_id": emp_id,
            "filter": type,
            "total": len(results),
            "records": results
        }

    except Exception as e:
        print("ERROR: employee full history: - fastapi_server.py:441", e)
        raise HTTPException(status_code=500, detail="Failed to load employee history")

    finally:
        if conn:
            conn.close()




 


@app.get("/api/logs/aggregate-hours")
def get_aggregated_hours(
    emp_id: str = Query(None),
    date: str = Query(None),
    week_start: str = Query(None),
    month: str = Query(None),
    report_type: str = Query("weekly")
):

    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        now = datetime.now()
        today = now.date()

        def fmt(d):
            return d.strftime("%b-%d")

        ranges = []

        # ---------------------------
        # ✅ DAILY
        # ---------------------------
        if report_type == "daily":
            day = datetime.strptime(date, "%Y-%m-%d").date() if date else today
            ranges = [(day, day)]

        # ---------------------------
        # ✅ WEEKLY
        # ---------------------------
        elif report_type == "weekly":
            start = datetime.strptime(week_start, "%Y-%m-%d").date() if week_start else today
            start = start - timedelta(days=start.weekday())
            end = start + timedelta(days=6)
            ranges = [(start, end)]

        # ---------------------------
        # ✅ MONTHLY
        # ---------------------------
        elif report_type == "monthly":
            if month:
                year, mon = map(int, month.split("-"))
            else:
                year, mon = today.year, today.month

            first_day = dt_date(year, mon, 1)
            last_day = dt_date(year, mon, calendar.monthrange(year, mon)[1])
            ranges = [(first_day, last_day)]

        else:
            return {"range_count": 0, "data": []}

        final_output = []

        # ===========================
        # 🔁 MAIN RANGE LOOP
        # ===========================
        for start, end in ranges:

            query = """
                SELECT emp_id, name, DATE(date) as date, time, camera
                FROM attendance_logs
                WHERE DATE(date) BETWEEN %s AND %s
            """
            params = [start, end]

            if emp_id:
                query += " AND emp_id=%s"
                params.append(emp_id)

            cursor.execute(query, tuple(params))
            logs = cursor.fetchall()

            emp_group = defaultdict(list)
            for log in logs:
                emp_group[log["emp_id"]].append(log)

            range_users = []

            # ===========================
            # 🔁 EMPLOYEE LOOP
            # ===========================
            for e_id, emp_logs in emp_group.items():

                name = emp_logs[0]["name"]
                logs_by_date = defaultdict(list)

                for lg in emp_logs:
                    logs_by_date[str(lg["date"])].append(lg)

                total_seconds = 0
                daily_records = []

                # ===========================
                # 🔁 DAILY LOOP
                # ===========================
                for date_key, day_logs in logs_by_date.items():

                    sorted_logs = sorted(day_logs, key=lambda x: x["time"])
                    state = "outside"
                    last_entry = None
                    day_seconds = 0

                    first_entry_time = None
                    last_event_time = None
                    last_event_type = None

                    for lg in sorted_logs:
                        cam = lg["camera"].lower()
                        time_str = str(lg["time"])

                        h, m, s = map(int, time_str.split(":"))
                        t = h * 3600 + m * 60 + s

                        # ✅ FIRST ENTRY
                        if cam == "entry" and not first_entry_time:
                            first_entry_time = time_str

                        # ✅ LAST EVENT
                        last_event_time = time_str
                        last_event_type = cam

                        if cam == "entry" and state == "outside":
                            last_entry = t
                            state = "inside"

                        elif cam == "exit" and state == "inside":
                            day_seconds += t - last_entry
                            last_entry = None
                            state = "outside"

                    # ✅ LIVE RUNNING TIME IF STILL INSIDE
                    if state == "inside" and last_entry and date_key == str(today):
                        now_sec = now.hour * 3600 + now.minute * 60 + now.second
                        day_seconds += max(0, now_sec - last_entry)

                    total_seconds += day_seconds

                    hours = day_seconds // 3600
                    mins = (day_seconds % 3600) // 60

                    # ✅ DAILY STATUS
                    daily_status = "outside"
                    if last_event_type == "entry":
                        daily_status = "inside"

                    daily_records.append({
                        "date": date_key,
                        "working_hours": f"{hours}h {mins}m",
                        "status": daily_status,
                        "first_entry": first_entry_time,
                        "last_event": last_event_time,
                        "last_event_type": last_event_type
                    })

                range_users.append({
                    "emp_id": e_id,
                    "name": name,
                    "total": f"{total_seconds // 3600}h {(total_seconds % 3600) // 60}m",
                    "daily_hours": daily_records
                })

            final_output.append({
                "range_start": fmt(start),
                "range_end": fmt(end),
                "employees": range_users
            })

        return {
            "range_count": len(final_output),
            "data": final_output
        }

    except Exception as e:
        print("API ERROR: - fastapi_server.py:630", e)
        return {"error": str(e)}

    finally:
        if conn:
            conn.close()





@app.get("/api/logs/aggregate-hours1")
def get_aggregated_hours(
    emp_id: str = Query(None),
    date: str = Query(None),
    week_start: str = Query(None),
    month: str = Query(None),
    report_type: str = Query("weekly")
):

    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        now = datetime.now()
        today = now.date()

        def fmt(d):
            return d.strftime("%b-%d")

        ranges = []

        # ----------------------------------------------------
        # 📌 DAILY REPORT
        # ----------------------------------------------------
        if report_type == "daily":
            selected_day = (
                datetime.strptime(date, "%Y-%m-%d").date()
                if date else today
            )
            ranges = [(selected_day, selected_day)]

        # ----------------------------------------------------
        # 📌 WEEKLY REPORT (Exclude Today)
        # ----------------------------------------------------
        elif report_type == "weekly":
            start_day = (
                datetime.strptime(week_start, "%Y-%m-%d").date()
                if week_start else today
            )

            # Monday of that week
            start = start_day - timedelta(days=start_day.weekday())

            # Sunday of that week
            end = start + timedelta(days=6)

            # ❌ Exclude Today
            if end >= today:
                end = today - timedelta(days=1)

            ranges = [(start, end)]

        # ----------------------------------------------------
        # 📌 MONTHLY REPORT (Exclude Today)
        # ----------------------------------------------------
        elif report_type == "monthly":
            if month:
                year, mon = map(int, month.split("-"))
            else:
                year, mon = today.year, today.month

            start = dt_date(year, mon, 1)
            end = dt_date(year, mon, calendar.monthrange(year, mon)[1])

            # ❌ Exclude Today
            if end >= today:
                end = today - timedelta(days=1)

            ranges = [(start, end)]

        else:
            return {"range_count": 0, "data": []}

        final_output = []

        # ====================================================
        # 🔁 MAIN RANGE PROCESS
        # ====================================================
        for start, end in ranges:

            query = """
                SELECT emp_id, name, DATE(date) AS date, time, camera
                FROM attendance_logs
                WHERE DATE(date) BETWEEN %s AND %s
            """
            params = [start, end]

            if emp_id:
                query += " AND emp_id=%s"
                params.append(emp_id)

            cursor.execute(query, tuple(params))
            logs = cursor.fetchall()

            # Group logs by employee
            emp_group = defaultdict(list)
            for log in logs:
                emp_group[log["emp_id"]].append(log)

            range_users = []

            # ====================================================
            # 🔁 EMPLOYEE PROCESS LOOP
            # ====================================================
            for e_id, emp_logs in emp_group.items():

                name = emp_logs[0]["name"]
                logs_by_date = defaultdict(list)

                for lg in emp_logs:
                    logs_by_date[str(lg["date"])].append(lg)

                total_seconds = 0
                daily_records = []

                # ====================================================
                # 🔁 DAILY PROCESS LOOP
                # ====================================================
                for date_key, day_logs in logs_by_date.items():

                    sorted_logs = sorted(day_logs, key=lambda x: x["time"])
                    state = "outside"
                    last_entry_sec = None
                    day_seconds = 0

                    first_entry = None
                    last_event = None
                    last_event_type = None

                    for lg in sorted_logs:
                        cam = lg["camera"].lower()
                        time_str = str(lg["time"])
                        h, m, s = map(int, time_str.split(":"))
                        t = h * 3600 + m * 60 + s

                        # First Entry
                        if cam == "entry" and not first_entry:
                            first_entry = time_str

                        # Last Event
                        last_event = time_str
                        last_event_type = cam

                        if cam == "entry" and state == "outside":
                            last_entry_sec = t
                            state = "inside"

                        elif cam == "exit" and state == "inside":
                            day_seconds += t - last_entry_sec
                            last_entry_sec = None
                            state = "outside"

                    # Live running time (only for today)
                    if state == "inside" and last_entry_sec and date_key == str(today):
                        now_sec = now.hour * 3600 + now.minute * 60 + now.second
                        if now_sec > last_entry_sec:
                            day_seconds += now_sec - last_entry_sec

                    total_seconds += day_seconds

                    hours = day_seconds // 3600
                    mins = (day_seconds % 3600) // 60

                    daily_status = "inside" if last_event_type == "entry" else "outside"

                    daily_records.append({
                        "date": date_key,
                        "working_hours": f"{hours}h {mins}m",
                        "status": daily_status,
                        "first_entry": first_entry,
                        "last_event": last_event,
                        "last_event_type": last_event_type
                    })

                # Employee Summary
                range_users.append({
                    "emp_id": e_id,
                    "name": name,
                    "total": f"{total_seconds // 3600}h {(total_seconds % 3600) // 60}m",
                    "daily_hours": sorted(daily_records, key=lambda x: x["date"])
                })

            final_output.append({
                "range_start": fmt(start),
                "range_end": fmt(end),
                "employees": range_users
            })

        return {
            "range_count": len(final_output),
            "data": final_output
        }

    except Exception as e:
        print("API ERROR: - fastapi_server.py:836", e)
        return {"error": str(e)}

    finally:
        if conn:
            conn.close()


@app.get("/api/logs/total-hours-entry-exit")
def get_total_hours(
    emp_id: str = Query(None),
    date: str = Query(None),
    week_start: str = Query(None),
    month: str = Query(None),
    report_type: str = Query("weekly")
):
    """
    Returns total hours per employee for daily, weekly, or monthly report.
    """
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        today = datetime.now().date()

        def fmt(d):
            return d.strftime("%b-%d")

        # -----------------------------
        # Determine date ranges
        # -----------------------------
        if report_type == "daily":
            selected_day = datetime.strptime(date, "%Y-%m-%d").date() if date else today
            ranges = [(selected_day, selected_day)]

        elif report_type == "weekly":
            start_day = datetime.strptime(week_start, "%Y-%m-%d").date() if week_start else today
            start = start_day - timedelta(days=start_day.weekday())
            end = start + timedelta(days=6)
            ranges = [(start, end)]

        elif report_type == "monthly":
            if month:
                year, mon = map(int, month.split("-"))
            else:
                year, mon = today.year, today.month
            start = dt_date(year, mon, 1)
            end = dt_date(year, mon, calendar.monthrange(year, mon)[1])
            ranges = [(start, end)]
        else:
            return {"range_count": 0, "data": []}

        final_output = []

        # -----------------------------
        # Process each range
        # -----------------------------
        for start, end in ranges:

            query = """
                SELECT emp_id, name, DATE(date) AS date, time, camera
                FROM attendance_logs
                WHERE DATE(date) BETWEEN %s AND %s
            """
            params = [start, end]

            if emp_id:
                query += " AND emp_id=%s"
                params.append(emp_id)

            cursor.execute(query, tuple(params))
            logs = cursor.fetchall()

            emp_group = defaultdict(list)
            for lg in logs:
                emp_group[lg["emp_id"]].append(lg)

            employees_out = []

            # -----------------------------
            # Process each employee
            # -----------------------------
            for e_id, emp_logs in emp_group.items():

                name = emp_logs[0]["name"]
                logs_by_date = defaultdict(list)
                for lg in emp_logs:
                    logs_by_date[str(lg["date"])].append(lg)

                daily_records = []
                total_seconds = 0

                # -----------------------------
                # Process each day
                # -----------------------------
                for date_key, day_logs in logs_by_date.items():
                    sorted_day = sorted(day_logs, key=lambda x: x["time"])

                    first_entry = None
                    last_event = None
                    last_event_type = None

                    for lg in sorted_day:
                        cam = lg["camera"].lower()
                        t_str = str(lg["time"])
                        if cam == "entry" and first_entry is None:
                            first_entry = t_str
                        last_event = t_str
                        last_event_type = cam

                    if not first_entry:
                        continue

                    # Compute seconds
                    h1, m1, s1 = map(int, first_entry.split(":"))
                    first_sec = h1 * 3600 + m1 * 60 + s1

                    if last_event_type == "exit":
                        h2, m2, s2 = map(int, last_event.split(":"))
                        end_sec = h2 * 3600 + m2 * 60 + s2
                    else:
                        if date_key == str(today):
                            now = datetime.now()
                            end_sec = now.hour * 3600 + now.minute * 60 + now.second
                        else:
                            h2, m2, s2 = map(int, last_event.split(":"))
                            end_sec = h2 * 3600 + m2 * 60 + s2

                    diff = max(0, end_sec - first_sec)
                    total_seconds += diff

                    daily_records.append({
                        "date": date_key,
                        "first_entry": first_entry,
                        "last_event": last_event,
                        "last_event_type": last_event_type,
                        "working_hours": f"{diff // 3600}h {(diff % 3600) // 60}m",
                    })

                employees_out.append({
                    "emp_id": e_id,
                    "name": name,
                    "total_hours": f"{total_seconds // 3600}h {(total_seconds % 3600) // 60}m",
                    "daily_hours": sorted(daily_records, key=lambda x: x["date"])
                })

            final_output.append({
                "range_start": fmt(start),
                "range_end": fmt(end),
                "employees": employees_out
            })

        return {"range_count": len(final_output), "data": final_output}

    except Exception as e:
        print("API ERROR: - fastapi_server.py:992", e)
        return {"error": str(e)}

    finally:
        if conn:
            conn.close()



# @app.get("/api/logs/total-hours-entry-exit")
# def get_total_hours(
#     emp_id: str = Query(None),
#     date: str = Query(None),
#     week_start: str = Query(None),
#     month: str = Query(None),
#     report_type: str = Query("weekly")
# ):
#     """
#     Returns total hours per employee for daily, weekly, or monthly report.
#     """
#     conn = None
#     try:
#         conn = psycopg2.connect(**DB_CONFIG)
#         cursor = conn.cursor(cursor_factory=RealDictCursor)

#         today = datetime.now().date()

#         def fmt(d):
#             return d.strftime("%b-%d")

#         # -------------------------------------------------
#         # DETERMINE DATE RANGE
#         # -------------------------------------------------
#         if report_type == "daily":
#             selected_day = datetime.strptime(date, "%Y-%m-%d").date() if date else today
#             ranges = [(selected_day, selected_day)]

#         elif report_type == "weekly":
#             start_day = datetime.strptime(week_start, "%Y-%m-%d").date() if week_start else today
#             start = start_day - timedelta(days=start_day.weekday())
#             end = start + timedelta(days=6)
#             ranges = [(start, end)]

#         elif report_type == "monthly":
#             if month:
#                 year, mon = map(int, month.split("-"))
#             else:
#                 year, mon = today.year, today.month
#             start = dt_date(year, mon, 1)
#             end = dt_date(year, mon, calendar.monthrange(year, mon)[1])
#             ranges = [(start, end)]
#         else:
#             return {"range_count": 0, "data": []}

#         final_output = []

#         # -------------------------------------------------
#         # PROCESS EACH RANGE
#         # -------------------------------------------------
#         for start, end in ranges:

#             query = """
#                 SELECT emp_id, name, DATE(date) AS date, time, camera
#                 FROM attendance_logs
#                 WHERE DATE(date) BETWEEN %s AND %s
#             """
#             params = [start, end]

#             if emp_id:
#                 query += " AND emp_id=%s"
#                 params.append(emp_id)

#             cursor.execute(query, tuple(params))
#             logs = cursor.fetchall()

#             # Group logs by emp_id
#             emp_group = defaultdict(list)
#             for lg in logs:
#                 emp_group[lg["emp_id"]].append(lg)

#             employees_out = []

#             # -------------------------------------------------
#             # PROCESS EACH EMPLOYEE
#             # -------------------------------------------------
#             for e_id, emp_logs in emp_group.items():

#                 name = emp_logs[0]["name"]
#                 logs_by_date = defaultdict(list)

#                 # -------------------------------------------------
#                 # Exclude TODAY for Weekly & Monthly
#                 # -------------------------------------------------
#                 for lg in emp_logs:

#                     if report_type in ["weekly", "monthly"]:
#                         if str(lg["date"]) == str(today):
#                             continue

#                     logs_by_date[str(lg["date"])].append(lg)

#                 daily_records = []
#                 total_seconds = 0

#                 # -------------------------------------------------
#                 # PROCESS EACH DAY
#                 # -------------------------------------------------
#                 for date_key, day_logs in logs_by_date.items():

#                     sorted_day = sorted(day_logs, key=lambda x: x["time"])

#                     first_entry = None
#                     last_event = None
#                     last_event_type = None

#                     for lg in sorted_day:
#                         cam = lg["camera"].lower()
#                         t_str = str(lg["time"])

#                         if cam == "entry" and first_entry is None:
#                             first_entry = t_str

#                         last_event = t_str
#                         last_event_type = cam

#                     if not first_entry:
#                         continue

#                     # Convert to seconds
#                     h1, m1, s1 = map(int, first_entry.split(":"))
#                     start_sec = h1 * 3600 + m1 * 60 + s1

#                     if last_event_type == "exit":
#                         h2, m2, s2 = map(int, last_event.split(":"))
#                         end_sec = h2 * 3600 + m2 * 60 + s2
#                     else:
#                         # If last event is not exit, treat it as-is
#                         h2, m2, s2 = map(int, last_event.split(":"))
#                         end_sec = h2 * 3600 + m2 * 60 + s2

#                     diff_sec = max(0, end_sec - start_sec)
#                     total_seconds += diff_sec

#                     daily_records.append({
#                         "date": date_key,
#                         "first_entry": first_entry,
#                         "last_event": last_event,
#                         "last_event_type": last_event_type,
#                         "working_hours": f"{diff_sec // 3600}h {(diff_sec % 3600) // 60}m",
#                     })

#                 employees_out.append({
#                     "emp_id": e_id,
#                     "name": name,
#                     "total_hours": f"{total_seconds // 3600}h {(total_seconds % 3600) // 60}m",
#                     "daily_hours": sorted(daily_records, key=lambda x: x["date"])
#                 })

#             final_output.append({
#                 "range_start": fmt(start),
#                 "range_end": fmt(end),
#                 "employees": employees_out
#             })

#         return {"range_count": len(final_output), "data": final_output}

#     except Exception as e:
#         print("API ERROR: - fastapi_server.py:1159", e)
#         return {"error": str(e)}

#     finally:
#         if conn:
#             conn.close()








from datetime import datetime, timedelta

HOLIDAYS = {
    "2025-01-01": "New Year",
    "2025-01-06": "Guru Govind Singh Jayanti",
    "2025-01-26": "Republic Day",
    "2025-03-14": "Holi",
    "2025-04-13": "Vaisakhi",
    "2025-08-15": "Independence Day",
    "2025-10-02": "Gandhi Jayanti",
    "2025-10-20": "Diwali",
    "2025-10-21": "Diwali",
    "2025-11-05": "Guru Nanak Jayanti",
    "2025-12-25": "Christmas Day"
}


@app.get("/api/calculate-working-hours-full")
def calculate_working_hours_full(
    emp_id: str = Query(None),
    limit: int = Query(200, ge=1),
    offset: int = Query(0, ge=0)
):
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        # Fetch distinct employees
        if emp_id:
            cursor.execute("""
                SELECT DISTINCT emp_id, name
                FROM attendance_logs
                WHERE emp_id = %s
            """, (emp_id,))
        else:
            cursor.execute("""
                SELECT DISTINCT emp_id, name
                FROM attendance_logs
            """)

        employees = cursor.fetchall()
        if not employees:
            return {"total": 0, "working_hours": []}

        # Fetch all logs
        if emp_id:
            cursor.execute("""
                SELECT emp_id, name, date, time, camera
                FROM attendance_logs
                WHERE emp_id = %s
                ORDER BY date DESC, time DESC
            """, (emp_id,))
        else:
            cursor.execute("""
                SELECT emp_id, name, date, time, camera
                FROM attendance_logs
                ORDER BY emp_id, date DESC, time DESC
            """)

        logs = cursor.fetchall()

        # Group logs by employee + date
        logs_by_emp_date = {}
        for log in logs:
            key = (log["emp_id"], str(log["date"]))
            logs_by_emp_date.setdefault(key, []).append(log)

        # Build date range
        if logs:
            first_date = min(str(log["date"]) for log in logs)
        else:
            first_date = datetime.now().strftime("%Y-%m-%d")

        today = datetime.now().strftime("%Y-%m-%d")

        date_list = []
        cur = datetime.strptime(first_date, "%Y-%m-%d")
        end = datetime.strptime(today, "%Y-%m-%d")
        while cur <= end:
            date_list.append(cur.strftime("%Y-%m-%d"))
            cur += timedelta(days=1)

        date_list = sorted(date_list, reverse=True)

        def is_weekend(date_str):
            return datetime.strptime(date_str, "%Y-%m-%d").weekday() >= 5

        result = []

        # ---- MAIN LOOP ----
        for emp in employees:
            e_id = emp["emp_id"]
            name = emp["name"]

            for date_str in date_list:
                logs_list = logs_by_emp_date.get((e_id, date_str), [])

                # ---------------------------------------------------
                # 1️⃣ HOLIDAY CHECK — HOLIDAY ALWAYS RETURNS RECORD
                # ---------------------------------------------------
                if date_str in HOLIDAYS:
                    result.append({
                        "emp_id": e_id,
                        "name": name,
                        "date": date_str,
                        "working_hours": HOLIDAYS[date_str],   # Holiday name
                        "entry_count": len([x for x in logs_list if x["camera"].lower() == "entry"]),
                        "exit_count": len([x for x in logs_list if x["camera"].lower() == "exit"]),
                        "first_entry": "-" if not logs_list else min(str(x["time"]) for x in logs_list),
                        "last_exit": "-" if not logs_list else max(str(x["time"]) for x in logs_list),
                        "status": "Holiday"
                    })
                    continue

                # ---------------------------------------------------
                # Weekend skip (same as your existing code)
                # ---------------------------------------------------
                if not logs_list and is_weekend(date_str):
                    continue

                # ---------------------------------------------------
                # ABSENT (no logs)
                # ---------------------------------------------------
                if not logs_list:
                    result.append({
                        "emp_id": e_id,
                        "name": name,
                        "date": date_str,
                        "working_hours": "Absent",
                        "entry_count": 0,
                        "exit_count": 0,
                        "first_entry": "-",
                        "last_exit": "-",
                        "status": "Absent"
                    })
                    continue

                # ---------------------------------------------------
                # NORMAL WORKING HOURS CALCULATION
                # ---------------------------------------------------
                total_seconds = 0
                entry_count = 0
                exit_count = 0
                first_entry = None
                last_exit = None
                last_entry = None
                state = "outside"

                for log in sorted(logs_list, key=lambda x: x["time"]):
                    cam = log["camera"].lower()
                    h, m, s = map(int, str(log["time"]).split(":"))
                    time_sec = h*3600 + m*60 + s

                    if cam == "entry":
                        if state == "outside":
                            last_entry = str(log["time"])
                            state = "inside"
                            entry_count += 1
                            if not first_entry:
                                first_entry = last_entry

                    elif cam == "exit":
                        if state == "inside" and last_entry:
                            eh, em, es = map(int, last_entry.split(":"))
                            total_seconds += max(0, time_sec - (eh*3600 + em*60 + es))
                            last_exit = str(log["time"])
                            exit_count += 1
                            state = "outside"
                            last_entry = None
                        else:
                            exit_count += 1
                            last_exit = str(log["time"])

                # Incomplete session → count until now
                if state == "inside" and last_entry:
                    eh, em, es = map(int, last_entry.split(":"))
                    now = datetime.now().time()
                    now_sec = now.hour*3600 + now.minute*60 + now.second
                    total_seconds += max(0, now_sec - (eh*3600 + em*60 + es))

                if total_seconds == 0:
                    working_hours = "Absent"
                    status = "Absent"
                else:
                    hours = total_seconds // 3600
                    minutes = (total_seconds % 3600) // 60
                    working_hours = f"{hours}h {minutes}m"
                    status = "Present"

                result.append({
                    "emp_id": e_id,
                    "name": name,
                    "date": date_str,
                    "working_hours": working_hours,
                    "entry_count": entry_count,
                    "exit_count": exit_count,
                    "first_entry": first_entry or "-",
                    "last_exit": last_exit or "-",
                    "status": status
                })

        total = len(result)
        paginated = result[offset:offset + limit]

        return {"total": total, "working_hours": paginated}

    except Exception as e:
        print("Error:", e)
        return {"total": 0, "working_hours": []}

    finally:
        if conn:
            conn.close()




# Serve static folders
app.mount("/known_faces", StaticFiles(directory="known_faces"), name="known_faces")
app.mount("/recognized_photos", StaticFiles(directory=os.path.abspath("recognized_photos")), name="recognized_photos")
app.mount("/unscanned_photos", StaticFiles(directory=os.path.abspath("Unscanned")), name="unscanned_photos")


# 🎥 Live stream (Entry & Exit)
def generate_stream(rtsp_url):
    cap = cv2.VideoCapture(rtsp_url)
    while True:
        success, frame = cap.read()
        if not success:
            break
        ret, buffer = cv2.imencode(".jpg", frame)
        if not ret:
            continue
        yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n")


@app.get("/entry_stream")
def entry_stream():
    return StreamingResponse(
        generate_stream("rtsp://admin:admin123@10.8.21.48:554/cam/realmonitor?channel=1&subtype=1"),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/exit_stream")
def exit_stream():
    return StreamingResponse(
        generate_stream("rtsp://admin:admin123@10.8.21.47:554/cam/realmonitor?channel=1&subtype=1"),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


#  Anonymous Image Handling
anonymous_router = APIRouter()



@anonymous_router.get("/api/anonymous-dates")
def get_anonymous_dates():
    base = "Anonymous"
    if not os.path.exists(base):
        return {"dates": []}
    dates = [d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))]
    return {"dates": sorted(dates, reverse=True)}


@anonymous_router.get("/api/anonymous-images")
def get_anonymous_images(
    date: str,
    filter: str = Query("all", enum=["all", "entry", "exit"]),
    from_hour: str = Query(None),
    to_hour: str = Query(None),
    vehicle_type: str = Query("all", enum=["all", "car", "truck"]),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(500, ge=1, le=200, description="Number of images per page")
):
    base = os.path.join("Anonymous", date)
    images = []
    folders = []

    #  Choose Entry/Exit folders
    if filter == "all":
        folders = ["Entry", "Exit"]
    elif filter == "entry":
        folders = ["Entry"]
    elif filter == "exit":
        folders = ["Exit"]

    for sub in folders:
        folder = os.path.join(base, sub)
        if os.path.exists(folder):
            files = [
                f for f in os.listdir(folder)
                if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))
            ]
            files.sort(
                key=lambda f: os.path.getmtime(os.path.join(folder, f)),
                reverse=True
            )

            for f in files:
                file_path = os.path.join(folder, f)
                mtime = os.path.getmtime(file_path)
                readable_time = datetime.fromtimestamp(mtime)

                #  Apply optional hour range filters
                if from_hour or to_hour:
                    file_time = readable_time.strftime("%H:%M")
                    if from_hour and file_time < from_hour:
                        continue
                    if to_hour and file_time > to_hour:
                        continue

                #  Vehicle type detection based on filename
                lower_f = f.lower()
                if lower_f.startswith("car_"):
                    detected_vehicle = "car"
                elif lower_f.startswith("truck_"):
                    detected_vehicle = "truck"
                else:
                    detected_vehicle = "unknown"

                #  Apply vehicle_type filter
                if vehicle_type != "all" and detected_vehicle != vehicle_type:
                    continue

                images.append({
                    "path": f"/Anonymous/{date}/{sub}/{f}?ts={int(mtime)}",
                    "timestamp": int(mtime),
                    "datetime": readable_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "type": sub.lower(),
                    "vehicle_type": detected_vehicle,
                })

    #  Sort newest → oldest
    images.sort(key=lambda x: x["timestamp"], reverse=True)

    #  Pagination logic
    total_images = len(images)
    start = (page - 1) * limit
    end = start + limit
    paginated = images[start:end]
    total_pages = (total_images + limit - 1) // limit  # Ceiling division

    return {
        "date": date,
        "page": page,
        "limit": limit,
        "total_images": total_images,
        "total_pages": total_pages,
        "images": paginated
    }



@anonymous_router.get("/Anonymous/{date}/{cam}/{filename}")
def serve_anonymous_image(date: str, cam: str, filename: str):
    if ".." in date or ".." in cam or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid path")
    path = os.path.join("Anonymous", date, cam, filename)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


@anonymous_router.post("/api/delete-anonymous-image")
def delete_anonymous_image(data: dict = Body(...)):
    path = data.get("path")
    if not path:
        return {"error": "No path provided"}
    try:
        os.remove(path)
        return {"success": True}
    except Exception as e:
        return {"error": str(e)}
    




    
@anonymous_router.post("/api/convert-anonymous")
def convert_anonymous(data: dict = Body(...)):
    emp_id = data.get("emp_id")
    emp_name = data.get("name")
    anon_path = data.get("anon_path")
    camera = data.get("camera", "Entry")

    #  Basic validation
    if not (emp_id and emp_name and anon_path):
        return {"error": "emp_id, name, and anon_path are required"}

    emp_folder = f"{emp_name}_{emp_id}"
    emp_folder_path = os.path.join("known_faces", emp_folder)
    if not os.path.exists(emp_folder_path):
        return {"error": f"Employee {emp_name} ({emp_id}) is not registered"}

    abs_path = os.path.join(os.getcwd(), anon_path)
    if not os.path.exists(abs_path):
        return {"error": f"Anonymous image not found at {abs_path}"}

    filename = os.path.basename(abs_path)

    #  Extract date from anon_path (fallback to today)
    date_match = re.search(r"Anonymous[\\/](\d{4}-\d{2}-\d{2})", anon_path)
    date_str = date_match.group(1) if date_match else datetime.now().strftime("%Y-%m-%d")

    #  Detect vehicle type (for info only, not filename)
    lower_f = filename.lower()
    if lower_f.startswith("car_"):
        vehicle_type = "car"
    elif lower_f.startswith("truck_"):
        vehicle_type = "truck"
    else:
        vehicle_type = "unknown"

    #  Extract time safely from filename
    name_no_ext = re.sub(r'^(car|truck|unknown)[_-]', '', filename.rsplit('.', 1)[0])
    parts = re.split(r'[-_]', name_no_ext)
    try:
        hour, minute, second = parts[:3]
    except ValueError:
        hour, minute, second = datetime.now().strftime("%H %M %S").split()

    time_for_attendance = f"{hour}:{minute}:{second}"

    #  Destination folder structure
    dest_folder = os.path.join("recognized_photos", date_str, emp_folder, camera)
    os.makedirs(dest_folder, exist_ok=True)

    #  New filename (no vehicle prefix)
    new_filename = f"{date_str}_{hour}-{minute}-{second}.jpg"
    dest_path = os.path.join(dest_folder, new_filename)

    #  Move file
    shutil.move(abs_path, dest_path)

    #  Log attendance
    try:
        log_attendance(emp_name, emp_id, date_str, time_for_attendance, camera)
    except Exception as e:
        print(f" Attendance logging failed: {e} - fastapi_server.py:716")

    #  Generate frontend-accessible URL
    base_url = "http://10.8.21.51:8000"
    image_url = f"{base_url}/recognized_photos/{date_str}/{emp_folder}/{camera}/{new_filename}"

    #  Response
    return {
        "success": True,
        "message": "Image converted successfully",
        "vehicle_type": vehicle_type,
        "image_url": image_url
    }




# Include router
app.include_router(anonymous_router)



#  DAILY SUMMARY
@app.post("/api/save-daily-summary")
async def save_daily_summary_api(request: Request):
    data = await request.json()
    emp_id = data.get("emp_id")
    name = data.get("name")
    date = data.get("date")
    working_hours = data.get("working_hours")
    entry_count = data.get("entry_count")
    exit_count = data.get("exit_count")
    first_entry = data.get("first_entry")
    last_exit = data.get("last_exit")
    status = data.get("status")

    if not (emp_id and name and date):
        raise HTTPException(status_code=400, detail="Missing required fields")

    save_daily_summary(emp_id, name, date, working_hours, entry_count, exit_count, first_entry, last_exit, status)
    return {"success": True}


@app.get("/api/daily-summary")
def get_daily_summary_api(date: str):
    return {"summary": get_daily_summary(date)}



@app.get("/api/average-working-hours")
def get_average_working_hours():
    """Calculate average working hours per employee (excluding today)."""
    conn = None
    try:
        #  Connect to PostgreSQL
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()

        today = datetime.now().date()

        #  Fetch working_hours strings excluding today
        cursor.execute("""
            SELECT name, emp_id, working_hours
            FROM daily_summary
            WHERE date < %s
        """, (today,))

        rows = cursor.fetchall()
        cursor.close()

        #  Convert working_hours ("8h 30m") → total minutes
        time_map = {}

        for name, emp_id, wh in rows:
            if not wh:
                continue
            try:
                parts = wh.split()
                hours = int(parts[0].replace("h", "")) if "h" in parts[0] else 0
                minutes = int(parts[1].replace("m", "")) if len(parts) > 1 else 0
                total_minutes = hours * 60 + minutes
            except Exception:
                continue

            if emp_id not in time_map:
                time_map[emp_id] = {"name": name, "total": 0, "count": 0}

            time_map[emp_id]["total"] += total_minutes
            time_map[emp_id]["count"] += 1

        #  Compute averages
        results = []
        for emp_id, info in time_map.items():
            if info["count"] == 0:
                continue

            avg_minutes = info["total"] / info["count"]
            hours = int(avg_minutes // 60)
            minutes = int(avg_minutes % 60)

            results.append({
                "name": info["name"],
                "emp_id": emp_id,
                "avg_hours": f"{hours}h {minutes}m"
            })

        return {"averages": results}

    except Exception as e:
        print(" Error computing averages:", e)
        return {"averages": []}

    finally:
        if conn:
            conn.close()

@app.get("/api/average-working-hours1")
def get_average_hours():
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        # Get all logs
        cursor.execute("""
            SELECT emp_id, name, DATE(date) AS date, time, camera
            FROM attendance_logs
            ORDER BY emp_id, date, time
        """)
        logs = cursor.fetchall()

        # Group logs per employee
        emp_group = defaultdict(list)
        for log in logs:
            emp_group[log["emp_id"]].append(log)

        averages = []

        # ====================================================
        # PROCESS EACH EMPLOYEE
        # ====================================================
        for e_id, emp_logs in emp_group.items():

            name = emp_logs[0]["name"]

            logs_by_date = defaultdict(list)
            for lg in emp_logs:
                logs_by_date[str(lg["date"])].append(lg)

            total_seconds = 0
            day_count = 0

            # -------------------------
            # PROCESS EACH DAY
            # -------------------------
            for date_key, day_logs in logs_by_date.items():

                sorted_logs = sorted(day_logs, key=lambda x: x["time"])

                state = "outside"
                last_entry = None
                day_seconds = 0

                for lg in sorted_logs:
                    time_str = str(lg["time"])
                    h, m, s = map(int, time_str.split(":"))
                    t = h * 3600 + m * 60 + s

                    cam = lg["camera"].lower()

                    if cam == "entry" and state == "outside":
                        last_entry = t
                        state = "inside"

                    elif cam == "exit" and state == "inside":
                        day_seconds += t - last_entry
                        last_entry = None
                        state = "outside"

                # Only count days where time was calculated
                if day_seconds > 0:
                    total_seconds += day_seconds
                    day_count += 1

            # Skip employees with zero days
            if day_count == 0:
                continue

            avg_sec = total_seconds / day_count
            avg_h = int(avg_sec // 3600)
            avg_m = int((avg_sec % 3600) // 60)

            averages.append({
                "name": name,
                "emp_id": e_id,
                "avg_hours": f"{avg_h}h {avg_m}m"
            })

        return {"averages": averages}

    except Exception as e:
        print("API ERROR:", e)
        return {"error": str(e)}

    finally:
        if conn:
            conn.close()


#  ROOT
@app.get("/")
def root():
    return {"message": " FastAPI Server Running with PostgreSQL "}

