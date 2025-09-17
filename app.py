# app.py
from flask import Flask, render_template, request, redirect, url_for, session, flash
import uuid
from datetime import datetime, timedelta
from database import init_db, get_db_connection
import random
import sqlite3
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

app = Flask(__name__)
app.secret_key = 'office-stock-management-secret-key-2023'

# Initialize database
init_db()

# For storing OTPs temporarily
otp_storage = {}

# Add predefined admin users
def add_admin_users():
    conn = get_db_connection()
    
    # Check if admin users already exist
    existing_users = conn.execute('SELECT COUNT(*) as count FROM users WHERE is_admin = 1').fetchone()
    
    if existing_users['count'] == 0:
        admin_users = [
            ('sr38238', 'Santhosh', 'santhosh@vritti.co.in', '1234567890', 'Bangalore', 'Santhu@8632', 1),
            ('js8632', 'Janse Samuel', 'janse@vritti.co.in', '1234567891', 'Bangalore', 'Vritti@8632', 1),
            ('vk8632', 'V Kiran', 'kiran@vritti.co.in', '1234567892', 'Bangalore', 'Vritti@8632', 1)
        ]
        
        for user_id, name, email, phone, address, password, is_admin in admin_users:
            conn.execute('INSERT OR IGNORE INTO users (id, name, email, phone, address, password, is_admin, is_verified) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                        (user_id, name, email, phone, address, password, is_admin, True))
        
        conn.commit()
        print("Admin users added successfully")
    
    conn.close()

# Call the function to add admin users when the app starts
add_admin_users()

@app.before_request
def make_session_permanent():
    session.permanent = True
    app.permanent_session_lifetime = timedelta(minutes=30)

def send_email(to_email, subject, body):
    """Send email using your company's SMTP server"""
    try:
        # Email configuration for your company server
        sender_email = "santhoshkumar.kr@vritti.co.in"
        sender_password = "Santhumaha@8632"
        smtp_server = "Zprosmtp.logix.in"
        smtp_port = 587  # TLS port
        
        # Create message
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = to_email
        msg['Subject'] = subject
        
        # Add body to email
        msg.attach(MIMEText(body, 'plain'))
        
        # Create server connection
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()  # Secure the connection
        
        # Login to server
        server.login(sender_email, sender_password)
        
        # Send email
        text = msg.as_string()
        server.sendmail(sender_email, to_email, text)
        
        # Close connection
        server.quit()
        
        print(f"Email sent successfully to {to_email}")
        return True
        
    except Exception as e:
        print(f"Failed to send email: {e}")
        return False

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ? AND password = ?', 
                           (email, password)).fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user['id']
            session['email'] = user['email']
            session['name'] = user['name']
            session['is_admin'] = user['is_admin'] == 1
            
            if session['is_admin']:
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        address = request.form['address']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('Passwords do not match')
            return render_template('register.html')
        
        # Check if user already exists
        conn = get_db_connection()
        existing_user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        
        if existing_user:
            flash('Email already registered')
            conn.close()
            return render_template('register.html')
        
        # Generate OTP
        otp = str(random.randint(100000, 999999))
        
        # Store user data temporarily in session
        session['temp_user'] = {
            'id': str(uuid.uuid4()),
            'name': name,
            'email': email,
            'phone': phone,
            'address': address,
            'password': password,
            'otp': otp
        }
        
        # Send OTP via email
        email_body = f"""Hello {name},

Your OTP for registration is: {otp}

This OTP is valid for 10 minutes.

Regards,
Office Stock Management Team
"""
        
        if send_email(email, 'Your OTP for Office Stock Management Registration', email_body):
            flash('OTP sent to your email address')
        else:
            flash('Failed to send OTP email. Please try again.')
            return render_template('register.html')
        
        conn.close()
        return redirect(url_for('otp_verification'))
    
    return render_template('register.html')

