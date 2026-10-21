from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "students.db"


@contextmanager
def get_db_connection() -> Generator[sqlite3.Connection, None, None]:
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


def init_db() -> None:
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
            conn.executemany(
                """
                INSERT INTO students (
                    student_code, full_name, email, phone, class_name, major,
                    birth_date, gender, address, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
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
                ],
            )


def list_students(search: str = "") -> list[dict[str, object]]:
    query = """
        SELECT s.id, s.student_code, s.full_name, s.email, s.phone,
               s.class_name, s.major, s.birth_date, s.gender, s.address,
               s.status, COUNT(a.id) AS absent_count
        FROM students AS s
        LEFT JOIN attendance AS a
            ON a.student_id = s.id AND a.status = 'absent'
    """
    params: tuple[str, ...] = ()
    if search.strip():
        term = f"%{search.strip()}%"
        query += """
            WHERE s.student_code LIKE ? OR s.full_name LIKE ?
               OR s.email LIKE ? OR s.class_name LIKE ? OR s.major LIKE ?
        """
        params = (term, term, term, term, term)
    query += """
        GROUP BY s.id
        ORDER BY s.created_at DESC, s.id DESC
    """
    with get_db_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def add_student(
    student_code: str,
    full_name: str,
    email: str,
    phone: str,
    class_name: str,
    major: str,
    birth_date: str,
    gender: str,
    address: str,
    status: str,
) -> None:
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO students (
                student_code, full_name, email, phone, class_name, major,
                birth_date, gender, address, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_code.strip(),
                full_name.strip(),
                email.strip(),
                phone.strip(),
                class_name.strip(),
                major.strip(),
                birth_date,
                gender,
                address.strip(),
                status,
            ),
        )


def delete_student(student_id: int) -> None:
    with get_db_connection() as conn:
        conn.execute("DELETE FROM attendance WHERE student_id = ?", (student_id,))
        result = conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
        if result.rowcount == 0:
            raise ValueError("Sinh viên không tồn tại.")


def record_attendance(student_id: int, attendance_date: date, status: str) -> None:
    attendance_date_text = attendance_date.isoformat()
    with get_db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        student = conn.execute(
            "SELECT id FROM students WHERE id = ?", (student_id,)
        ).fetchone()
        if student is None:
            raise ValueError("Sinh viên không tồn tại.")

        existing_record = conn.execute(
            "SELECT 1 FROM attendance WHERE student_id = ? AND attendance_date = ?",
            (student_id, attendance_date_text),
        ).fetchone()
        if existing_record:
            raise ValueError("Sinh viên này đã được điểm danh trong ngày đã chọn.")

        if status == "absent":
            absent_count = conn.execute(
                """
                SELECT COUNT(*) FROM attendance
                WHERE student_id = ? AND status = 'absent'
                """,
                (student_id,),
            ).fetchone()[0]
            if absent_count >= 2:
                raise ValueError("Sinh viên đã đạt giới hạn tối đa 2 buổi vắng.")

        conn.execute(
            """
            INSERT INTO attendance (student_id, attendance_date, status)
            VALUES (?, ?, ?)
            """,
            (student_id, attendance_date_text, status),
        )


def render_student_form() -> None:
    st.subheader("Thêm sinh viên")
    with st.form("student_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            student_code = st.text_input("Mã sinh viên *")
            email = st.text_input("Email *")
            class_name = st.text_input("Lớp *")
            gender = st.selectbox("Giới tính", ["", "Nam", "Nữ", "Khác"])
        with col2:
            full_name = st.text_input("Họ tên *")
            phone = st.text_input("Số điện thoại")
            major = st.text_input("Ngành *")
            status = st.selectbox(
                "Tình trạng học tập", ["Đang học", "Bảo lưu", "Tốt nghiệp"]
            )
        has_birth_date = st.checkbox("Nhập ngày sinh")
        birth_date = st.date_input("Ngày sinh", value="today") if has_birth_date else None
        address = st.text_input("Địa chỉ")
        submitted = st.form_submit_button("Thêm sinh viên", type="primary")

    if submitted:
        required_values = (student_code, full_name, email, class_name, major)
        if any(not value.strip() for value in required_values):
            st.error("Vui lòng điền đầy đủ các trường bắt buộc (*).")
            return
        try:
            add_student(
                student_code,
                full_name,
                email,
                phone,
                class_name,
                major,
                birth_date.isoformat() if birth_date else "",
                gender,
                address,
                status,
            )
        except sqlite3.IntegrityError:
            st.error("Mã sinh viên đã tồn tại.")
            return
        st.success("Thêm sinh viên thành công.")
        st.rerun()


def render_attendance_form(students: list[dict[str, object]]) -> None:
    st.subheader("Điểm danh")
    if not students:
        st.info("Hãy thêm sinh viên trước khi điểm danh.")
        return

    student_options = {
        f"{student['student_code']} - {student['full_name']} (vắng {student['absent_count']}/2)": int(
            student["id"]
        )
        for student in students
    }
    with st.form("attendance_form"):
        selected_student = st.selectbox(
            "Sinh viên", options=list(student_options.keys())
        )
        attendance_date = st.date_input("Ngày điểm danh", value=date.today())
        status_label = st.radio("Trạng thái", ["Có mặt", "Vắng"], horizontal=True)
        submitted = st.form_submit_button("Lưu điểm danh", type="primary")

    if submitted:
        attendance_status = "present" if status_label == "Có mặt" else "absent"
        try:
            record_attendance(
                student_options[selected_student], attendance_date, attendance_status
            )
        except ValueError as error:
            st.error(str(error))
            return
        st.success("Điểm danh thành công.")
        st.rerun()


def render_student_list() -> None:
    st.subheader("Danh sách sinh viên")
    search = st.text_input(
        "Tìm kiếm", placeholder="Mã SV, họ tên, email, lớp hoặc ngành"
    )
    displayed_students = list_students(search)
    if not displayed_students:
        st.info("Chưa có sinh viên phù hợp.")
        return

    table_rows = []
    for student in displayed_students:
        absent_count = int(student["absent_count"])
        warning = (
            "Đạt giới hạn"
            if absent_count >= 2
            else "Cảnh báo"
            if absent_count == 1
            else "Bình thường"
        )
        table_rows.append(
            {
                "Mã SV": student["student_code"],
                "Họ tên": student["full_name"],
                "Email": student["email"],
                "Lớp": student["class_name"],
                "Ngành": student["major"],
                "Số buổi vắng": absent_count,
                "Cảnh báo vắng": warning,
                "Tình trạng học tập": student["status"],
            }
        )
    st.dataframe(table_rows, hide_index=True, width="stretch")

    student_options = {
        f"{student['student_code']} - {student['full_name']}": int(student["id"])
        for student in displayed_students
    }
    with st.form("delete_student_form"):
        selected_student = st.selectbox(
            "Chọn sinh viên để xóa", options=list(student_options.keys())
        )
        confirmed = st.checkbox(
            "Tôi xác nhận xóa sinh viên và toàn bộ dữ liệu điểm danh liên quan."
        )
        submitted = st.form_submit_button("Xóa sinh viên", type="secondary")
    if submitted:
        if not confirmed:
            st.error("Vui lòng xác nhận trước khi xóa.")
            return
        delete_student(student_options[selected_student])
        st.success("Đã xóa sinh viên.")
        st.rerun()


def main() -> None:
    st.set_page_config(page_title="Quản lý sinh viên", page_icon="🎓", layout="wide")
    st.title("🎓 Quản lý sinh viên")
    st.caption(
        "Theo dõi thông tin và điểm danh. Mỗi sinh viên chỉ được điểm danh một lần "
        "mỗi ngày và tối đa 2 buổi vắng."
    )

    init_db()
    students = list_students()
    total_students = len(students)
    students_at_absence_limit = sum(
        int(student["absent_count"]) >= 2 for student in students
    )
    columns = st.columns(3)
    columns[0].metric("Tổng số sinh viên", total_students)
    columns[1].metric(
        "Đạt giới hạn vắng", students_at_absence_limit
    )
    columns[2].metric(
        "Tổng buổi vắng", sum(int(student["absent_count"]) for student in students)
    )

    add_tab, attendance_tab, list_tab = st.tabs(
        ["Thêm sinh viên", "Điểm danh", "Danh sách sinh viên"]
    )
    with add_tab:
        render_student_form()
    with attendance_tab:
        render_attendance_form(students)
    with list_tab:
        render_student_list()


if __name__ == "__main__":
    main()
