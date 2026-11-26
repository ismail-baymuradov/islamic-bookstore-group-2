import hmac
import os
import secrets
from functools import wraps

import psycopg
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from db import connect
from i18n import AR

app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ['SECRET_KEY'], SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE') == '1',
                  MAX_CONTENT_LENGTH=64 * 1024)
LEVELS = ('beginner', 'intermediate', 'advanced', 'unclassified')


@app.before_request
def load_session():
    g.lang = session.get('lang', 'en')
    g.user = None
    if 'csrf' not in session:
        session['csrf'] = secrets.token_urlsafe(32)
    if request.method == 'POST':
        if not hmac.compare_digest(session['csrf'], request.form.get('csrf', '')):
            abort(400)
    if session.get('user_id') is not None:
        with connect() as conn:
            g.user = conn.execute('SELECT user_id, username, display_name, role FROM user_account WHERE user_id=%s AND is_active', (session['user_id'],)).fetchone()
        if g.user is None:
            session.pop('user_id', None)


@app.context_processor
def interface():
    return dict(t=lambda text: AR.get(text, text) if g.lang == 'ar' else text,
                lang=g.lang, csrf=session.get('csrf', ''), levels=LEVELS)


def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if g.user is None:
            destination = request.endpoint if request.endpoint in ('catalogue', 'scholars') else None
            return redirect(url_for('login', next=destination))
        return fn(*args, **kwargs)
    return wrapped


def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if g.user['role'] != 'administrator':
            abort(403)
        return fn(*args, **kwargs)
    return wrapped


@app.route('/login', methods=['GET', 'POST'])
def login():
    destination = request.args.get('next')
    destination = destination if destination in ('catalogue', 'scholars') else 'home'
    if g.user is not None:
        return redirect(url_for(destination))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        with connect() as conn:
            user = conn.execute('SELECT user_id, password_hash, is_active FROM user_account WHERE username=%s', (username,)).fetchone()
        if user and user['is_active'] and check_password_hash(user['password_hash'], password):
            session.clear()
            session.update(user_id=user['user_id'], lang=g.lang, csrf=secrets.token_urlsafe(32))
            return redirect(url_for(destination))
        flash('Invalid credentials or inactive account.', 'error')
    return render_template('login.html')


@app.post('/logout')
def logout():
    lang = g.lang
    session.clear()
    session['lang'] = lang
    session['signed_out'] = True
    return redirect(url_for('farewell'))


@app.get('/farewell')
def farewell():
    if g.user is not None or not session.get('signed_out'):
        return redirect(url_for('home'))
    return render_template('farewell.html')


@app.post('/language')
def language():
    lang = request.form.get('lang')
    if lang not in ('en', 'ar'):
        abort(400)
    session['lang'] = lang
    # Redirect only to known local pages, never an arbitrary external URL.
    destination = request.form.get('destination')
    if destination in ('home', 'login', 'farewell', 'catalogue', 'scholars', 'analytics'):
        return redirect(url_for(destination))
    return redirect(url_for('home' if g.user else 'login'))


@app.get('/')
def home():
    categories, counts = [], None
    if g.user is not None:
        with connect() as conn:
            categories = conn.execute("""SELECT c.category_id,c.name_en,c.name_ar,count(wc.work_id) AS work_count
                FROM category c LEFT JOIN work_category wc USING(category_id)
                GROUP BY c.category_id ORDER BY c.name_en""").fetchall()
            counts = conn.execute("""SELECT (SELECT count(*) FROM work) AS works,
                (SELECT count(*) FROM edition) AS editions,
                (SELECT count(*) FROM volume WHERE stock_quantity>0) AS available""").fetchone()
    return render_template('home.html', categories=categories, counts=counts)