@app.route('/otp_verification', methods=['GET', 'POST'])
def otp_verification():
    if 'temp_user' not in session:
        return redirect(url_for('register'))
    
    if request.method == 'POST':
        otp = request.form['otp']
        email = session['temp_user']['email']
        
        # Verify OTP (compare with stored OTP in session)
        if session['temp_user']['otp'] == otp:
            # Save user to database
            user_data = session['temp_user']
            conn = get_db_connection()
            conn.execute('INSERT INTO users (id, name, email, phone, address, password, is_verified) VALUES (?, ?, ?, ?, ?, ?, ?)',
                        (user_data['id'], user_data['name'], user_data['email'], 
                         user_data['phone'], user_data['address'], user_data['password'], True))
            conn.commit()
            conn.close()
            
            # Clear temporary data
            session.pop('temp_user', None)
            
            flash('Registration successful. Please login.')
            return redirect(url_for('login'))
        else:
            flash('Invalid OTP. Please try again.')
    
    return render_template('otp_verification.html')

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email']
        
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()
        
        if user:
            # Generate OTP
            otp = str(random.randint(100000, 999999))
            
            # Store OTP in session
            session['reset_otp'] = otp
            session['reset_email'] = email
            
            # Send OTP via email
            email_body = f"""Hello {user['name']},

Your password reset OTP is: {otp}

This OTP is valid for 10 minutes.

If you didn't request this, please ignore this email.

Regards,
Office Stock Management Team
"""
            
            if send_email(email, 'Password Reset OTP - Office Stock Management', email_body):
                flash('OTP sent to your email address')
                return redirect(url_for('reset_password_otp'))
            else:
                flash('Failed to send OTP email. Please try again.')
        else:
            flash('Email not found in our system')
    
    return render_template('forgot_password.html')

@app.route('/reset_password_otp', methods=['GET', 'POST'])
def reset_password_otp():
    if 'reset_email' not in session:
        return redirect(url_for('forgot_password'))
    
    if request.method == 'POST':
        otp = request.form['otp']
        
        if session.get('reset_otp') == otp:
            return redirect(url_for('reset_password'))
        else:
            flash('Invalid OTP. Please try again.')
    
    return render_template('reset_password_otp.html')

