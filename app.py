from __future__ import annotations

import os
import secrets
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, time
from html import escape
from io import BytesIO
from pathlib import Path

import qrcode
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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS class_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_name TEXT NOT NULL,
                room TEXT NOT NULL,
                session_date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                qr_token TEXT NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS session_attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                student_id INTEGER NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('present', 'absent')),
                source TEXT NOT NULL DEFAULT 'manual',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(session_id, student_id),
                FOREIGN KEY(session_id) REFERENCES class_sessions(id) ON DELETE CASCADE,
                FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
            )
            """
        )
        attendance_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(session_attendance)")
        }
        if "source" not in attendance_columns:
            conn.execute(
                "ALTER TABLE session_attendance "
                "ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'"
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
               s.status,
               (SELECT COUNT(*) FROM attendance AS a
                WHERE a.student_id = s.id AND a.status = 'absent')
               + (SELECT COUNT(*) FROM session_attendance AS sa
                  WHERE sa.student_id = s.id AND sa.status = 'absent')
               AS absent_count
        FROM students AS s
    """
    params: tuple[str, ...] = ()
    if search.strip():
        term = f"%{search.strip()}%"
        query += """
            WHERE s.student_code LIKE ? OR s.full_name LIKE ?
               OR s.email LIKE ? OR s.class_name LIKE ? OR s.major LIKE ?
        """
        params = (term, term, term, term, term)
    query += " ORDER BY s.created_at DESC, s.id DESC"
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
        conn.execute("DELETE FROM session_attendance WHERE student_id = ?", (student_id,))
        conn.execute("DELETE FROM attendance WHERE student_id = ?", (student_id,))
        result = conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
        if result.rowcount == 0:
            raise ValueError("Sinh viên không tồn tại.")


def create_class_session(
    course_name: str,
    room: str,
    session_date: date,
    start_time: time,
    end_time: time,
) -> None:
    course_name = course_name.strip()
    room = room.strip().upper()
    if not course_name or not room:
        raise ValueError("Vui lòng nhập học phần và phòng học.")
    if start_time >= end_time:
        raise ValueError("Giờ kết thúc phải sau giờ bắt đầu.")

    with get_db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conflict = conn.execute(
            """
            SELECT 1 FROM class_sessions
            WHERE room = ? AND session_date = ?
              AND start_time < ? AND end_time > ?
            """,
            (
                room,
                session_date.isoformat(),
                end_time.strftime("%H:%M"),
                start_time.strftime("%H:%M"),
            ),
        ).fetchone()
        if conflict:
            raise ValueError("Phòng học đã có lịch trùng trong khoảng thời gian này.")

        conn.execute(
            """
            INSERT INTO class_sessions (
                course_name, room, session_date, start_time, end_time, qr_token
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                course_name,
                room,
                session_date.isoformat(),
                start_time.strftime("%H:%M"),
                end_time.strftime("%H:%M"),
                secrets.token_urlsafe(24),
            ),
        )


def list_class_sessions() -> list[dict[str, object]]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT cs.*,
                   COUNT(sa.id) AS attendance_count,
                   SUM(CASE WHEN sa.status = 'present' THEN 1 ELSE 0 END) AS present_count,
                   SUM(CASE WHEN sa.status = 'absent' THEN 1 ELSE 0 END) AS absent_count
            FROM class_sessions AS cs
            LEFT JOIN session_attendance AS sa ON sa.session_id = cs.id
            GROUP BY cs.id
            ORDER BY cs.session_date DESC, cs.start_time DESC, cs.id DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_class_session_by_token(token: str) -> dict[str, object] | None:
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM class_sessions WHERE qr_token = ?", (token,)
        ).fetchone()
    return dict(row) if row else None


def get_student_by_code(student_code: str) -> dict[str, object] | None:
    normalized_code = student_code.strip()
    if not normalized_code:
        return None

    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT id, student_code, full_name
            FROM students
            WHERE student_code = ? COLLATE NOCASE
            """,
            (normalized_code,),
        ).fetchone()
    return dict(row) if row else None


