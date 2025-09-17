# database.py
import sqlite3
import uuid
from datetime import datetime
import os

def init_db():
    # Check if database exists
    db_exists = os.path.exists('office_stock.db')
    
    conn = sqlite3.connect('office_stock.db')
    c = conn.cursor()
    
    # Create users table
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id TEXT PRIMARY KEY, 
                  name TEXT NOT NULL,
                  email TEXT UNIQUE NOT NULL,
                  phone TEXT NOT NULL,
                  address TEXT NOT NULL,
                  password TEXT NOT NULL,
                  is_admin BOOLEAN DEFAULT FALSE,
                  is_verified BOOLEAN DEFAULT FALSE,
                  otp TEXT,
                  otp_expiry DATETIME)''')
    
    # Create materials table with current_stock column
    c.execute('''CREATE TABLE IF NOT EXISTS materials
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL UNIQUE,
                  current_stock INTEGER DEFAULT 0)''')
    
    # Create scrap materials table
    c.execute('''CREATE TABLE IF NOT EXISTS scrap_materials
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  material_id INTEGER NOT NULL,
                  scrap_count INTEGER DEFAULT 0,
                  last_updated DATETIME,
                  sent_to_head_office BOOLEAN DEFAULT FALSE,
                  sent_date DATETIME,
                  FOREIGN KEY (material_id) REFERENCES materials (id))''')
    
    # Create requests table
    c.execute('''CREATE TABLE IF NOT EXISTS requests
                 (id TEXT PRIMARY KEY,
                  user_id TEXT NOT NULL,
                  material_id INTEGER NOT NULL,
                  quantity INTEGER DEFAULT 1,
                  request_date DATETIME NOT NULL,
                  status TEXT DEFAULT 'Pending',
                  received_date DATETIME,
                  FOREIGN KEY (user_id) REFERENCES users (id),
                  FOREIGN KEY (material_id) REFERENCES materials (id))''')
    
    # Insert default materials with initial stock only if database is new
    if not db_exists:
        materials = [
            ("Hub Card Mother Board Hub 1", 10),
            ("Graphic Card ", 15),
            ("60 Watt SMPS", 20),
            ("Mother Board Hub 1 + RX Card", 8),
            ("Mother Board Hub02", 12),
            ("Receving Card", 18),
            ("Ram", 25),
            ("Timmer", 5),
            ("Audio Monitor", 7),
            ("RAM", 30),
            ("40 Watt SMPS", 30),
            ("SSD", 22),
            ("CCTV", 15)
        ]
        
        for material_name, initial_stock in materials:
            try:
                c.execute("INSERT INTO materials (name, current_stock) VALUES (?, ?)", 
                         (material_name, initial_stock))
            except sqlite3.IntegrityError:
                pass  # Material already exists
    
    # Create an admin user (password: admin123) only if database is new
    if not db_exists:
        try:
            admin_id = str(uuid.uuid4())
            c.execute("INSERT INTO users (id, name, email, phone, address, password, is_admin) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (admin_id, "Admin User", "admin@example.com", "1234567890", "Admin Address", "admin123", True))
        except sqlite3.IntegrityError:
            pass  # Admin already exists
    
    # Initialize scrap materials for all existing materials
    materials = c.execute("SELECT id FROM materials").fetchall()
    for material in materials:
        material_id = material[0]
        # Check if scrap entry already exists
        existing_scrap = c.execute("SELECT id FROM scrap_materials WHERE material_id = ?", (material_id,)).fetchone()
        if not existing_scrap:
            c.execute("INSERT INTO scrap_materials (material_id, scrap_count, last_updated) VALUES (?, ?, ?)",
                     (material_id, 0, datetime.now()))
    
    conn.commit()
    conn.close()

def get_db_connection():
    conn = sqlite3.connect('office_stock.db')
    conn.row_factory = sqlite3.Row
    return conn