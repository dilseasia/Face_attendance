import psycopg2
from datetime import datetime

# ✅ PostgreSQL Database Configuration
DB_CONFIG = {
    "dbname": "attendanceDB",
    "user": "postgres",
    "password": "daljeet@123",
    "host": "10.8.21.51",
    "port": "5432"      
}


def get_connection():
    """Create and return a PostgreSQL database connection."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        print("❌ Database connection failed: - attendance_db_postgres.py:20", e)
        raise


def init_db():
    """Create the attendance_logs table if it doesn't exist."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS attendance_logs (
                        id SERIAL PRIMARY KEY,
                        name TEXT,
                        emp_id TEXT,
                        date DATE,
                        time TIME,
                        camera TEXT
                    )
                ''')
        print("✅ Table 'attendance_logs' ready.")
    except Exception as e:
        print("❌ Failed to create attendance_logs table:", e)


def log_attendance(name, emp_id, date, time, camera):
    """Insert a new attendance log."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute('''
                    INSERT INTO attendance_logs (name, emp_id, date, time, camera)
                    VALUES (%s, %s, %s, %s, %s)
                ''', (name, emp_id, date, time, camera))
        print(f"🕒 Attendance logged for {name} ({emp_id}) on {date} at {time}.")
    except Exception as e:
        print("❌ Failed to log attendance:", e)


def init_summary_table():
    """Create the daily_summary table if it doesn't exist."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS daily_summary (
                        id SERIAL PRIMARY KEY,
                        emp_id TEXT,
                        name TEXT,
                        date DATE,
                        working_hours TEXT,
                        entry_count INTEGER,
                        exit_count INTEGER,
                        first_entry TIME,
                        last_exit TIME,
                        status TEXT,
                        UNIQUE (emp_id, date)
                    )
                ''')
        print("✅ Table 'daily_summary' ready.")
    except Exception as e:
        print("❌ Failed to create daily_summary table:", e)


def save_daily_summary(emp_id, name, date, working_hours, entry_count, exit_count, first_entry, last_exit, status):
    """Insert or update a daily summary record."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute('''
                    INSERT INTO daily_summary (
                        emp_id, name, date, working_hours,
                        entry_count, exit_count, first_entry, last_exit, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (emp_id, date)
                    DO UPDATE SET
                        name = EXCLUDED.name,
                        working_hours = EXCLUDED.working_hours,
                        entry_count = EXCLUDED.entry_count,
                        exit_count = EXCLUDED.exit_count,
                        first_entry = EXCLUDED.first_entry,
                        last_exit = EXCLUDED.last_exit,
                        status = EXCLUDED.status;
                ''', (emp_id, name, date, working_hours, entry_count, exit_count, first_entry, last_exit, status))
        print(f"📊 Daily summary saved for {name} ({emp_id}) on {date}.")
    except Exception as e:
        print("❌ Failed to save daily summary:", e)


def get_daily_summary(date):
    """Fetch all daily summaries for a specific date."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute('''
                    SELECT emp_id, name, date, working_hours,
                           entry_count, exit_count, first_entry, last_exit, status
                    FROM daily_summary
                    WHERE date = %s
                ''', (date,))
                rows = cursor.fetchall()
        summaries = [
            {
                "emp_id": r[0],
                "name": r[1],
                "date": str(r[2]),
                "working_hours": r[3],
                "entry_count": r[4],
                "exit_count": r[5],
                "first_entry": str(r[6]) if r[6] else None,
                "last_exit": str(r[7]) if r[7] else None,
                "status": r[8]
            }
            for r in rows
        ]
        print(f"📅 Retrieved {len(summaries)} summaries for {date}.")
        return summaries
    except Exception as e:
        print("❌ Failed to fetch daily summary:", e)
        return []


if __name__ == "__main__":
    print("🔄 Initializing PostgreSQL tables...")
    init_db()
    init_summary_table()
    print("✅ Tables initialized successfully!")

    # # Optional test data
    # log_attendance("Daljeet Singh", "E001", "2025-10-30", "09:00:00", "Front Camera")
    # save_daily_summary("E001", "Daljeet Singh", "2025-10-30", "8h", 1, 1, "09:00:00", "17:00:00", "Present")
    # get_daily_summary("2025-10-30")
