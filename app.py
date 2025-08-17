from flask import Flask, render_template, redirect, url_for, request, session, flash
from flask_sqlalchemy import SQLAlchemy
from config import Config
from functools import wraps

app = Flask(__name__)
app.config.from_object(Config)
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    contact = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    password = db.Column(db.String(128), nullable=False)
    listings = db.relationship('Listing', backref='producer', lazy=True)

class Listing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    type = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    price = db.Column(db.Float, nullable=True)
    location = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(20), default='open')
    transactions = db.relationship('Transaction', backref='listing', lazy=True)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    listing_id = db.Column(db.Integer, db.ForeignKey('listing.id'), nullable=False)
    recycler_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='interested')

def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            if role and session['role'] != role:
                flash('Unauthorized action')
                return redirect(url_for('home'))
            return f(*args, **kwargs)
        return decorated
    return decorator

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        user = User(
            name=request.form['name'],
            contact=request.form['contact'],
            role=request.form['role'],
            password=request.form['password']
        )
        db.session.add(user)
        db.session.commit()
        flash('Registration successful. Please log in.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(contact=request.form['contact'], password=request.form['password']).first()
        if user:
            session['user_id'] = user.id
            session['role'] = user.role
            return redirect(url_for('dashboard'))
        flash('Invalid credentials.')
    return render_template('login.html')

@app.route('/dashboard')
@login_required()
def dashboard():
    role = session['role']
    if role == 'producer':
        listings = Listing.query.filter_by(user_id=session['user_id']).all()
        return render_template('dashboard_producer.html', listings=listings)
    elif role == 'recycler':
        listings = Listing.query.filter_by(status='open').all()
        return render_template('dashboard_recycler.html', listings=listings)
    elif role == 'admin':
        users = User.query.all()
        listings = Listing.query.all()
        confirmed = Transaction.query.filter_by(status='confirmed').count()
        pending = Transaction.query.filter_by(status='interested').count()
        return render_template('dashboard_admin.html', users=users, listings=listings,
                               confirmed=confirmed, pending=pending)
    return redirect(url_for('home'))

@app.route('/add-listing', methods=['GET','POST'])
@login_required('producer')
def add_listing():
    if request.method == 'POST':
        ls = Listing(
            user_id=session['user_id'],
            type=request.form['type'],
            quantity=request.form['quantity'],
            price=request.form.get('price') or 0,
            location=request.form['location']
        )
        db.session.add(ls)
        db.session.commit()
        flash('Listing added!')
        return redirect(url_for('dashboard'))
    return render_template('listing_form.html')

@app.route('/edit-listing/<int:list_id>', methods=['GET','POST'])
@login_required('producer')
def edit_listing(list_id):
    ls = Listing.query.get_or_404(list_id)
    if ls.user_id != session['user_id']:
        flash('Unauthorized')
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        ls.type = request.form['type']
        ls.quantity = request.form['quantity']
        ls.price = request.form.get('price') or 0
        ls.location = request.form['location']
        db.session.commit()
        flash('Listing updated.')
        return redirect(url_for('dashboard'))
    return render_template('edit_listing.html', listing=ls)

@app.route('/listings')
@login_required('recycler')
def listings():
    q = Listing.query.filter_by(status='open')
    type_filter = request.args.get('type')
    location_filter = request.args.get('location')
    if type_filter:
        q = q.filter_by(type=type_filter)
    if location_filter:
        q = q.filter_by(location=location_filter)
    items = q.all()
    return render_template('listings.html', listings=items)

@app.route('/interest/<int:listing_id>')
@login_required('recycler')
def interest(listing_id):
    tx = Transaction(listing_id=listing_id, recycler_id=session['user_id'])
    db.session.add(tx)
    db.session.commit()
    flash('Interest recorded.')
    return redirect(url_for('dashboard'))

@app.route('/pending')
@login_required('producer')
def pending():
    listings = Listing.query.filter_by(user_id=session['user_id']).all()
    transactions = [(l, tx) for l in listings for tx in l.transactions if tx.status == 'interested']
    return render_template('pending.html', items=transactions)

@app.route('/confirm/<int:tx_id>')
@login_required('producer')
def confirm(tx_id):
    tx = Transaction.query.get_or_404(tx_id)
    tx.status = 'confirmed'
    db.session.commit()
    flash('Transaction confirmed.')
    return redirect(url_for('pending'))

@app.route('/profile', methods=['GET','POST'])
@login_required()
def profile():
    user = User.query.get(session['user_id'])
    if request.method == 'POST':
        user.name = request.form['name']
        user.contact = request.form['contact']
        db.session.commit()
        flash('Profile updated.')
    return render_template('profile.html', user=user)

@app.route('/contact', methods=['GET','POST'])
def contact():
    if request.method == 'POST':
        flash('Thank you—we’ll get back to you soon.')
        return redirect(url_for('contact'))
    return render_template('contact.html')

@app.route('/feed')
def feed():
    feed = []
    recent_listings = Listing.query.order_by(Listing.id.desc()).limit(5).all()
    for l in recent_listings:
        feed.append({'type': 'new_listing', 'user': l.producer.name, 'data': l})
    recent_txs = Transaction.query.order_by(Transaction.id.desc()).limit(5).all()
    for tx in recent_txs:
        feed.append({'type': tx.status, 'user': tx.recycler_id, 'data': tx})
    feed.sort(key=lambda x: getattr(x['data'], 'id', 0), reverse=True)
    return render_template('feed.html', feed=feed)

@app.route('/delete_user/<int:user_id>')
@login_required('admin')
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    flash('User deleted.')
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)







@app.route('/delete_listing/<int:list_id>')
@login_required('admin')
def delete_listing(list_id):
    listing = Listing.query.get_or_404(list_id)
    db.session.delete(listing)
    db.session.commit()
    flash('Listing deleted.')
    return redirect(url_for('dashboard'))



if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("\nRegistered routes:")
        for rule in app.url_map.iter_rules():
            print(rule.endpoint, rule.rule)
    app.run(debug=True)


