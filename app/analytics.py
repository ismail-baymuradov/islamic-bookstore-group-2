"""Read-only bookstore reporting and inventory analytics."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from flask import abort, render_template, request
from db import connect

STORE_ZONE = ZoneInfo('Europe/Istanbul')


def period_bounds(start, end):
    """Convert inclusive local calendar dates to half-open timestamp bounds."""
    lower = date.fromisoformat(start) if start else None
    upper = date.fromisoformat(end) if end else None
    if lower and upper and lower > upper:
        raise ValueError('Invalid date range')
    return (datetime.combine(lower, time.min, STORE_ZONE) if lower else None,
            datetime.combine(upper + timedelta(days=1), time.min, STORE_ZONE) if upper else None)


def register(app, admin_required):
    @app.get('/analytics')
    @admin_required
    def analytics():
        start, end = request.args.get('start', ''), request.args.get('end', '')
        try:
            lower, upper = period_bounds(start, end)
        except (ValueError, OverflowError):
            abort(400)
        conditions, params = [], []
        if lower:
            conditions.append('sale_datetime >= %s'); params.append(lower)
        if upper:
            conditions.append('sale_datetime < %s'); params.append(upper)
        where = ' AND '.join(conditions) or 'TRUE'
        # The filter contains only fixed SQL fragments; all dates are bound parameters.
        with connect() as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            summary = conn.execute('SELECT count(*) AS sales, COALESCE(sum(total_amount),0) AS revenue, COALESCE(sum(units_sold),0) AS units FROM v_sale_totals WHERE ' + where, params).fetchone()
            counts = conn.execute('''SELECT (SELECT count(*) FROM work) AS works,
                (SELECT count(*) FROM edition) AS editions,
                (SELECT count(*) FROM volume WHERE stock_quantity > 0) AS available,
                (SELECT COALESCE(sum(stock_quantity),0) FROM volume) AS copies''').fetchone()
            # Reuse the existing reporting views for all-time totals. Date-filtered reports
            # aggregate sale items against the same half-open period as the summary.
            if not conditions:
                works = conn.execute('SELECT * FROM v_work_sales ORDER BY units_sold DESC,work_id').fetchall()
                editions = conn.execute('SELECT * FROM v_edition_sales ORDER BY units_sold DESC,edition_id').fetchall()
                languages = conn.execute('SELECT * FROM v_language_sales ORDER BY revenue DESC,publication_language').fetchall()
            else:
                base = '''WITH period_items AS (SELECT si.volume_id,si.quantity,si.unit_price FROM sale_item si JOIN sale s USING(sale_id) WHERE ''' + where + ') '
                works = conn.execute(base + '''SELECT w.work_id,w.original_title,COALESCE(sum(i.quantity),0) AS units_sold,COALESCE(sum(i.quantity*i.unit_price),0) AS revenue
                    FROM work w LEFT JOIN edition e USING(work_id) LEFT JOIN volume v USING(edition_id)
                    LEFT JOIN period_items i USING(volume_id) GROUP BY w.work_id ORDER BY units_sold DESC,w.work_id''', params).fetchall()
                editions = conn.execute(base + '''SELECT e.edition_id,e.published_title,e.publication_language,COALESCE(sum(i.quantity),0) AS units_sold,COALESCE(sum(i.quantity*i.unit_price),0) AS revenue
                    FROM edition e LEFT JOIN volume v USING(edition_id) LEFT JOIN period_items i USING(volume_id)
                    GROUP BY e.edition_id ORDER BY units_sold DESC,e.edition_id''', params).fetchall()
                languages = conn.execute(base + '''SELECT e.publication_language,COALESCE(sum(i.quantity),0) AS units_sold,COALESCE(sum(i.quantity*i.unit_price),0) AS revenue
                    FROM edition e LEFT JOIN volume v USING(edition_id) LEFT JOIN period_items i USING(volume_id)
                    GROUP BY e.publication_language ORDER BY revenue DESC,e.publication_language''', params).fetchall()
            low = conn.execute('SELECT * FROM v_low_stock ORDER BY stock_quantity,volume_id').fetchall()
            unsold = conn.execute('SELECT volume_id, published_title, volume_number, stock_quantity FROM v_unsold_products ORDER BY edition_id,volume_number').fetchall()
            collections = conn.execute('SELECT * FROM v_collection_availability ORDER BY missing_volumes DESC,complete_sets_available,edition_id').fetchall()
        peak = max((r['revenue'] for r in languages), default=0)
        for row in languages:
            row['percent'] = float(row['revenue'] / peak * 100) if peak else 0
        return render_template('analytics.html', summary=summary, counts=counts, works=works,
                               editions=editions, languages=languages, low=low, unsold=unsold,
                               collections=collections, start=start, end=end)
