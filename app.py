from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from flask import Flask, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "students.db"

app = Flask(__name__)


@contextmanager
def get_db_connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_db_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_code TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT,
                class_name TEXT NOT NULL,
                major TEXT NOT NULL,
                birth_date TEXT,
                gender TEXT,
                address TEXT,
                status TEXT NOT NULL DEFAULT 'Đang học',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                attendance_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('present', 'absent')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(student_id, attendance_date),
                FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
            )
            """
        )

        if conn.execute("SELECT COUNT(*) FROM students").fetchone()[0] == 0:
            seed_students = [
                (
                    "SV001",
                    "Nguyễn Văn A",
                    "nguyenvana@example.com",
                    "0901234567",
                    "CT01",
                    "Công nghệ thông tin",
                    "2005-01-15",
                    "Nam",
                    "Hà Nội",
                    "Đang học",
                ),
                (
                    "SV002",
                    "Trần Thị B",
                    "tranthib@example.com",
                    "0907654321",
                    "KT02",
                    "Kế toán",
                    "2005-03-10",
                    "Nữ",
                    "Đà Nẵng",
                    "Đang học",
                ),
                (
                    "SV003",
                    "Lê Minh C",
                    "leminhc@example.com",
                    "0912345678",
                    "QT03",
                    "Quản trị kinh doanh",
                    "2004-09-20",
                    "Nam",
                    "TP. HCM",
                    "Bảo lưu",
                ),
                (
                    "SV004",
                    "Phạm Thảo D",
                    "phamthao@example.com",
                    "0987654321",
                    "DL04",
                    "Du lịch",
                    "2005-11-25",
                    "Nữ",
                    "Cần Thơ",
                    "Đang học",
                ),
                (
                    "SV005",
                    "Hoàng Nam E",
                    "hoangnane@example.com",
                    "0978123456",
                    "CS05",
                    "An toàn thông tin",
                    "2004-07-12",
                    "Nam",
                    "Hải Phòng",
                    "Tốt nghiệp",
                ),
            ]
            conn.executemany(
                """
                INSERT INTO students (
                    student_code, full_name, email, phone, class_name, major,
                    birth_date, gender, address, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                seed_students,
            )


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/students", methods=["GET"])
def list_students():
    search = (request.args.get("search") or "").strip()
    status = (request.args.get("status") or "all").strip()

    query = """
        SELECT s.*, COALESCE(COUNT(a.id), 0) AS absent_count
        FROM students s
        LEFT JOIN attendance a
            ON a.student_id = s.id AND a.status = 'absent'
        WHERE 1 = 1
    """
    params = []

    if search:
        term = f"%{search}%"
        query += " AND (s.full_name LIKE ? OR s.student_code LIKE ? OR s.email LIKE ? OR s.major LIKE ? OR s.class_name LIKE ?)"
        params.extend([term, term, term, term, term])

    if status and status != "all":
        query += " AND s.status = ?"
        params.append(status)

    query += " GROUP BY s.id, s.student_code, s.full_name, s.email, s.phone, s.class_name, s.major, s.birth_date, s.gender, s.address, s.status, s.created_at"
    query += " ORDER BY s.created_at DESC, s.id DESC"

    with get_db_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    students = [dict(row) for row in rows]
    return jsonify({"students": students})


