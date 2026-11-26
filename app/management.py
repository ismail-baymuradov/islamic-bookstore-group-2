"""Catalogue administration, customer records and transactional checkout."""
from decimal import Decimal, InvalidOperation
import psycopg
from psycopg.types.json import Jsonb
from flask import abort, flash, g, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash
from db import connect

# All SQL identifiers below are application constants, never request-supplied values.
# Field format: name, label, input type, required, fixed choices.
def field(name, label, kind='text', required=False, choices=()):
    return dict(name=name, label=label, kind=kind, required=required, choices=choices)

RESOURCES = {
    'contributors': ('contributor', 'contributor_id', 'Contributors', [field('full_name','Full name',required=True),field('alternative_name','Alternative name'),field('birth_year','Birth year','positive'),field('death_year','Death year','positive')]),
    'categories': ('category','category_id','Categories',[field('name_en','English name',required=True),field('name_ar','Arabic name',required=True),field('description','Description','textarea')]),
    'publishers': ('publisher','publisher_id','Publishers',[field('publisher_name','Publisher name',required=True),field('country','Country')]),
    'editions': ('edition','edition_id','Editions',[field('work_id','Work','work',True),field('publisher_id','Publisher','publisher',True),field('published_title','Published title',required=True),field('publication_language','Publication language',required=True),field('publication_year','Publication year','positive'),field('edition_designation','Edition designation'),field('format','Format',required=True),field('expected_volume_count','Expected volumes','positive',True)]),
    'volumes': ('volume','volume_id','Inventory',[field('edition_id','Edition','edition',True),field('volume_number','Volume number','positive',True),field('volume_title','Volume title'),field('isbn','ISBN'),field('selling_price','Price','price',True),field('stock_quantity','Stock','nonnegative',True)]),
    'customers': ('customer','customer_id','Customers',[field('full_name','Full name',required=True),field('email','Email','email'),field('phone','Phone')]),
    'accounts': ('user_account','user_id','Accounts',[field('username','Username',required=True),field('display_name','Display name',required=True),field('role','Role','select',True,('administrator','sales_employee')),field('is_active','Active','bool'),field('password','Password','password')]),
}
IMMUTABLE = {'editions': {'work_id','publication_language'}, 'volumes': {'edition_id','volume_number','stock_quantity'}}
ROLES = {'work': ('author','co_author','compiler','commentator','editor','annotator'), 'edition': ('translator','editor','annotator','commentator','reviewer','compiler')}


def resource(name):
    if name not in RESOURCES:
        abort(404)
    if name != 'customers' and g.user['role'] != 'administrator':
        abort(403)
    return RESOURCES[name]


def integer(value, minimum=1):
    n = int(value)
    if n < minimum or n > 2147483647:
        raise ValueError('Invalid quantity or number.')
    return n


def parse_value(f):
    name, kind = f['name'], f['kind']
    if kind == 'bool':
        return request.form.get(name) == '1'
    value = request.form.get(name,'').strip()
    if not value:
        if f['required']:
            raise ValueError('Complete the required fields.')
        return None
    if kind in ('positive','nonnegative','work','publisher','edition'):
        return integer(value, 0 if kind == 'nonnegative' else 1)
    if kind == 'price':
        amount = Decimal(value)
        if not amount.is_finite() or not 0 < amount < Decimal('10000000000') or amount != amount.quantize(Decimal('.01')):
            raise ValueError('Enter a positive price with up to two decimal places.')
        return amount
    if kind == 'select' and value not in f['choices']:
        raise ValueError('Invalid selection.')
    return value