@app.get('/scholars')
@login_required
def scholars():
    with connect() as conn:
        people = conn.execute("""SELECT c.contributor_id,c.full_name,c.alternative_name,c.birth_year,c.death_year,
            (SELECT count(DISTINCT wc.work_id) FROM work_contributor wc WHERE wc.contributor_id=c.contributor_id) AS works,
            (SELECT count(DISTINCT ec.edition_id) FROM edition_contributor ec WHERE ec.contributor_id=c.contributor_id) AS editions
            FROM contributor c ORDER BY c.full_name,c.contributor_id""").fetchall()
    return render_template('scholars.html', people=people)


@app.get('/catalogue')
@login_required
def catalogue():
    q = request.args.get('q', '').strip()
    category = request.args.get('category', type=int)
    publisher = request.args.get('publisher', type=int)
    contributor = request.args.get('contributor', type=int)
    language = request.args.get('language', '')
    level = request.args.get('level', '')
    in_stock = request.args.get('stock') == '1'
    conditions, params = [], []
    if q:
        pattern = '%' + q + '%'
        conditions.append('''(w.original_title ILIKE %s OR w.alternative_title ILIKE %s OR e.published_title ILIKE %s
          OR EXISTS (SELECT 1 FROM work_contributor wc JOIN contributor c USING(contributor_id)
                      WHERE wc.work_id=w.work_id AND (c.full_name ILIKE %s OR c.alternative_name ILIKE %s))
          OR EXISTS (SELECT 1 FROM edition_contributor ec JOIN contributor c USING(contributor_id)
                      WHERE ec.edition_id=e.edition_id AND (c.full_name ILIKE %s OR c.alternative_name ILIKE %s)))''')
        params.extend([pattern]*7)
    if category is not None:
        conditions.append('EXISTS (SELECT 1 FROM work_category wc WHERE wc.work_id=w.work_id AND wc.category_id=%s)')
        params.append(category)
    if contributor is not None:
        conditions.append('''(EXISTS (SELECT 1 FROM work_contributor wc WHERE wc.work_id=w.work_id AND wc.contributor_id=%s) OR EXISTS (SELECT 1 FROM edition_contributor ec WHERE ec.edition_id=e.edition_id AND ec.contributor_id=%s))''')
        params.extend([contributor, contributor])
    if publisher is not None:
        conditions.append('e.publisher_id=%s'); params.append(publisher)
    if language:
        conditions.append('e.publication_language=%s'); params.append(language)
    if level in LEVELS:
        conditions.append('w.learning_level=%s'); params.append(level)
    if in_stock:
        conditions.append('EXISTS (SELECT 1 FROM volume v WHERE v.edition_id=e.edition_id AND v.stock_quantity>0)')
    where = ' AND '.join(conditions) or 'TRUE'
    with connect() as conn:
        works = conn.execute('''SELECT DISTINCT w.work_id,w.original_title,w.alternative_title,w.learning_level,w.original_language
          FROM work w LEFT JOIN edition e ON e.work_id=w.work_id WHERE ''' + where + ' ORDER BY w.work_id', params).fetchall()
        categories = conn.execute('SELECT * FROM category ORDER BY name_en').fetchall()
        publishers = conn.execute('SELECT * FROM publisher ORDER BY publisher_name').fetchall()
        languages = conn.execute('SELECT DISTINCT publication_language FROM edition ORDER BY publication_language').fetchall()
    return render_template('catalogue.html', works=works, categories=categories, publishers=publishers,
                           languages=languages, filters=dict(q=q,category=category,publisher=publisher,contributor=contributor,language=language,level=level,stock=in_stock))


