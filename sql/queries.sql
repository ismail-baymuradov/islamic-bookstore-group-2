-- 1. JOIN: editions and their original works, publishers and volumes.
SELECT w.original_title,e.published_title,e.publication_language,p.publisher_name,
       v.volume_number,v.selling_price,v.stock_quantity
FROM work w JOIN edition e USING(work_id) JOIN publisher p USING(publisher_id)
JOIN volume v USING(edition_id) ORDER BY e.edition_id,v.volume_number;

-- 2. GROUP BY and ORDER BY: bestselling works and historical revenue.
SELECT w.work_id,w.original_title,SUM(si.quantity) AS units_sold,
       SUM(si.quantity*si.unit_price) AS revenue
FROM work w JOIN edition e USING(work_id) JOIN volume v USING(edition_id)
JOIN sale_item si USING(volume_id)
GROUP BY w.work_id,w.original_title ORDER BY units_sold DESC,w.work_id;

-- 3. Correlated subquery: products never sold.
SELECT v.volume_id,e.published_title,v.volume_number,v.stock_quantity
FROM volume v JOIN edition e USING(edition_id)
WHERE NOT EXISTS (SELECT 1 FROM sale_item si WHERE si.volume_id=v.volume_id)
ORDER BY v.volume_id;

-- 4. Complete collections, including incomplete or out-of-stock editions.
SELECT * FROM v_collection_availability ORDER BY edition_id;

-- 5. Revenue by publication language.
SELECT * FROM v_language_sales ORDER BY revenue DESC,publication_language;

-- 6. Low-stock products (threshold: two copies).
SELECT * FROM v_low_stock ORDER BY stock_quantity,volume_id;

-- 7. Monthly revenue (using Istanbul business dates).
SELECT date_trunc('month',sale_datetime AT TIME ZONE 'Europe/Istanbul')::date AS month,
       sum(total_amount) AS revenue FROM v_sale_totals GROUP BY 1 ORDER BY 1;

-- 8. Registered customer purchase history.
SELECT * FROM v_customer_history WHERE customer_id=1 ORDER BY sale_datetime,sale_id,volume_id;

-- 9. Combined search: beginner Hadith works with English editions in stock.
SELECT c.volume_id,c.original_title,c.published_title,c.selling_price,c.stock_quantity
FROM v_catalogue c WHERE c.learning_level='beginner' AND c.publication_language='English'
AND c.stock_quantity>0 AND EXISTS (SELECT 1 FROM work_category wc JOIN category cat USING(category_id)
WHERE wc.work_id=c.work_id AND cat.name_en='Hadith') ORDER BY c.volume_id;

-- 10. Contributor roles, with the original work or edition context retained.
SELECT c.full_name,w.original_title AS title,'work' AS contribution_scope,wc.contribution_role
FROM work_contributor wc JOIN work w USING(work_id) JOIN contributor c USING(contributor_id)
UNION ALL
SELECT c.full_name,e.published_title,'edition',ec.contribution_role
FROM edition_contributor ec JOIN edition e USING(edition_id) JOIN contributor c USING(contributor_id)
ORDER BY full_name,contribution_scope,title,contribution_role;
