import sqlite3
import os
from datetime import datetime

DB_PATH = os.environ.get("DB_PATH", "addressiq.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()

    # Exemplos corrigidos manualmente pelo utilizador
    c.execute("""
        CREATE TABLE IF NOT EXISTS examples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input TEXT NOT NULL,
            cep TEXT,
            rua TEXT,
            numero TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Padrões aprendidos automaticamente (alta confiança)
    c.execute("""
        CREATE TABLE IF NOT EXISTS patterns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input TEXT NOT NULL,
            cep TEXT,
            rua TEXT,
            numero TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Log de todas as correções feitas
    c.execute("""
        CREATE TABLE IF NOT EXISTS corrections_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original TEXT,
            corrected TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


def save_example(input_text, cep, rua, numero):
    conn = get_conn()
    # Evitar duplicados
    existing = conn.execute(
        "SELECT id FROM examples WHERE input = ?", (input_text,)
    ).fetchone()
    if not existing:
        conn.execute(
            "INSERT INTO examples (input, cep, rua, numero) VALUES (?, ?, ?, ?)",
            (input_text, cep, rua, numero)
        )
        conn.commit()
    else:
        conn.execute(
            "UPDATE examples SET cep=?, rua=?, numero=? WHERE input=?",
            (cep, rua, numero, input_text)
        )
        conn.commit()
    conn.close()


def get_examples(limit=20):
    conn = get_conn()
    rows = conn.execute(
        "SELECT input, cep, rua, numero FROM examples ORDER BY created_at DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_pattern(input_text, cep, rua, numero):
    conn = get_conn()
    existing = conn.execute(
        "SELECT id FROM patterns WHERE input = ?", (input_text,)
    ).fetchone()
    if not existing:
        conn.execute(
            "INSERT INTO patterns (input, cep, rua, numero) VALUES (?, ?, ?, ?)",
            (input_text, cep, rua, numero)
        )
        conn.commit()
    conn.close()


def get_patterns(limit=20):
    conn = get_conn()
    rows = conn.execute(
        "SELECT input, cep, rua, numero FROM patterns ORDER BY created_at DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def log_correction(original, corrected):
    conn = get_conn()
    conn.execute(
        "INSERT INTO corrections_log (original, corrected) VALUES (?, ?)",
        (original, corrected)
    )
    conn.commit()
    conn.close()