def record_session_attendance(
    student_id: int, session_id: int, status: str, source: str = "manual"
) -> None:
    if status not in {"present", "absent"}:
        raise ValueError("Trạng thái điểm danh không hợp lệ.")
    if source not in {"manual", "qr"}:
        raise ValueError("Nguồn điểm danh không hợp lệ.")

    with get_db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        student = conn.execute(
            "SELECT id FROM students WHERE id = ?", (student_id,)
        ).fetchone()
        if student is None:
            raise ValueError("Sinh viên không tồn tại.")
        session = conn.execute(
            "SELECT id FROM class_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if session is None:
            raise ValueError("Buổi học không tồn tại.")

        existing_record = conn.execute(
            "SELECT 1 FROM session_attendance WHERE session_id = ? AND student_id = ?",
            (session_id, student_id),
        ).fetchone()
        if existing_record:
            raise ValueError("Sinh viên này đã được điểm danh trong buổi học.")

        if status == "absent":
            absent_count = conn.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM attendance
                     WHERE student_id = ? AND status = 'absent')
                    + (SELECT COUNT(*) FROM session_attendance
                       WHERE student_id = ? AND status = 'absent')
                """,
                (student_id, student_id),
            ).fetchone()[0]
            if absent_count >= 2:
                raise ValueError("Sinh viên đã đạt giới hạn tối đa 2 buổi vắng.")

        conn.execute(
            """
            INSERT INTO session_attendance (session_id, student_id, status, source)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, student_id, status, source),
        )


def get_qr_image(checkin_url: str) -> BytesIO:
    image = qrcode.make(checkin_url)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def list_session_attendance(session_id: int) -> list[dict[str, object]]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT s.id AS student_id, s.student_code, s.full_name,
                   sa.status, sa.source, sa.created_at
            FROM session_attendance AS sa
            JOIN students AS s ON s.id = sa.student_id
            WHERE sa.session_id = ?
            ORDER BY s.student_code
            """,
            (session_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def students_not_checked_in(
    students: list[dict[str, object]], session_id: int
) -> list[dict[str, object]]:
    checked_in_ids = {
        int(record["student_id"])
        for record in list_session_attendance(session_id)
    }
    return [
        student
        for student in students
        if int(student["id"]) not in checked_in_ids
    ]


def list_qr_attendance_for_date(attendance_date: date) -> list[dict[str, object]]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT s.student_code, s.full_name, cs.course_name, cs.room,
                   cs.start_time, cs.end_time, sa.created_at
            FROM session_attendance AS sa
            JOIN students AS s ON s.id = sa.student_id
            JOIN class_sessions AS cs ON cs.id = sa.session_id
            WHERE cs.session_date = ? AND sa.source = 'qr'
            ORDER BY cs.start_time, cs.course_name, s.student_code
            """,
            (attendance_date.isoformat(),),
        ).fetchall()
    return [dict(row) for row in rows]