def register(app, login_required, admin_required):
    @app.get('/manage/<name>')
    @login_required
    def manage_list(name):
        table, pk, title, fields = resource(name)
        columns = [f for f in fields if f['kind'] != 'password']
        # Select only visible fields; never send hashes to templates.
        projection = ','.join([pk] + [f['name'] for f in columns])
        with connect() as conn:
            rows = conn.execute(f'SELECT {projection} FROM {table} ORDER BY {pk}').fetchall()
            labels = {}
            if name in ('editions','volumes'):
                labels['work_id'] = {r['work_id']:r['original_title'] for r in conn.execute('SELECT work_id,original_title FROM work')}
                labels['publisher_id'] = {r['publisher_id']:r['publisher_name'] for r in conn.execute('SELECT publisher_id,publisher_name FROM publisher')}
                labels['edition_id'] = {r['edition_id']:r['published_title'] for r in conn.execute('SELECT edition_id,published_title FROM edition')}
        return render_template('manage_list.html',name=name,pk=pk,title=title,fields=columns,rows=rows,labels=labels)

    @app.route('/manage/<name>/new',methods=['GET','POST'])
    @app.route('/manage/<name>/<int:row_id>/edit',methods=['GET','POST'])
    @login_required
    def manage_form(name,row_id=None):
        table, pk, title, fields = resource(name)
        locked = IMMUTABLE.get(name,set()) if row_id is not None else set()
        with connect() as conn:
            projection = ','.join([pk]+[f['name'] for f in fields if f['kind']!='password'])
            row = conn.execute(f'SELECT {projection} FROM {table} WHERE {pk}=%s',(row_id,)).fetchone() if row_id is not None else ({'is_active':True} if name=='accounts' else {'stock_quantity':0} if name=='volumes' else {})
            if row is None: abort(404)
            choices = {
                'work':conn.execute('SELECT work_id AS id,original_title AS label FROM work ORDER BY original_title').fetchall(),
                'publisher':conn.execute('SELECT publisher_id AS id,publisher_name AS label FROM publisher ORDER BY publisher_name').fetchall(),
                'edition':conn.execute('SELECT edition_id AS id,published_title || \' (#\' || edition_id || \')\' AS label FROM edition ORDER BY published_title').fetchall(),
            }
        if request.method=='POST':
            values={}
            try:
                for f in fields:
                    k=f['name']
                    if k in locked or f['kind']=='password': continue
                    row[k]=request.form.get(k,'') if f['kind']!='bool' else request.form.get(k)=='1'
                    values[k]=parse_value(f)
                if name=='accounts':
                    password=request.form.get('password','')
                    if row_id is None or password:
                        if not 8<=len(password)<=256: raise ValueError('Password must contain 8 to 256 characters.')
                        values['password_hash']=generate_password_hash(password,method='pbkdf2:sha256:600000')
                    if row_id==g.user['user_id'] and (not values['is_active'] or values['role']!='administrator'):
                        raise ValueError('You cannot deactivate or demote your own account.')
                with connect() as conn:
                    if name=='accounts':
                        # Serialize changes that could remove the last active administrator.
                        conn.execute('LOCK TABLE user_account IN SHARE ROW EXCLUSIVE MODE')
                        actor=conn.execute('SELECT role,is_active FROM user_account WHERE user_id=%s',(g.user['user_id'],)).fetchone()
                        if not actor or not actor['is_active'] or actor['role']!='administrator': abort(403)
                    keys=list(values)
                    if row_id is None:
                        saved=conn.execute(f'INSERT INTO {table} ({",".join(keys)}) VALUES ({",".join(["%s"]*len(keys))}) RETURNING {pk}',list(values.values())).fetchone()
                    else:
                        saved=conn.execute(f'UPDATE {table} SET '+','.join(k+'=%s' for k in keys)+f' WHERE {pk}=%s RETURNING {pk}',list(values.values())+[row_id]).fetchone()
                        if saved is None: abort(404)
                    if name=='accounts' and not conn.execute("SELECT 1 FROM user_account WHERE role='administrator' AND is_active LIMIT 1").fetchone():
                        raise ValueError('At least one active administrator is required.')
                flash('Record saved.')
                return redirect(url_for('manage_list',name=name))
            except (ValueError,InvalidOperation) as e:
                flash(str(e) if isinstance(e,ValueError) and str(e) in ('Invalid quantity or number.','Complete the required fields.','Enter a positive price with up to two decimal places.','Invalid selection.','Password must contain 8 to 256 characters.','You cannot deactivate or demote your own account.','At least one active administrator is required.') else 'Check the entered values.','error')
            except psycopg.Error as e:
                app.logger.warning('Record write rejected: %s',e.sqlstate)
                flash('Record could not be saved. Check constraints and referenced records.','error')
        return render_template('manage_form.html',name=name,title=title,fields=fields,row=row,row_id=row_id,locked=locked,choices=choices)

    @app.post('/manage/<name>/<int:row_id>/delete')
    @admin_required
    def manage_delete(name,row_id):
        table,pk,_,_=resource(name)
        if name=='accounts': abort(403)
        try:
            with connect() as conn:
                if conn.execute(f'DELETE FROM {table} WHERE {pk}=%s',(row_id,)).rowcount==0: abort(404)
            flash('Record deleted.')
        except psycopg.Error as e:
            app.logger.warning('Delete rejected: %s',e.sqlstate)
            flash('Record cannot be deleted because it is referenced or required.','error')
        return redirect(url_for('manage_list',name=name))

    @app.post('/inventory/<int:volume_id>/restock')
    @admin_required
    def restock(volume_id):
        try:
            quantity=integer(request.form.get('quantity',''))
            with connect() as conn:
                if conn.execute('UPDATE volume SET stock_quantity=stock_quantity+%s WHERE volume_id=%s',(quantity,volume_id)).rowcount==0: abort(404)
            flash('Inventory replenished.')
        except (ValueError,psycopg.Error): flash('Invalid restock quantity.','error')
        return redirect(url_for('manage_list',name='volumes'))

    @app.route('/contributions/<kind>/<int:parent_id>',methods=['GET','POST'])
    @admin_required
    def contributions(kind,parent_id):
        if kind not in ROLES: abort(404)
        pk=kind+'_id'; table=kind+'_contributor'; title_field='original_title' if kind=='work' else 'published_title'
        with connect() as conn:
            parent=conn.execute(f'SELECT {pk}, {title_field} AS title FROM {kind} WHERE {pk}=%s',(parent_id,)).fetchone()
            if not parent: abort(404)
        if request.method=='POST':
            try:
                cid=integer(request.form.get('contributor_id','')); role=request.form.get('role',''); action=request.form.get('action')
                if role not in ROLES[kind] or action not in ('add','remove'): abort(400)
                with connect() as conn:
                    if action=='add': conn.execute(f'INSERT INTO {table} ({pk},contributor_id,contribution_role) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING',(parent_id,cid,role))
                    else: conn.execute(f'DELETE FROM {table} WHERE {pk}=%s AND contributor_id=%s AND contribution_role=%s',(parent_id,cid,role))
                flash('Contribution updated.')
            except (ValueError,psycopg.Error): flash('Invalid contribution.','error')
            return redirect(url_for('contributions',kind=kind,parent_id=parent_id))
        with connect() as conn:
            people=conn.execute('SELECT contributor_id,full_name FROM contributor ORDER BY full_name').fetchall()
            assigned=conn.execute(f'SELECT c.contributor_id,c.full_name,r.contribution_role FROM {table} r JOIN contributor c USING(contributor_id) WHERE r.{pk}=%s ORDER BY c.full_name,r.contribution_role',(parent_id,)).fetchall()
        return render_template('contributions.html',parent=parent,people=people,assigned=assigned,roles=ROLES[kind])

    @app.get('/customers/<int:customer_id>/history')
    @login_required
    def customer_history(customer_id):
        with connect() as conn:
            customer=conn.execute('SELECT * FROM customer WHERE customer_id=%s',(customer_id,)).fetchone()
            if not customer: abort(404)
            rows=conn.execute('SELECT * FROM v_customer_history WHERE customer_id=%s ORDER BY sale_datetime DESC,sale_id DESC,volume_id',(customer_id,)).fetchall()
        return render_template('customer_history.html',customer=customer,rows=rows)

    @app.route('/sales/new',methods=['GET','POST'])
    @login_required
    def checkout():
        if request.method=='POST':
            try:
                customer_id=integer(request.form['customer_id']) if request.form.get('customer_id') else None
                items=[]; sets=[]
                for key,vals in request.form.lists():
                    for prefix,ident,target in [('item_','volume_id',items),('set_','edition_id',sets)]:
                        if key.startswith(prefix):
                            if len(vals)!=1: raise ValueError('Invalid request')
                            qty=integer(vals[0] or '0',0)
                            if qty: target.append({ident:integer(key[len(prefix):]),'quantity':qty})
                if not items and not sets: raise ValueError('Empty sale')
                with connect() as conn:
                    sale_id=conn.execute('SELECT record_sale(%s,%s,%s,%s) AS id',(g.user['user_id'],customer_id,Jsonb(items),Jsonb(sets))).fetchone()['id']
                flash('Sale completed.')
                return redirect(url_for('sale_detail',sale_id=sale_id))
            except ValueError: flash('Select at least one product and enter valid quantities.','error')
            except psycopg.OperationalError:
                # A lost connection during COMMIT can make the outcome uncertain.
                app.logger.warning('Checkout connection interrupted')
                flash('Connection interrupted. Check sales history before retrying.','error')
                return redirect(url_for('sales'))
            except psycopg.Error as e:
                app.logger.warning('Checkout rejected: %s',e.sqlstate)
                flash('Sale rejected. Check stock, collection completeness and customer details. No changes were saved.','error')
        with connect() as conn:
            customers=conn.execute('SELECT customer_id,full_name FROM customer ORDER BY full_name').fetchall()
            volumes=conn.execute('SELECT * FROM v_catalogue ORDER BY published_title,volume_number').fetchall()
            sets=conn.execute('SELECT * FROM v_collection_availability ORDER BY published_title').fetchall()
        return render_template('checkout.html',customers=customers,volumes=volumes,sets=sets)

    @app.get('/sales')
    @login_required
    def sales():
        with connect() as conn:
            rows=conn.execute('SELECT s.*,c.full_name,u.display_name FROM v_sale_totals s LEFT JOIN customer c USING(customer_id) JOIN user_account u USING(user_id) ORDER BY sale_datetime DESC,sale_id DESC').fetchall()
        return render_template('sales.html',rows=rows)

    @app.get('/sales/<int:sale_id>')
    @login_required
    def sale_detail(sale_id):
        with connect() as conn:
            sale=conn.execute('SELECT s.*,c.full_name,u.display_name FROM v_sale_totals s LEFT JOIN customer c USING(customer_id) JOIN user_account u USING(user_id) WHERE sale_id=%s',(sale_id,)).fetchone()
            if not sale: abort(404)
            rows=conn.execute('SELECT si.*, e.published_title,v.volume_number,si.quantity*si.unit_price AS subtotal FROM sale_item si JOIN volume v USING(volume_id) JOIN edition e USING(edition_id) WHERE sale_id=%s ORDER BY si.saleitem_id',(sale_id,)).fetchall()
        return render_template('sale_detail.html',sale=sale,rows=rows)
