from flask import Flask, render_template, request, send_file,redirect,url_for,session,flash
from flask_bcrypt import Bcrypt
import pymysql
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.lib import colors
import io
import os

app = Flask(__name__)
bcrypt=Bcrypt(app)
app.secret_key=os.environ.get("FLASK_SECRET_KEY")
# ---------------- DB CONNECTION ----------------
def get_db_connection():
    return pymysql.connect(
        host="localhost",
        user="root",
        password=os.environ.get("DB_PASSWORD"),
        database="flaskdb" 
    )
#-----------------------SIGNUP
@app.route('/signup',methods=['GET','POST'])
def signup():
    if request.method=='GET':
        return render_template('signup.html')
    name=request.form['name']
    email=request.form['email']
    phone=request.form['phone']
    password=request.form['password'].encode('utf-8')
    hashed_pwd=bcrypt.generate_password_hash(password).decode('utf-8')
    conn=get_db_connection()
    cursor=conn.cursor()
    try:
        cursor.execute("INSERT INTO users (name,email,phone,user_password) VALUES(%s,%s,%s,%s)",(name,email,phone,hashed_pwd))
        conn.commit()
    except:
        return "<h3>User already exists</h3>"
    finally:
        conn.close()
    return redirect(url_for('signin'))
#------------------------DOMAINS-------------------
@app.route("/domains")
def domain():
    return render_template('domains.html')
#-----------------------SIGNIN
# @app.route('/signin',methods=['GET','POST'])
# def signin():
#     # ADD THIS AT THE TOP
#     if 'user' in session:
#         next_page = request.args.get('next')
#         return redirect(next_page or url_for('home'))
    
#     if request.method=='GET':
#         return render_template('signin.html')
#     email=request.form['email']
#     password=request.form['password']
#     conn=get_db_connection()
#     cursor=conn.cursor()
#     cursor.execute("SELECT id,role,user_password FROM users WHERE email=%s",(email,))
#     user=cursor.fetchone()
#     conn.close()
#     if not user:
#         return redirect(url_for('signin'))
#     stored_hash=user[2]
#     if not bcrypt.check_password_hash(stored_hash,password):
#         return redirect(url_for('signin'))
#     session['user_id'] = user[0]
#     session['role'] = user[1]
#     if user[1]=="admin":
#         return redirect(url_for('admin'))
#     return redirect(url_for('home'))
@app.route('/signin', methods=['GET', 'POST'])
def signin():
    # ✅ If already logged in, skip signin
    if 'user_id' in session:
        next_page = request.args.get('next')
        return redirect(next_page or url_for('home'))

    # Show signin page
    if request.method == 'GET':
        return render_template('signin.html')

    # ---- POST (login logic) ----
    email = request.form['email']
    password = request.form['password']

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, role, user_password FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()
    conn.close()

    if not user:
        return redirect(url_for('signin'))

    stored_hash = user[2]
    if not bcrypt.check_password_hash(stored_hash, password):
        return render_template('signin.html',error="Invalid Credentials!")

    # ✅ Login success
    session['user_id'] = user[0]
    session['role'] = user[1]

    # ✅ Get where user originally wanted to go
    next_page = request.args.get('next')

    # Admin handling stays same
    if user[1] in ["admin","organizer"]:
        return redirect(url_for('admin'))

    # ✅ Redirect properly
    return redirect(next_page or url_for('home'))

#----------------HOME-PAGE-----------------------
@app.route('/')
def home():
    return render_template('home.html')
@app.route('/about')
def about():
    return render_template('about.html')
