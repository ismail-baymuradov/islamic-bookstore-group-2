-- Transactional acceptance tests for the demonstration database.
-- Run as the database owner, after loading the seed data. No test rows are retained.
BEGIN;
SET LOCAL search_path TO public;
DO $$
DECLARE
    v_user integer;
    v_sale integer;
    v_count bigint;
    v_before integer;
    v_after integer;
    v_work integer;
    v_price numeric;
BEGIN
    SELECT user_id INTO STRICT v_user FROM user_account WHERE username='employee';
    IF (SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE') <> 13 THEN
        RAISE EXCEPTION 'Expected thirteen base tables';
    END IF;
    IF (SELECT count(*) FROM information_schema.table_constraints WHERE table_schema='public' AND constraint_type='PRIMARY KEY') <> 13 OR
       (SELECT count(*) FROM information_schema.table_constraints WHERE table_schema='public' AND constraint_type='FOREIGN KEY') <> 13 THEN
        RAISE EXCEPTION 'Unexpected primary or foreign key count';
    END IF;
    IF EXISTS (SELECT 1 FROM work w WHERE NOT EXISTS(SELECT 1 FROM work_category wc WHERE wc.work_id=w.work_id)) THEN
        RAISE EXCEPTION 'Unclassified work found';
    END IF;
    IF (SELECT complete_sets_available FROM v_collection_availability WHERE edition_id=2) IS DISTINCT FROM 0 THEN
        RAISE EXCEPTION 'Missing volume incorrectly counted as an available set';
    END IF;
    IF has_table_privilege('bookstore_app','public.sale','INSERT') OR
       has_table_privilege('bookstore_app','public.sale_item','INSERT') OR
       has_table_privilege('bookstore_app','public.sale_item','UPDATE') THEN
        RAISE EXCEPTION 'Application role has direct sale write privileges';
    END IF;
    RAISE NOTICE 'PASS: schema, classification, missing volumes and application permissions';

    BEGIN
        INSERT INTO work(original_title,original_language) VALUES('Unclassified test work','Arabic');
        SET CONSTRAINTS ALL IMMEDIATE;
        RAISE EXCEPTION 'Unclassified work incorrectly accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: a work requires a category';
    END;
    BEGIN
        DELETE FROM work_category WHERE work_id=1;
        SET CONSTRAINTS ALL IMMEDIATE;
        RAISE EXCEPTION 'Final category incorrectly removed';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: last category cannot be removed';
    END;
    BEGIN
        INSERT INTO sale(user_id) VALUES(v_user);
        SET CONSTRAINTS ALL IMMEDIATE;
        RAISE EXCEPTION 'Empty sale incorrectly accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: completed sale requires an item';
    END;
    BEGIN
        INSERT INTO volume(edition_id,volume_number,selling_price) VALUES(1,4,100);
        RAISE EXCEPTION 'Out-of-range volume incorrectly accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: volume number within expected count';
    END;
    BEGIN
        UPDATE edition SET expected_volume_count=2 WHERE edition_id=1;
        RAISE EXCEPTION 'Invalid volume count reduction accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: edition count cannot invalidate existing volumes';
    END;
    BEGIN
        UPDATE volume SET stock_quantity=-1 WHERE volume_id=1;
        RAISE EXCEPTION 'Negative stock incorrectly accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: nonnegative stock';
    END;
    BEGIN
        UPDATE volume SET selling_price='NaN'::numeric WHERE volume_id=1;
        RAISE EXCEPTION 'Nonfinite price incorrectly accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: invalid monetary value rejected';
    END;
    BEGIN
        INSERT INTO volume(edition_id,volume_number,selling_price) VALUES(1,1,100);
        RAISE EXCEPTION 'Duplicate volume incorrectly accepted';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'PASS: unique volume number per edition';
    END;
    BEGIN
        UPDATE volume SET edition_id=2 WHERE volume_id=1;
        RAISE EXCEPTION 'Volume reassignment incorrectly accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: historical product identity preserved';
    END;
    SELECT count(*) INTO v_count FROM sale;
    SELECT stock_quantity INTO v_before FROM volume WHERE volume_id=6;
    BEGIN
        PERFORM record_sale(v_user,NULL,'[{"volume_id":6,"quantity":1}]','[{"edition_id":2,"quantity":1}]');
        RAISE EXCEPTION 'Incomplete set incorrectly sold';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: incomplete collection purchase rejected';
    END;
    BEGIN
        PERFORM record_sale(v_user,NULL,jsonb_build_array(jsonb_build_object('volume_id',6,'quantity',v_before+1)));
        RAISE EXCEPTION 'Overselling incorrectly accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: insufficient stock rejected';
    END;
    IF (SELECT count(*) FROM sale)<>v_count OR (SELECT stock_quantity FROM volume WHERE volume_id=6)<>v_before THEN
        RAISE EXCEPTION 'Rejected sale modified data';
    END IF;
    RAISE NOTICE 'PASS: rejected sales do not modify stock or sales';

    SELECT stock_quantity INTO v_before FROM volume WHERE volume_id=1;
    SELECT complete_sets_available INTO v_after FROM v_collection_availability WHERE edition_id=1;
    IF v_after<2 OR v_before<2 THEN RAISE EXCEPTION 'Run against the original demonstration stock'; END IF;
    -- A set and an individual request for the same volume must be merged.
    v_sale := record_sale(v_user,NULL,'[{"volume_id":1,"quantity":1}]','[{"edition_id":1,"quantity":1}]');
    IF (SELECT quantity FROM sale_item WHERE sale_id=v_sale AND volume_id=1) IS DISTINCT FROM 2 OR
       (SELECT count(*) FROM sale_item WHERE sale_id=v_sale)<>3 OR
       (SELECT stock_quantity FROM volume WHERE volume_id=1)<>v_before-2 OR
       (SELECT total_amount FROM v_sale_totals WHERE sale_id=v_sale) IS DISTINCT FROM 1400::numeric THEN
        RAISE EXCEPTION 'Combined checkout did not produce the expected items, total and stock';
    END IF;
    RAISE NOTICE 'PASS: atomic set checkout, merged quantities and totals';
    SELECT total_amount INTO v_price FROM v_sale_totals WHERE sale_id=v_sale;
    UPDATE volume SET selling_price=999 WHERE volume_id=1;
    IF (SELECT total_amount FROM v_sale_totals WHERE sale_id=v_sale) IS DISTINCT FROM v_price THEN
        RAISE EXCEPTION 'Historical revenue changed with catalogue price';
    END IF;
    RAISE NOTICE 'PASS: historical prices remain unchanged';
    BEGIN
        DELETE FROM sale_item WHERE sale_id=v_sale;
        RAISE EXCEPTION 'Sale item deletion incorrectly accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: completed sale items immutable';
    END;
    BEGIN
        DELETE FROM volume WHERE volume_id=1;
        RAISE EXCEPTION 'Sold product deletion incorrectly accepted';
    EXCEPTION WHEN foreign_key_violation THEN
        RAISE NOTICE 'PASS: sold product cannot be deleted';
    END;
    SET CONSTRAINTS ALL IMMEDIATE;
    RAISE NOTICE 'All database acceptance checks passed';
END; $$;
ROLLBACK;

-- Report the permanent demonstration row counts after rollback.
SELECT 'work' AS table_name,count(*) FROM work UNION ALL SELECT 'contributor',count(*) FROM contributor
UNION ALL SELECT 'category',count(*) FROM category UNION ALL SELECT 'publisher',count(*) FROM publisher
UNION ALL SELECT 'edition',count(*) FROM edition UNION ALL SELECT 'volume',count(*) FROM volume
UNION ALL SELECT 'customer',count(*) FROM customer UNION ALL SELECT 'sale',count(*) FROM sale
UNION ALL SELECT 'sale_item',count(*) FROM sale_item UNION ALL SELECT 'user_account',count(*) FROM user_account
UNION ALL SELECT 'work_contributor',count(*) FROM work_contributor UNION ALL SELECT 'edition_contributor',count(*) FROM edition_contributor
UNION ALL SELECT 'work_category',count(*) FROM work_category ORDER BY table_name;