@app.route("/api/students", methods=["POST"])
def create_student():
    payload = request.get_json(silent=True) or request.form.to_dict()

    required_fields = ["student_code", "full_name", "email", "class_name", "major"]
    for field in required_fields:
        if not payload.get(field, "").strip():
            return jsonify({"error": f"Thiếu thông tin: {field}"}), 400

    student_code = payload["student_code"].strip()
    full_name = payload["full_name"].strip()
    email = payload["email"].strip()
    class_name = payload["class_name"].strip()
    major = payload["major"].strip()
    phone = (payload.get("phone") or "").strip()
    birth_date = (payload.get("birth_date") or "").strip()
    gender = (payload.get("gender") or "").strip()
    address = (payload.get("address") or "").strip()
    status = (payload.get("status") or "Đang học").strip()

    with get_db_connection() as conn:
        try:
            cursor = conn.execute(
                """
                INSERT INTO students (
                    student_code, full_name, email, phone, class_name, major,
                    birth_date, gender, address, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    student_code,
                    full_name,
                    email,
                    phone,
                    class_name,
                    major,
                    birth_date,
                    gender,
                    address,
                    status,
                ),
            )
        except sqlite3.IntegrityError:
            return jsonify({"error": "Mã sinh viên đã tồn tại."}), 400

        student_id = cursor.lastrowid
        row = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()

    return jsonify({"message": "Thêm sinh viên thành công.", "student": dict(row)}), 201


@app.route("/api/students/<int:student_id>", methods=["PUT"])
def update_student(student_id):
    payload = request.get_json(silent=True) or request.form.to_dict()

    if not payload:
        return jsonify({"error": "Không có dữ liệu cập nhật."}), 400

    fields = {
        "student_code": payload.get("student_code"),
        "full_name": payload.get("full_name"),
        "email": payload.get("email"),
        "phone": payload.get("phone"),
        "class_name": payload.get("class_name"),
        "major": payload.get("major"),
        "birth_date": payload.get("birth_date"),
        "gender": payload.get("gender"),
        "address": payload.get("address"),
        "status": payload.get("status"),
    }

    updates = []
    values = []
    for key, value in fields.items():
        if value is None:
            continue
        updates.append(f"{key} = ?")
        values.append(value.strip() if isinstance(value, str) else value)

    if not updates:
        return jsonify({"error": "Không có trường nào được cập nhật."}), 400

    values.append(student_id)

    with get_db_connection() as conn:
        try:
            conn.execute(f"UPDATE students SET {', '.join(updates)} WHERE id = ?", tuple(values))
        except sqlite3.IntegrityError:
            return jsonify({"error": "Mã sinh viên đã tồn tại."}), 400

        row = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()

    return jsonify({"message": "Cập nhật sinh viên thành công.", "student": dict(row)})


@app.route("/api/students/<int:student_id>", methods=["DELETE"])
def delete_student(student_id):
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if row is None:
            return jsonify({"error": "Sinh viên không tồn tại."}), 404

        conn.execute("DELETE FROM attendance WHERE student_id = ?", (student_id,))
        conn.execute("DELETE FROM students WHERE id = ?", (student_id,))

    return jsonify({"message": "Xóa sinh viên thành công."})


@app.route("/api/attendance", methods=["POST"])
def record_attendance():
    payload = request.get_json(silent=True) or request.form.to_dict()
    student_id = payload.get("student_id")
    attendance_date = (payload.get("attendance_date") or "").strip()
    status = (payload.get("status") or "").strip().lower()

    if not student_id:
        return jsonify({"error": "Vui lòng chọn sinh viên."}), 400

    if not attendance_date:
        return jsonify({"error": "Vui lòng chọn ngày điểm danh."}), 400

    try:
        parsed_date = date.fromisoformat(attendance_date)
    except ValueError:
        return jsonify({"error": "Ngày điểm danh không hợp lệ."}), 400

    if parsed_date.isoformat() != attendance_date:
        return jsonify({"error": "Ngày điểm danh không hợp lệ."}), 400

    if status not in {"present", "absent"}:
        return jsonify({"error": "Trạng thái điểm danh không hợp lệ."}), 400

    with get_db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        student = conn.execute("SELECT id FROM students WHERE id = ?", (student_id,)).fetchone()
        if student is None:
            return jsonify({"error": "Sinh viên không tồn tại."}), 404

        exists = conn.execute(
            "SELECT 1 FROM attendance WHERE student_id = ? AND attendance_date = ?",
            (student_id, attendance_date),
        ).fetchone()
        if exists:
            return jsonify({"error": "Sinh viên này đã được điểm danh trong ngày này."}), 400

        if status == "absent":
            absent_count = conn.execute(
                "SELECT COUNT(*) FROM attendance WHERE student_id = ? AND status = 'absent'",
                (student_id,),
            ).fetchone()[0]
            if absent_count >= 2:
                return jsonify({"error": "Sinh viên này đã đạt giới hạn tối đa 2 buổi vắng."}), 400

        conn.execute(
            "INSERT INTO attendance (student_id, attendance_date, status) VALUES (?, ?, ?)",
            (student_id, attendance_date, status),
        )

    return jsonify({"message": "Điểm danh thành công."})


init_db()


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=5000, use_reloader=False)
