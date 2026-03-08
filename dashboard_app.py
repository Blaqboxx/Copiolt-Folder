from flask import Flask, render_template_string, request, redirect, url_for, session
import os
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Simple user store (for demo)
USER = {
    "username": "admin",
    "password_hash": generate_password_hash("changeme123")
}

# Basic login page
LOGIN_PAGE = '''
<!DOCTYPE html>
<html>
<head><title>Login</title></head>
<body>
<h2>Login</h2>
<form method="post">
  Username: <input name="username"><br>
  Password: <input name="password" type="password"><br>
  <input type="submit" value="Login">
</form>
{% if error %}<p style="color:red;">{{ error }}</p>{% endif %}
</body>
</html>
'''

# Dashboard page
DASHBOARD_PAGE = '''
<!DOCTYPE html>
<html>
<head><title>Dashboard</title></head>
<body>
<h2>Secure Dashboard</h2>
<p>Welcome, {{ username }}!</p>
<a href="/logout">Logout</a>
</body>
</html>
'''

@app.route('/', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username == USER['username'] and check_password_hash(USER['password_hash'], password):
            session['username'] = username
            return redirect(url_for('dashboard'))
        else:
            error = 'Invalid credentials.'
    return render_template_string(LOGIN_PAGE, error=error)

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
    return render_template_string(DASHBOARD_PAGE, username=session['username'])

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))

if __name__ == '__main__':
    # Enable HTTPS with SSL context
    ssl_context = ('cert.pem', 'key.pem')
    app.run(host='0.0.0.0', port=5000, debug=True, ssl_context=ssl_context)