#----------------BLOG_PAGE-----------------
@app.route('/events')
def events():
    event_type = request.args.get('type','technical')

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, details, venue,
            start_date, end_date,
            duration, team_size
        FROM events
        WHERE domain=%s
    """, (event_type,))
    events = cursor.fetchall()
    conn.close()

    return render_template('events.html',events=events,event_type=event_type)

#-----------event_details-------------------
# @app.route('/event/<event_name>')
# def event_detail(event_name):
#     if 'user_id' not in session:
#         return redirect(url_for('signin'))
#     return render_template('domains.html')


#-----------REGISTER_PAGE-------------------
@app.route('/register')
def register_page():
    if 'user_id' not in session:
        return redirect(url_for('signin'))

    event_id = request.args.get('event_id')

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM events WHERE id=%s", (event_id,))
    event = cursor.fetchone()
    conn.close()
    if not event:
        flash("Event not found or may have been removed.", "error")
        return redirect(url_for('events'))

    return render_template(
        'register.html',
        event_id=event_id,
        event_name=event[0]
    )


#----------------ADMIN----------------------
@app.route('/admin')
def admin():
    if 'user_id' not in session:
       return redirect(url_for('signin'))

    if session.get('role') not in ['admin', 'organizer']:
       return redirect(url_for('home'))

    view = request.args.get('view', 'dashboard')

    conn = get_db_connection()
    cursor = conn.cursor()

    events = []
    users = []

    if view == 'events':
        if session['role'] == 'admin' or 'organizer':
            cursor.execute("""
                SELECT events.id, events.name, events.domain, users.name
                FROM events
                JOIN users ON events.created_by = users.id
            """)
        else:
            cursor.execute("""
                SELECT events.id, events.name, events.domain, users.name
                FROM events
                JOIN users ON events.created_by = users.id
                WHERE created_by=%s
            """, (session['user_id'],))

        events = cursor.fetchall()

    elif view == 'users':
        cursor.execute("""
            SELECT id, name, email, phone, role
            FROM users
        """)
        users = cursor.fetchall()
    stats = {}

    if view == 'dashboard':
        cursor.execute("SELECT COUNT(*) FROM users")
        stats['users'] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM events")
        stats['events'] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM event_registrations")
        stats['registrations'] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM users WHERE role='organizer'")
        stats['organizers'] = cursor.fetchone()[0]

    conn.close()

    return render_template('admin.html',view=view,events=events,users=users,stats=stats)

    

#-------------------Add_event-----------------------------------
@app.route('/admin/add_event', methods=['GET', 'POST'])
def add_event():
    if 'user_id' not in session:
        return redirect(url_for('signin'))

    if request.method == 'POST':
        name = request.form['name']
        domain = request.form['domain']
        details = request.form['details']
        venue = request.form['venue']
        start_date = request.form['start_date']
        end_date = request.form['end_date']
        duration = request.form['duration']
        team_size = request.form['team_size']
        creator = session['user_id']

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO events
            (name, details, venue, start_date, end_date,
             duration, team_size, domain, created_by)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            name, details, venue, start_date, end_date,
            duration, team_size, domain, creator
        ))
        conn.commit()
        conn.close()
        flash("✅ Event created successfully!")
        return render_template("add_event.html")
    return render_template('add_event.html')
#-------------------Delete_event--------------------------------
@app.route('/admin/delete_event/<int:event_id>')
def delete_event(event_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM events WHERE id=%s", (event_id,))
    conn.commit()
    conn.close()
    return redirect('/admin?view=events')
#-------------------Edit_event----------------------------------
@app.route('/admin/edit_event/<int:event_id>', methods=['GET', 'POST'])
def edit_event(event_id):
    user_id = session['user_id']
    role = session['role']

    conn = get_db_connection()
    cursor = conn.cursor()

    # Get event
    cursor.execute("SELECT * FROM events WHERE id=%s", (event_id,))
    event = cursor.fetchone()

    # Permission check
    creator = event[9]   # created_by column

    if role != 'admin' or 'organizer' and creator != user_id:
        conn.close()
        return "Access Denied"

    if request.method == 'POST':
        name = request.form['name']
        domain = request.form['domain']
        details = request.form['details']
        venue = request.form['venue']
        start_date = request.form['start_date']
        end_date = request.form['end_date']
        duration = request.form['duration']
        team_size = request.form['team_size']

        cursor.execute("""
            UPDATE events SET
            name=%s,
            details=%s,
            venue=%s,
            start_date=%s,
            end_date=%s,
            duration=%s,
            team_size=%s,
            domain=%s
            WHERE id=%s
        """, (
            name, details, venue, start_date,
            end_date, duration, team_size,
            domain, event_id
        ))

        conn.commit()
        conn.close()
        return redirect('/admin?view=events')

    conn.close()
    return render_template('edit_event.html', event=event)

#------------------View_registrations---------------------------
@app.route('/admin/registrations/<int:event_id>')
def view_registrations(event_id):
    print("ROLE IN SESSION:", session.get('role'))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM events WHERE id=%s", (event_id,))
    event_name = cursor.fetchone()[0]

    cursor.execute("""
        SELECT user_name, email, phone, college
        FROM event_registrations
        WHERE event_id=%s
    """, (event_id,))
    registrations = cursor.fetchall()

    conn.close()

    return render_template(
        'event_registrations.html',
        event_name=event_name,
        registrations=registrations
    )
#-----------------Assign_Organizer-----------------
@app.route('/admin/make_organizer/<int:user_id>')
def make_organizer(user_id):
    if session.get('role') != 'admin':
        return redirect(url_for('home'))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("UPDATE users SET role='organizer' WHERE id=%s", (user_id,))
    conn.commit()
    conn.close()

    return redirect('/admin?view=users')
#-----------------Revoke_organizer------------------
@app.route('/admin/remove_organizer/<int:user_id>')
def remove_organizer(user_id):
    if session.get('role') != 'admin':
        return redirect(url_for('home'))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("UPDATE users SET role='user' WHERE id=%s", (user_id,))
    conn.commit()
    conn.close()

    return redirect('/admin?view=users')


# ---------------- CERTIFICATE PAGE ----------------
@app.route('/certificate', methods=['GET', 'POST'])
def certificate():
    if request.method == 'GET':
        return render_template('certificate.html')

    email = request.form['email']

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name, college, technical_event, non_technical_event
        FROM event_registrations WHERE email=%s 
    """, (email,))
    data = cursor.fetchone()
    conn.close()

    if not data:
        return "<h2>No registration found</h2>"

    name, college, tech_event, nontech_event = data

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=landscape(A4))
    width, height = landscape(A4)

    def draw_certificate(event_name):
        pdf.setFillColorRGB(1.0, 0.95, 0.8)   # light gold
        pdf.rect(0, 0, width, height, fill=1, stroke=0)
        pdf.setFillColor(colors.black)

        pdf.setLineWidth(4)
        pdf.rect(30, 30, width - 60, height - 60)

        pdf.setLineWidth(1)
        pdf.rect(45, 45, width - 90, height - 90)

        # Header
        pdf.setFont("Times-Bold", 20)
        pdf.drawCentredString(width / 2, height - 120,
                              "RAJALAKSHMI ENGINEERING COLLEGE")

        pdf.setFont("Times-Roman", 14)
        pdf.drawCentredString(width / 2, height - 150,
                              "(An Autonomous Institution)")

        naac_logo = os.path.join(app.root_path, "static", "naac.png")
        aicte_logo = os.path.join(app.root_path, "static", "AICTE-logo.jpg")
        sign1 = os.path.join(app.root_path, "static", "sign 1.png")
        sign2 = os.path.join(app.root_path, "static", "sign 2.png")

        pdf.drawImage(naac_logo, width - 200, height - 180,
                      width=100, height=80, mask='auto')

        pdf.drawImage(aicte_logo, 80, height - 180,
                      width=80, height=80, mask='auto')
        
        pdf.drawImage(sign1, 80, (height/2)/2,
                      width=80, height=80, mask='auto')
        
        pdf.drawImage(sign2, width-200, (height/2)/2,
                      width=80, height=80, mask='auto')
        pdf.setFont("Times-Bold", 28)
        pdf.drawCentredString(width / 2, height - 260,
                              "CERTIFICATE OF PARTICIPATION")

        pdf.setFont("Times-Roman", 16)
        pdf.drawCentredString(width / 2, height - 320,
                              "This is to certify that")

        pdf.setFont("Times-Bold", 22)
        pdf.drawCentredString(width / 2, height - 360, name)

        pdf.setFont("Times-Roman", 16)
        pdf.drawCentredString(width / 2, height - 400,
                              "has successfully participated in")

        pdf.setFont("Times-Bold", 18)
        pdf.drawCentredString(width / 2, height - 440, event_name)

        pdf.setFont("Times-Roman", 14)
        pdf.drawCentredString(width / 2, height - 480,
                              f"Conducted by {college}")

        pdf.setFont("Times-Roman", 12)
        pdf.drawString(80, 140, "Program Coordinator")
        pdf.drawString(width - 200, 140, "Head of the Institution")

        pdf.showPage()

    if tech_event != "Not Interested":
        draw_certificate(tech_event)

    if nontech_event != "Not Interested":
        draw_certificate(nontech_event)

    pdf.save()
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="Certificates.pdf",
        mimetype="application/pdf"
    )

#-----------------REGISTRATION SUCCESS
@app.route('/registered', methods=['POST'])
def registered():
    if "user_id" not in session:
        return redirect(url_for('signin'))

    name = request.form['name']
    phone = request.form['phone']
    email = request.form['email']
    college = request.form['college']
    event_id = request.form['event_id']

    conn = get_db_connection()
    cursor = conn.cursor()

    # prevent duplicate registration for same event
    cursor.execute("""
        SELECT 1 FROM event_registrations
        WHERE email=%s AND event_id=%s
    """, (email, event_id))

    if cursor.fetchone():
        conn.close()
        return "<h3>You already registered for this event</h3>"

    cursor.execute("""
        INSERT INTO event_registrations
        (user_name, phone, email, college, event_id)
        VALUES (%s,%s,%s,%s,%s)
    """, (name, phone, email, college, event_id))

    conn.commit()
    conn.close()

    return render_template('success.html')

#----------------LOGOUT
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('signin'))


if __name__ == '__main__':
    app.run(debug=True)