@app.route('/reset_password', methods=['GET', 'POST'])
def reset_password():
    if 'reset_email' not in session:
        return redirect(url_for('forgot_password'))
    
    if request.method == 'POST':
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('Passwords do not match')
            return render_template('reset_password.html')
        
        # Update password in database
        conn = get_db_connection()
        conn.execute('UPDATE users SET password = ? WHERE email = ?', 
                    (password, session['reset_email']))
        conn.commit()
        conn.close()
        
        # Clear session data
        session.pop('reset_otp', None)
        session.pop('reset_email', None)
        
        flash('Password reset successfully. Please login with your new password.')
        return redirect(url_for('login'))
    
    return render_template('reset_password.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session or session.get('is_admin'):
        return redirect(url_for('login'))
    
    # Get user's requests with material names
    conn = get_db_connection()
    requests = conn.execute('''
        SELECT r.id, m.name as material, r.quantity, r.request_date, r.status, r.received_date
        FROM requests r
        JOIN materials m ON r.material_id = m.id
        WHERE r.user_id = ?
        ORDER BY r.request_date DESC
    ''', (session['user_id'],)).fetchall()
    
    # Get all materials
    materials = conn.execute('SELECT * FROM materials ORDER BY name').fetchall()
    conn.close()
    
    return render_template('dashboard.html', materials=materials, requests=requests)

@app.route('/request_materials', methods=['POST'])
def request_materials():
    if 'user_id' not in session or session.get('is_admin'):
        return redirect(url_for('login'))
    
    material_id = request.form['material']
    quantity = request.form.get('quantity', 1)
    
    # Check if material exists and has enough stock
    conn = get_db_connection()
    material = conn.execute('SELECT * FROM materials WHERE id = ?', (material_id,)).fetchone()
    
    if not material:
        flash('Material not found')
        conn.close()
        return redirect(url_for('dashboard'))
    
    if material['current_stock'] < int(quantity):
        flash(f'Not enough stock. Only {material["current_stock"]} available.')
        conn.close()
        return redirect(url_for('dashboard'))
    
    # Create request
    request_id = str(uuid.uuid4())
    conn.execute('INSERT INTO requests (id, user_id, material_id, quantity, request_date) VALUES (?, ?, ?, ?, ?)',
                (request_id, session['user_id'], material_id, quantity, datetime.now()))
    conn.commit()
    conn.close()
    
    flash('Request submitted successfully')
    return redirect(url_for('dashboard'))

@app.route('/mark_received/<request_id>')
def mark_received(request_id):
    if 'user_id' not in session or session.get('is_admin'):
        return redirect(url_for('login'))
    
    # Update request status
    conn = get_db_connection()
    conn.execute('UPDATE requests SET status = "Received", received_date = ? WHERE id = ? AND user_id = ?',
                (datetime.now(), request_id, session['user_id']))
    conn.commit()
    conn.close()
    
    flash('Request marked as received')
    return redirect(url_for('dashboard'))

@app.route('/admin/dashboard')
def admin_dashboard():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    # Get all pending requests with user info
    conn = get_db_connection()
    requests = conn.execute('''
        SELECT r.id, u.name as user_name, m.name as material, r.quantity, r.request_date, m.current_stock
        FROM requests r
        JOIN users u ON r.user_id = u.id
        JOIN materials m ON r.material_id = m.id
        WHERE r.status = "Pending"
        ORDER BY r.request_date DESC
    ''').fetchall()
    
    # Get all materials with stock
    materials = conn.execute('SELECT * FROM materials ORDER BY name').fetchall()
    
    # Get scrap materials with material names
    scrap_materials = conn.execute('''
        SELECT sm.id, m.name as material_name, sm.scrap_count, sm.last_updated, 
               sm.sent_to_head_office, sm.sent_date
        FROM scrap_materials sm
        JOIN materials m ON sm.material_id = m.id
        ORDER BY m.name
    ''').fetchall()
    
    # Get all users for the user summary
    all_users = conn.execute('SELECT id, name, is_admin FROM users ORDER BY name').fetchall()
    
    conn.close()
    
    return render_template('admin_dashboard.html', 
                          requests=requests, 
                          materials=materials,
                          scrap_materials=scrap_materials,
                          all_users=all_users)

@app.route('/admin/requests')
def admin_requests():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    # Get all requests with user info
    conn = get_db_connection()
    requests = conn.execute('''
        SELECT r.id, u.name as user_name, m.name as material, r.quantity, r.request_date, r.status, r.received_date
        FROM requests r
        JOIN users u ON r.user_id = u.id
        JOIN materials m ON r.material_id = m.id
        ORDER BY r.request_date DESC
    ''').fetchall()
    conn.close()
    
    return render_template('admin_requests.html', requests=requests)

@app.route('/admin/users')
def admin_users():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    # Get all users
    conn = get_db_connection()
    users = conn.execute('SELECT id, name, email, phone, address, is_admin FROM users ORDER BY name').fetchall()
    conn.close()
    
    return render_template('admin_users.html', users=users)

@app.route('/admin/user_details/<user_id>')
def user_details(user_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    # Get user details including password
    conn = get_db_connection()
    user = conn.execute('SELECT id, name, email, phone, address, password, is_admin FROM users WHERE id = ?', (user_id,)).fetchone()
    conn.close()
    
    if not user:
        flash('User not found')
        return redirect(url_for('admin_users'))
    
    return render_template('user_details.html', user=user)

@app.route('/admin/delete_user/<user_id>')
def delete_user(user_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    # Don't allow deletion of the current logged-in admin
    if user_id == session['user_id']:
        flash('You cannot delete your own account while logged in')
        return redirect(url_for('admin_users'))
    
    conn = get_db_connection()
    
    try:
        # Check if user has any requests
        requests_count = conn.execute('SELECT COUNT(*) as count FROM requests WHERE user_id = ?', (user_id,)).fetchone()
        
        if requests_count['count'] > 0:
            flash('Cannot delete user that has associated requests')
            conn.close()
            return redirect(url_for('admin_users'))
        
        # Delete user
        conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()
        flash('User deleted successfully')
    except sqlite3.Error as e:
        flash(f'Error deleting user: {str(e)}')
    finally:
        conn.close()
    
    return redirect(url_for('admin_users'))

@app.route('/admin/toggle_admin/<user_id>')
def toggle_admin(user_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    # Don't allow demoting the current logged-in admin
    if user_id == session['user_id']:
        flash('You cannot remove admin privileges from your own account while logged in')
        return redirect(url_for('admin_users'))
    
    conn = get_db_connection()
    
    try:
        # Get current admin status
        user = conn.execute('SELECT is_admin FROM users WHERE id = ?', (user_id,)).fetchone()
        
        if user:
            new_status = 0 if user['is_admin'] else 1
            conn.execute('UPDATE users SET is_admin = ? WHERE id = ?', (new_status, user_id))
            conn.commit()
            
            status_text = "granted" if new_status else "revoked"
            flash(f'Admin privileges {status_text} successfully')
        else:
            flash('User not found')
    except sqlite3.Error as e:
        flash(f'Error updating user: {str(e)}')
    finally:
        conn.close()
    
    return redirect(url_for('admin_users'))

@app.route('/admin/add_user', methods=['GET', 'POST'])
def add_user():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        user_id = request.form['user_id']
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        address = request.form['address']
        password = request.form['password']
        is_admin = 1 if 'is_admin' in request.form else 0
        
        conn = get_db_connection()
        
        # Check if user ID or email already exists
        existing_user = conn.execute('SELECT * FROM users WHERE id = ? OR email = ?', (user_id, email)).fetchone()
        
        if existing_user:
            flash('User ID or Email already exists')
            conn.close()
            return render_template('add_user.html')
        
        try:
            # Add new user
            conn.execute('INSERT INTO users (id, name, email, phone, address, password, is_admin, is_verified) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                        (user_id, name, email, phone, address, password, is_admin, True))
            conn.commit()
            flash('User added successfully')
            return redirect(url_for('admin_users'))
        except sqlite3.Error as e:
            flash(f'Error adding user: {str(e)}')
        finally:
            conn.close()
    
    return render_template('add_user.html')

@app.route('/admin/approve/<request_id>')
def approve_request(request_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    # Get request details
    request_data = conn.execute('''
        SELECT r.*, m.name as material_name, m.current_stock
        FROM requests r
        JOIN materials m ON r.material_id = m.id
        WHERE r.id = ?
    ''', (request_id,)).fetchone()
    
    if not request_data:
        flash('Request not found')
        conn.close()
        return redirect(url_for('admin_dashboard'))
    
    # Check if enough stock is available
    if request_data['current_stock'] < request_data['quantity']:
        flash(f'Not enough stock for {request_data["material_name"]}. Only {request_data["current_stock"]} available.')
        conn.close()
        return redirect(url_for('admin_dashboard'))
    
    # Update request status and reduce stock
    conn.execute('UPDATE requests SET status = "Approved" WHERE id = ?', (request_id,))
    conn.execute('UPDATE materials SET current_stock = current_stock - ? WHERE id = ?', 
                (request_data['quantity'], request_data['material_id']))
    
    conn.commit()
    conn.close()
    
    flash('Request approved and stock updated')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/reject/<request_id>')
def reject_request(request_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    # Update request status
    conn = get_db_connection()
    conn.execute('UPDATE requests SET status = "Rejected" WHERE id = ?', (request_id,))
    conn.commit()
    conn.close()
    
    flash('Request rejected')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/add_material', methods=['POST'])
def add_material():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    name = request.form['name'].strip()
    initial_stock = int(request.form['initial_stock'])
    
    conn = get_db_connection()
    
    # Check if material already exists
    existing_material = conn.execute('SELECT * FROM materials WHERE name = ?', (name,)).fetchone()
    
    if existing_material:
        flash('Material already exists')
        conn.close()
        return redirect(url_for('admin_dashboard'))
    
    try:
        # Add new material (let SQLite auto-generate the ID)
        conn.execute('INSERT INTO materials (name, current_stock) VALUES (?, ?)', 
                    (name, initial_stock))
        
        # Get the ID of the newly inserted material
        new_material = conn.execute('SELECT id FROM materials WHERE name = ?', (name,)).fetchone()
        material_id = new_material['id']
        
        # Create scrap entry for the new material
        conn.execute('INSERT INTO scrap_materials (material_id, scrap_count, last_updated) VALUES (?, ?, ?)',
                   (material_id, 0, datetime.now()))
        
        conn.commit()
        flash('Material added successfully with scrap tracking')
    except sqlite3.Error as e:
        flash(f'Error adding material: {str(e)}')
    finally:
        conn.close()
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_material/<material_id>')
def delete_material(material_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    try:
        # Check if material has any requests
        requests_count = conn.execute('SELECT COUNT(*) as count FROM requests WHERE material_id = ?', (material_id,)).fetchone()
        
        if requests_count['count'] > 0:
            flash('Cannot delete material that has associated requests')
            conn.close()
            return redirect(url_for('admin_dashboard'))
        
        # Delete material and its scrap entry
        conn.execute('DELETE FROM materials WHERE id = ?', (material_id,))
        conn.execute('DELETE FROM scrap_materials WHERE material_id = ?', (material_id,))
        
        conn.commit()
        flash('Material deleted successfully')
    except sqlite3.Error as e:
        flash(f'Error deleting material: {str(e)}')
    finally:
        conn.close()
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/update_stock', methods=['POST'])
def update_stock():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    material_id = request.form['material_id']
    new_stock = int(request.form['new_stock'])
    
    conn = get_db_connection()
    conn.execute('UPDATE materials SET current_stock = ? WHERE id = ?', 
                (new_stock, material_id))
    conn.commit()
    conn.close()
    
    flash('Stock updated successfully')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/update_scrap', methods=['POST'])
def update_scrap():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    material_id = request.form['material_id']
    scrap_count = int(request.form['scrap_count'])
    action = request.form['action']  # 'add' or 'subtract'
    
    conn = get_db_connection()
    
    # Get current scrap count
    current_scrap = conn.execute('SELECT scrap_count FROM scrap_materials WHERE material_id = ?', 
                               (material_id,)).fetchone()
    
    if current_scrap:
        current_count = current_scrap['scrap_count']
        
        if action == 'add':
            new_count = current_count + scrap_count
        else:  # subtract
            new_count = max(0, current_count - scrap_count)
        
        # Update scrap count
        conn.execute('UPDATE scrap_materials SET scrap_count = ?, last_updated = ? WHERE material_id = ?',
                   (new_count, datetime.now(), material_id))
        
        conn.commit()
        flash('Scrap count updated successfully')
    else:
        flash('Material not found in scrap tracking')
    
    conn.close()
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/send_scrap', methods=['POST'])
def send_scrap():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    material_id = request.form['material_id']
    
    conn = get_db_connection()
    
    # Mark scrap as sent to head office
    conn.execute('''UPDATE scrap_materials 
                   SET sent_to_head_office = TRUE, sent_date = ?, scrap_count = 0 
                   WHERE material_id = ?''',
                (datetime.now(), material_id))
    
    conn.commit()
    conn.close()
    
    flash('Scrap materials sent to Head Office, Pune')
    return redirect(url_for('admin_dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(host= '0.0.0.0', debug=True)