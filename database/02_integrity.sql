-- Cross-table integrity and historical data protection.
BEGIN;
SET LOCAL search_path TO public;

-- Serialize classification changes for each work, including concurrent removals.
CREATE FUNCTION lock_classified_work() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, public, pg_temp AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE work SET description = description WHERE work_id = NEW.work_id;
    ELSIF TG_OP = 'DELETE' THEN
        UPDATE work SET description = description WHERE work_id = OLD.work_id;
    ELSE
        -- Lock both parents in a stable order when moving a classification.
        PERFORM 1 FROM work WHERE work_id IN (OLD.work_id, NEW.work_id)
            ORDER BY work_id FOR UPDATE;
        UPDATE work SET description = description WHERE work_id IN (OLD.work_id, NEW.work_id);
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER trg_lock_classified_work BEFORE INSERT OR UPDATE OR DELETE ON work_category
FOR EACH ROW EXECUTE FUNCTION lock_classified_work();

CREATE FUNCTION assert_work_category() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE v_id integer;
BEGIN
    IF TG_TABLE_NAME = 'work' THEN v_id := NEW.work_id;
    ELSE v_id := OLD.work_id; END IF;
    IF EXISTS (SELECT 1 FROM work WHERE work_id = v_id)
       AND NOT EXISTS (SELECT 1 FROM work_category WHERE work_id = v_id) THEN
        RAISE EXCEPTION 'Work % must have at least one category', v_id USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END; $$;
CREATE CONSTRAINT TRIGGER trg_work_requires_category AFTER INSERT OR UPDATE OF work_id ON work
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION assert_work_category();
CREATE CONSTRAINT TRIGGER trg_keep_work_category AFTER DELETE OR UPDATE ON work_category
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION assert_work_category();

-- Edition metadata and volume identity remain stable for historical reporting.
CREATE FUNCTION guard_edition() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, public, pg_temp AS $$
BEGIN
    IF NEW.work_id IS DISTINCT FROM OLD.work_id OR
       NEW.publication_language IS DISTINCT FROM OLD.publication_language THEN
        RAISE EXCEPTION 'Work and publication language cannot be reassigned; create a corrected edition instead' USING ERRCODE = '23514';
    END IF;
    IF NEW.expected_volume_count IS DISTINCT FROM OLD.expected_volume_count AND EXISTS (
        SELECT 1 FROM volume WHERE edition_id = OLD.edition_id
        AND volume_number > NEW.expected_volume_count
    ) THEN
        RAISE EXCEPTION 'Expected volume count conflicts with an existing volume' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER trg_guard_edition BEFORE UPDATE ON edition
FOR EACH ROW EXECUTE FUNCTION guard_edition();

CREATE FUNCTION guard_volume_structure() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE v_expected integer;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF NEW.edition_id IS DISTINCT FROM OLD.edition_id OR NEW.volume_number IS DISTINCT FROM OLD.volume_number THEN
            RAISE EXCEPTION 'Volume edition and number cannot be reassigned; create a corrected volume instead' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END IF;
    IF TG_OP = 'DELETE' THEN
        UPDATE edition SET expected_volume_count = expected_volume_count WHERE edition_id = OLD.edition_id;
        RETURN OLD;
    END IF;
    -- Updating the parent row serializes volume structure changes and set checkout.
    UPDATE edition SET expected_volume_count = expected_volume_count WHERE edition_id = NEW.edition_id
        RETURNING expected_volume_count INTO v_expected;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unknown edition %', NEW.edition_id USING ERRCODE = '23503';
    END IF;
    IF NEW.volume_number > v_expected THEN
        RAISE EXCEPTION 'Volume number % exceeds expected count %', NEW.volume_number, v_expected USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER trg_guard_volume_structure BEFORE INSERT OR UPDATE OR DELETE ON volume
FOR EACH ROW EXECUTE FUNCTION guard_volume_structure();

-- A completed sale must contain at least one item at transaction completion.
CREATE FUNCTION assert_sale_items() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, public, pg_temp AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM sale_item WHERE sale_id = NEW.sale_id) THEN
        RAISE EXCEPTION 'Sale % must contain at least one item', NEW.sale_id USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END; $$;
CREATE CONSTRAINT TRIGGER trg_sale_requires_items AFTER INSERT ON sale
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION assert_sale_items();

CREATE FUNCTION reject_sale_changes() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Completed sales and their items are immutable' USING ERRCODE = '23514';
END; $$;
CREATE TRIGGER trg_immutable_sale BEFORE UPDATE OR DELETE ON sale
FOR EACH ROW EXECUTE FUNCTION reject_sale_changes();
CREATE TRIGGER trg_immutable_sale_item BEFORE UPDATE OR DELETE ON sale_item
FOR EACH ROW EXECUTE FUNCTION reject_sale_changes();

-- Validate existing data as well as future writes.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM work w WHERE NOT EXISTS (SELECT 1 FROM work_category wc WHERE wc.work_id=w.work_id))
       OR EXISTS (SELECT 1 FROM sale s WHERE NOT EXISTS (SELECT 1 FROM sale_item si WHERE si.sale_id=s.sale_id))
       OR EXISTS (SELECT 1 FROM volume v JOIN edition e USING (edition_id) WHERE v.volume_number>e.expected_volume_count) THEN
        RAISE EXCEPTION 'Existing data violates cross-table integrity';
    END IF;
END; $$;
COMMIT;
