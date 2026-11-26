-- Atomic sales operations and least-privilege application access.
BEGIN;
SET LOCAL search_path TO public;

-- Input examples: items [{"volume_id":1,"quantity":2}], sets [{"edition_id":2,"quantity":1}].
-- The server, not the client, determines prices and stock availability.
CREATE FUNCTION record_sale(p_user_id integer, p_customer_id integer,
    p_items jsonb, p_sets jsonb DEFAULT '[]'::jsonb) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE
    v_sale_id integer;
    v_edition integer;
    v_expected integer;
    v_request jsonb;
    r record;
BEGIN
    IF jsonb_typeof(p_items) IS DISTINCT FROM 'array' OR jsonb_typeof(p_sets) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION 'Items and sets must be JSON arrays' USING ERRCODE='22023';
    END IF;
    IF jsonb_array_length(p_items) + jsonb_array_length(p_sets) = 0 THEN
        RAISE EXCEPTION 'A sale cannot be empty' USING ERRCODE='22023';
    END IF;
    IF EXISTS (SELECT 1 FROM jsonb_to_recordset(p_items) AS x(volume_id integer, quantity integer)
        WHERE volume_id IS NULL OR volume_id <= 0 OR quantity IS NULL OR quantity <= 0)
       OR EXISTS (SELECT 1 FROM jsonb_to_recordset(p_sets) AS x(edition_id integer, quantity integer)
        WHERE edition_id IS NULL OR edition_id <= 0 OR quantity IS NULL OR quantity <= 0) THEN
        RAISE EXCEPTION 'Product identifiers and quantities must be positive integers' USING ERRCODE='22023';
    END IF;
    PERFORM 1 FROM user_account WHERE user_id=p_user_id AND is_active
        AND role IN ('administrator','sales_employee') FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Active authorized employee required' USING ERRCODE='42501'; END IF;
    IF p_customer_id IS NOT NULL THEN
        PERFORM 1 FROM customer WHERE customer_id=p_customer_id FOR KEY SHARE;
        IF NOT FOUND THEN RAISE EXCEPTION 'Unknown customer' USING ERRCODE='23503'; END IF;
    END IF;
    -- Lock complete-set editions before expanding their required volume lists.
    FOR v_edition IN SELECT DISTINCT edition_id FROM jsonb_to_recordset(p_sets)
        AS x(edition_id integer, quantity integer) ORDER BY edition_id LOOP
        SELECT expected_volume_count INTO v_expected FROM edition WHERE edition_id=v_edition FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'Unknown edition %', v_edition USING ERRCODE='23503'; END IF;
        IF (SELECT count(*) FROM volume WHERE edition_id=v_edition) <> v_expected THEN
            RAISE EXCEPTION 'Edition % has missing volume records', v_edition USING ERRCODE='23514';
        END IF;
    END LOOP;
    -- Combine duplicates and overlapping individual/set purchases before checking stock.
    SELECT jsonb_agg(to_jsonb(q) ORDER BY q.volume_id) INTO v_request FROM (
        SELECT volume_id, sum(quantity)::bigint AS quantity FROM (
            SELECT volume_id, quantity FROM jsonb_to_recordset(p_items) AS x(volume_id integer, quantity integer)
            UNION ALL
            SELECT v.volume_id, x.quantity FROM jsonb_to_recordset(p_sets) AS x(edition_id integer, quantity integer)
            JOIN volume v USING (edition_id)
        ) AS requested GROUP BY volume_id
    ) AS q;
    -- Lock products in ascending identifier order; prices and stock are read under the lock.
    FOR r IN SELECT * FROM jsonb_to_recordset(v_request) AS x(volume_id integer, quantity bigint) ORDER BY volume_id LOOP
        PERFORM 1 FROM volume WHERE volume_id=r.volume_id AND stock_quantity >= r.quantity FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Unknown product or insufficient stock for volume %', r.volume_id USING ERRCODE='23514';
        END IF;
    END LOOP;
    INSERT INTO sale(customer_id,user_id) VALUES(p_customer_id,p_user_id) RETURNING sale_id INTO v_sale_id;
    INSERT INTO sale_item(sale_id,volume_id,quantity,unit_price)
        SELECT v_sale_id,v.volume_id,x.quantity::integer,v.selling_price
        FROM jsonb_to_recordset(v_request) AS x(volume_id integer, quantity bigint) JOIN volume v USING(volume_id);
    UPDATE volume v SET stock_quantity=v.stock_quantity-x.quantity::integer
        FROM jsonb_to_recordset(v_request) AS x(volume_id integer, quantity bigint) WHERE v.volume_id=x.volume_id;
    RETURN v_sale_id;
END; $$;

-- The application uses this group role through a separate login, provisioned at deployment.
-- The PostgreSQL owner is reserved for initialization and administrative maintenance.
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='bookstore_app') THEN
        CREATE ROLE bookstore_app NOLOGIN;
    END IF;
END; $$;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO bookstore_app;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO bookstore_app;
GRANT INSERT, UPDATE, DELETE ON work, contributor, category, publisher, edition, volume, customer,
    work_contributor, edition_contributor, work_category TO bookstore_app;
GRANT INSERT, UPDATE ON user_account TO bookstore_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO bookstore_app;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON sale, sale_item FROM PUBLIC, bookstore_app;
REVOKE ALL ON FUNCTION record_sale(integer,integer,jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION record_sale(integer,integer,jsonb,jsonb) TO bookstore_app;
COMMIT;