def record_attendance(student_id: int, attendance_date: date, status: str) -> None:
    if status not in {"present", "absent"}:
        raise ValueError("Trạng thái điểm danh không hợp lệ.")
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
                SELECT
                    (SELECT COUNT(*) FROM attendance
                     WHERE student_id = ? AND status = 'absent')
                    + (SELECT COUNT(*) FROM session_attendance
                       WHERE student_id = ? AND status = 'absent')
                """,
                (student_id, student_id),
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


def render_schedule_form() -> None:
    st.subheader("Tạo lịch học và mã QR")
    st.caption(
        "Mỗi buổi có mã QR riêng. Sinh viên quét mã để mở trang điểm danh cho đúng buổi học."
    )
    with st.form("class_session_form", clear_on_submit=True):
        course_name = st.text_input("Học phần *", placeholder="Ví dụ: Cơ sở dữ liệu")
        room = st.text_input("Phòng học *", placeholder="Ví dụ: A203")
        col1, col2, col3 = st.columns(3)
        with col1:
            session_date = st.date_input("Ngày học", value=date.today())
        with col2:
            start_time = st.time_input("Bắt đầu", value=time(7, 0), step=300)
        with col3:
            end_time = st.time_input("Kết thúc", value=time(9, 0), step=300)
        submitted = st.form_submit_button("Tạo lịch và mã QR", type="primary")

    if submitted:
        try:
            create_class_session(
                course_name, room, session_date, start_time, end_time
            )
        except ValueError as error:
            st.error(str(error))
            return
        st.success("Đã tạo lịch học và mã QR riêng cho buổi học.")
        st.rerun()

    sessions = list_class_sessions()
    st.subheader("Lịch điểm danh")
    if not sessions:
        st.info("Chưa có lịch học. Tạo lịch ở biểu mẫu phía trên.")
        return

    base_url = os.environ.get(
        "APP_BASE_URL", "https://djvnje7zs3m5eyabzkdbt4.streamlit.app"
    ).rstrip("/")

    for session in sessions:
        label = (
            f"{session['session_date']} · {session['start_time']}-{session['end_time']} "
            f"· {session['course_name']} · Phòng {session['room']}"
        )
        with st.expander(label):
            details, qr_column = st.columns([2, 1])
            with details:
                st.write(f"**Học phần:** {session['course_name']}")
                st.write(f"**Phòng:** {session['room']}")
                st.write(
                    f"**Thời gian:** {session['session_date']}, "
                    f"{session['start_time']}–{session['end_time']}"
                )
                st.write(
                    f"**Đã điểm danh:** {session['attendance_count']} sinh viên "
                    f"(có mặt {session['present_count'] or 0}, "
                    f"vắng {session['absent_count'] or 0})"
                )
                records = list_session_attendance(int(session["id"]))
                if records:
                    st.dataframe(
                        [
                            {
                                "Mã SV": row["student_code"],
                                "Họ tên": row["full_name"],
                                "Trạng thái": (
                                    "Có mặt" if row["status"] == "present" else "Vắng"
                                ),
                                "Cách điểm danh": (
                                    "Quét QR" if row["source"] == "qr" else "Thủ công"
                                ),
                                "Thời điểm": row["created_at"],
                            }
                            for row in records
                        ],
                        hide_index=True,
                        width="stretch",
                    )
                else:
                    st.caption("Chưa có sinh viên điểm danh buổi này.")

            checkin_url = f"{base_url}/?session={session['qr_token']}"
            with qr_column:
                st.image(get_qr_image(checkin_url), caption="QR điểm danh buổi học")


def render_attendance_form(students: list[dict[str, object]]) -> None:
    st.subheader("Ghi nhận điểm danh")
    sessions = list_class_sessions()
    if not students:
        st.info("Hãy thêm sinh viên trước khi điểm danh.")
        return
    if not sessions:
        st.info("Hãy tạo lịch học trước khi điểm danh.")
        return

    student_options = {
        f"{student['student_code']} - {student['full_name']} (vắng {student['absent_count']}/2)": int(
            student["id"]
        )
        for student in students
    }
    session_options = {
        (
            f"{session['session_date']} {session['start_time']} · "
            f"{session['course_name']} · Phòng {session['room']}"
        ): int(session["id"])
        for session in sessions
    }
    with st.form("attendance_form"):
        selected_session = st.selectbox(
            "Buổi học", options=list(session_options.keys())
        )
        selected_student = st.selectbox(
            "Sinh viên", options=list(student_options.keys())
        )
        status_label = st.radio("Trạng thái", ["Có mặt", "Vắng"], horizontal=True)
        submitted = st.form_submit_button("Lưu điểm danh", type="primary")

    if submitted:
        attendance_status = "present" if status_label == "Có mặt" else "absent"
        try:
            record_session_attendance(
                student_options[selected_student],
                session_options[selected_session],
                attendance_status,
            )
        except ValueError as error:
            st.error(str(error))
            return
        st.success("Điểm danh thành công.")
        st.rerun()


def render_qr_checkin(token: str) -> None:
    session = get_class_session_by_token(token)
    if session is None:
        st.error("Mã QR không hợp lệ hoặc lịch học không còn tồn tại.")
        return

    st.markdown(
        """
        <style>
        .stApp {
            background: linear-gradient(140deg, #dff7f2 0%, #eff6ff 52%, #e8edff 100%);
        }
        [data-testid="stMainBlockContainer"] {
            max-width: 760px;
            padding-top: 2rem;
        }
        [data-testid="stMainBlockContainer"] h1 {
            color: #123b5d;
            font-size: clamp(2rem, 5vw, 2.8rem);
        }
        .qr-course-name {
            margin: 0 0 1rem;
            color: #123b5d !important;
            font-size: 1.35rem;
            font-weight: 800;
        }
        .qr-session-detail {
            min-height: 5rem;
            padding: 1rem;
            border: 1px solid #b8d7e8;
            border-radius: 14px;
            background: #f0f9ff;
            color: #123b5d !important;
        }
        .qr-session-label {
            display: block;
            margin-bottom: .4rem;
            color: #075985 !important;
            font-size: .9rem;
            font-weight: 800;
        }
        .qr-session-value {
            display: block;
            color: #102a43 !important;
            font-size: 1.08rem;
            font-weight: 700;
            line-height: 1.5;
        }
        [data-testid="stMainBlockContainer"] [data-testid="stForm"] {
            margin-top: 1.5rem;
            padding: 1.5rem;
            border: 1px solid #cbdff0;
            border-radius: 20px;
            background: rgba(255, 255, 255, .94);
            box-shadow: 0 16px 40px rgba(30, 64, 110, .12);
        }
        [data-testid="stMainBlockContainer"] [data-testid="stWidgetLabel"] p {
            color: #183b56;
            font-weight: 700;
        }
        [data-testid="stMainBlockContainer"] input {
            min-height: 3rem;
            border: 2px solid #b6cce3;
            border-radius: 12px;
            background: #fff;
            color: #142b3d;
            font-size: 1.1rem;
        }
        [data-testid="stMainBlockContainer"] input:focus {
            border-color: #087e8b;
            box-shadow: 0 0 0 3px rgba(8, 126, 139, .16);
        }
        [data-testid="stMainBlockContainer"] .stFormSubmitButton button {
            min-height: 3rem;
            border: 0;
            border-radius: 12px;
            background: #087e8b;
            color: #fff;
            font-size: 1.05rem;
            font-weight: 700;
        }
        [data-testid="stMainBlockContainer"] .stFormSubmitButton button:hover {
            background: #06636d;
            color: #fff;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.title("✅ Điểm danh buổi học")
    with st.container(border=True):
        st.markdown(
            f'<div class="qr-course-name">📘 {escape(str(session["course_name"]))}</div>',
            unsafe_allow_html=True,
        )
        details_col, room_col = st.columns(2)
        details_col.markdown(
            f'<div class="qr-session-detail">'
            f'<span class="qr-session-label">Ngày học</span>'
            f'<span class="qr-session-value">{escape(str(session["session_date"]))} · '
            f'{escape(str(session["start_time"]))}–{escape(str(session["end_time"]))}'
            "</span></div>",
            unsafe_allow_html=True,
        )
        room_col.markdown(
            f'<div class="qr-session-detail">'
            f'<span class="qr-session-label">Phòng học</span>'
            f'<span class="qr-session-value">{escape(str(session["room"]))}'
            "</span></div>",
            unsafe_allow_html=True,
        )
    st.caption("Nhập mã số sinh viên để xác nhận. Mỗi mã chỉ điểm danh một lần cho buổi học này.")
    with st.form("qr_checkin_form"):
        student_code = st.text_input(
            "Mã số sinh viên",
            placeholder="Ví dụ: SV001",
            max_chars=50,
        )
        submitted = st.form_submit_button("Xác nhận có mặt", type="primary")

    if submitted:
        student = get_student_by_code(student_code)
        if student is None:
            st.error("Không tìm thấy sinh viên có mã số này.")
            return

        try:
            record_session_attendance(
                int(student["id"]),
                int(session["id"]),
                "present",
                source="qr",
            )
        except ValueError as error:
            st.error(str(error))
            return
        st.success(f"Điểm danh thành công: {student['full_name']}.")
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


@st.fragment(run_every="10s")
def render_qr_attendance_list() -> None:
    st.subheader("Sinh viên đã quét QR theo ngày")
    st.caption("Danh sách tự cập nhật sau mỗi 10 giây.")
    attendance_date = st.date_input(
        "Ngày học cần xem", value=date.today(), key="qr_attendance_date"
    )
    records = list_qr_attendance_for_date(attendance_date)
    st.metric("Lượt xác nhận qua QR", len(records))
    if not records:
        st.info("Chưa có sinh viên xác nhận điểm danh bằng QR trong ngày này.")
        return

    st.dataframe(
        [
            {
                "Mã SV": row["student_code"],
                "Họ tên": row["full_name"],
                "Học phần": row["course_name"],
                "Phòng": row["room"],
                "Khung giờ": f"{row['start_time']}–{row['end_time']}",
                "Thời điểm quét": row["created_at"],
            }
            for row in records
        ],
        hide_index=True,
        width="stretch",
    )


def main() -> None:
    st.set_page_config(page_title="Quản lý sinh viên", page_icon="🎓", layout="wide")
    st.markdown(
        """
        <style>
        .stApp {
            background: linear-gradient(145deg, #f8faff 0%, #eef2ff 100%);
        }
        [data-testid="stHeader"] {
            background: transparent;
        }
        [data-testid="stMetric"] {
            padding: 18px;
            border: 1px solid #e3e8f4;
            border-radius: 14px;
            background: white;
            box-shadow: 0 5px 18px rgba(31, 41, 55, .05);
        }
        div[data-testid="stForm"] {
            padding: 18px;
            border: 1px solid #e3e8f4;
            border-radius: 14px;
            background: rgba(255,255,255,.92);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    init_db()
    session_token = st.query_params.get("session")
    if session_token:
        render_qr_checkin(str(session_token))
        return

    st.title("🎓 Quản lý sinh viên")
    st.caption(
        "Quản lý hồ sơ, lịch học theo học phần/phòng và điểm danh bằng mã QR riêng "
        "cho từng buổi. Mỗi sinh viên được ghi nhận tối đa 2 buổi vắng."
    )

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

    add_tab, schedule_tab, attendance_tab, qr_list_tab, list_tab = st.tabs(
        [
            "Thêm sinh viên",
            "Lịch học & QR",
            "Điểm danh",
            "Quét QR theo ngày",
            "Danh sách sinh viên",
        ]
    )
    with add_tab:
        render_student_form()
    with schedule_tab:
        render_schedule_form()
    with attendance_tab:
        render_attendance_form(students)
    with qr_list_tab:
        render_qr_attendance_list()
    with list_tab:
        render_student_list()


if __name__ == "__main__":
    main()
