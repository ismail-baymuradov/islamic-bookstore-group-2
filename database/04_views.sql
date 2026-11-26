-- Reusable catalogue, inventory and sales reporting views.
BEGIN;
SET LOCAL search_path TO public;
CREATE VIEW v_collection_availability AS
SELECT e.edition_id,e.work_id,e.published_title,e.publication_language,e.expected_volume_count,
       count(v.volume_id)::integer AS registered_volumes,
       e.expected_volume_count-count(v.volume_id)::integer AS missing_volumes,
       CASE WHEN count(v.volume_id)=e.expected_volume_count THEN min(v.stock_quantity) ELSE 0 END AS complete_sets_available,
       CASE WHEN count(v.volume_id)=e.expected_volume_count THEN sum(v.selling_price) END AS complete_set_price
FROM edition e LEFT JOIN volume v USING(edition_id)
GROUP BY e.edition_id;

CREATE VIEW v_catalogue AS
SELECT w.work_id,w.original_title,w.alternative_title,w.original_language,w.learning_level,
       e.edition_id,e.published_title,e.publication_language,e.publication_year,e.format,
       p.publisher_name,v.volume_id,v.volume_number,v.volume_title,v.isbn,v.selling_price,v.stock_quantity,
       (SELECT string_agg(c.name_en,', ' ORDER BY c.name_en) FROM work_category wc JOIN category c USING(category_id)
        WHERE wc.work_id=w.work_id) AS subjects,
       (SELECT string_agg(DISTINCT c.full_name,', ' ORDER BY c.full_name)
        FROM work_contributor wc JOIN contributor c USING(contributor_id) WHERE wc.work_id=w.work_id) AS work_contributors,
       (SELECT string_agg(DISTINCT c.full_name,', ' ORDER BY c.full_name)
        FROM edition_contributor ec JOIN contributor c USING(contributor_id) WHERE ec.edition_id=e.edition_id) AS edition_contributors
FROM work w JOIN edition e USING(work_id) JOIN publisher p USING(publisher_id) JOIN volume v USING(edition_id);

CREATE VIEW v_sale_totals AS
SELECT s.sale_id,s.sale_datetime,s.customer_id,s.user_id,
       sum(si.quantity) AS units_sold,sum(si.quantity*si.unit_price) AS total_amount
FROM sale s JOIN sale_item si USING(sale_id) GROUP BY s.sale_id;

CREATE VIEW v_work_sales AS
SELECT w.work_id,w.original_title,coalesce(sum(si.quantity),0) AS units_sold,
       coalesce(sum(si.quantity*si.unit_price),0) AS revenue
FROM work w LEFT JOIN edition e USING(work_id) LEFT JOIN volume v USING(edition_id)
LEFT JOIN sale_item si USING(volume_id) GROUP BY w.work_id;

CREATE VIEW v_edition_sales AS
SELECT e.edition_id,e.published_title,e.publication_language,coalesce(sum(si.quantity),0) AS units_sold,
       coalesce(sum(si.quantity*si.unit_price),0) AS revenue
FROM edition e LEFT JOIN volume v USING(edition_id) LEFT JOIN sale_item si USING(volume_id) GROUP BY e.edition_id;

CREATE VIEW v_language_sales AS
SELECT publication_language,sum(units_sold) AS units_sold,sum(revenue) AS revenue
FROM v_edition_sales GROUP BY publication_language;

CREATE VIEW v_low_stock AS
SELECT volume_id,edition_id,published_title,volume_number,stock_quantity FROM v_catalogue WHERE stock_quantity<=2;

CREATE VIEW v_unsold_products AS
SELECT c.* FROM v_catalogue c WHERE NOT EXISTS (SELECT 1 FROM sale_item si WHERE si.volume_id=c.volume_id);

CREATE VIEW v_customer_history AS
SELECT s.customer_id,s.sale_id,s.sale_datetime,v.volume_id,e.published_title,v.volume_number,
       si.quantity,si.unit_price,si.quantity*si.unit_price AS subtotal
FROM sale s JOIN sale_item si USING(sale_id) JOIN volume v USING(volume_id) JOIN edition e USING(edition_id)
WHERE s.customer_id IS NOT NULL;

GRANT SELECT ON ALL TABLES IN SCHEMA public TO bookstore_app;
COMMIT;