@app.get('/works/<int:work_id>')
@login_required
def work_detail(work_id):
    with connect() as conn:
        work = conn.execute('SELECT * FROM work WHERE work_id=%s', (work_id,)).fetchone()
        if work is None:
            abort(404)
        categories = conn.execute('SELECT c.* FROM work_category wc JOIN category c USING(category_id) WHERE work_id=%s ORDER BY name_en', (work_id,)).fetchall()
        contributors = conn.execute('SELECT c.*, wc.contribution_role FROM work_contributor wc JOIN contributor c USING(contributor_id) WHERE work_id=%s ORDER BY full_name, contribution_role', (work_id,)).fetchall()
        editions = conn.execute('''SELECT e.*, p.publisher_name,a.complete_sets_available,a.missing_volumes,a.complete_set_price
          FROM edition e JOIN publisher p USING(publisher_id) JOIN v_collection_availability a USING(edition_id)
          WHERE e.work_id=%s ORDER BY e.edition_id''', (work_id,)).fetchall()
        for e in editions:
            e['volumes'] = conn.execute('SELECT * FROM volume WHERE edition_id=%s ORDER BY volume_number', (e['edition_id'],)).fetchall()
            e['contributors'] = conn.execute('SELECT c.*, ec.contribution_role FROM edition_contributor ec JOIN contributor c USING(contributor_id) WHERE edition_id=%s ORDER BY full_name, contribution_role', (e['edition_id'],)).fetchall()
    return render_template('detail.html', work=work,categories=categories,contributors=contributors,editions=editions)


@app.route('/works/new', methods=['GET','POST'])
@app.route('/works/<int:work_id>/edit', methods=['GET','POST'])
@admin_required
def work_form(work_id=None):
    with connect() as conn:
        work = conn.execute('SELECT * FROM work WHERE work_id=%s', (work_id,)).fetchone() if work_id is not None else {}
        if work is None:
            abort(404)
        categories = conn.execute('SELECT * FROM category ORDER BY name_en').fetchall()
        selected = [r['category_id'] for r in conn.execute('SELECT category_id FROM work_category WHERE work_id=%s', (work_id,)).fetchall()] if work_id is not None else []
    if request.method == 'POST':
        fields = ('original_title','alternative_title','description','original_language','learning_level')
        work = {k:request.form.get(k,'').strip() for k in fields}
        selected = request.form.getlist('category', type=int)
        if not selected:
            flash('Select at least one category.', 'error')
        else:
            values = [work[k] or None for k in fields]
            try:
                with connect() as conn:
                    if work_id is None:
                        saved_id = conn.execute('INSERT INTO work(original_title,alternative_title,description,original_language,learning_level) VALUES (%s,%s,%s,%s,%s) RETURNING work_id', values).fetchone()['work_id']
                    else:
                        saved_id = work_id
                        updated = conn.execute('UPDATE work SET original_title=%s,alternative_title=%s,description=%s,original_language=%s,learning_level=%s WHERE work_id=%s RETURNING work_id', values+[work_id]).fetchone()
                        if updated is None:
                            abort(404)
                    conn.execute('DELETE FROM work_category WHERE work_id=%s AND NOT (category_id = ANY(%s))', (saved_id, selected))
                    for cid in set(selected):
                        conn.execute('INSERT INTO work_category(work_id,category_id) VALUES (%s,%s) ON CONFLICT DO NOTHING', (saved_id,cid))
                # Deferred constraints are checked at commit, before reporting success.
                flash('Work saved.')
                return redirect(url_for('work_detail',work_id=saved_id))
            except psycopg.IntegrityError:
                flash('Unable to save. Check the required fields and categories.', 'error')
    return render_template('work_form.html', work=work, work_id=work_id, categories=categories, selected=selected)


@app.post('/works/<int:work_id>/delete')
@admin_required
def delete_work(work_id):
    try:
        with connect() as conn:
            result = conn.execute('DELETE FROM work WHERE work_id=%s', (work_id,))
            if result.rowcount == 0:
                abort(404)
        flash('Work deleted.')
    except psycopg.errors.ForeignKeyViolation:
        flash('Cannot delete a work referenced by an edition.', 'error')
        return redirect(url_for('work_detail', work_id=work_id))
    return redirect(url_for('catalogue'))


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
def request_error(error):
    return render_template('error.html', message={400:'Invalid request',403:'Forbidden',404:'Not found'}[error.code]), error.code


@app.errorhandler(psycopg.OperationalError)
def database_error(error):
    app.logger.error('Database connection or operational failure')
    return render_template('error.html', message='Database unavailable'), 503


from management import register as register_management
register_management(app, login_required, admin_required)

from analytics import register as register_analytics
register_analytics(app, admin_required)
